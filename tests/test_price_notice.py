"""Price notices (COM-225): the approved texts, on the approved days, once per person."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramRetryAfter,
    TelegramServerError,
)
from aiogram.types import ChatMemberAdministrator
from aiohttp import ClientConnectorError

from src.core.constants import GOTO_PREFIX
from src.core.utils.time import MSK
from src.infrastructure.billing import BillingClient
from src.infrastructure.billing.models import (
    BillingPlan,
    BillingPlanSnapshot,
    BillingSubscription,
    BillingUpcomingPrice,
    BillingUserReminder,
)
from src.services import price_notice
from src.services.price_notice import ROUNDS, PriceNotices, PriceNoticesConfig
from tests.reminder_fakes import KvRedis
from tests.test_ruble_payments import _hub

OWNER = 500
HUB = _hub()
NAMES = {1: "⚡️ Старт", 2: "🚀 Про", 3: "💎 Макс", 38: "👑 Ультра"}
TODAY = {(1, 30): 119, (2, 30): 239, (3, 30): 399, (38, 30): 799, (1, 365): 999}
LATER = {(1, 30): 159, (2, 30): 329, (3, 30): 549, (38, 30): 1099, (1, 365): 1349}


def at(month: int, day: int, hour: int = 12, minute: int = 0) -> datetime:
    return datetime(2027, month, day, hour, minute, tzinfo=MSK).astimezone(timezone.utc)


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    sleep = AsyncMock()
    monkeypatch.setattr(price_notice.asyncio, "sleep", sleep)
    return sleep


class World:
    def __init__(self) -> None:
        self.redis = KvRedis()
        self.today, self.later = dict(TODAY), dict(LATER)
        self.subscriptions = {
            10: self.subscription(1, datetime(2027, 3, 14, 9, tzinfo=timezone.utc)),
            20: self.subscription(3, datetime(2028, 1, 5, 9, tzinfo=timezone.utc)),
        }
        self.claims: dict[tuple[int, str, str], str | None] = {}
        self.sent: list[tuple[int, str]] = []
        self.payloads: list = []
        self.posts: list[tuple[str, str]] = []
        self.owner: list[str] = []
        self.errors: dict[int, list[Exception]] = {}
        self.may_post = True
        self.billing = AsyncMock()
        self.billing.active_customer_ids.side_effect = lambda: list(self.subscriptions)
        self.billing.get_current_subscription.side_effect = self.subscriptions.get
        self.billing.list_plans.side_effect = self._plans
        self.billing.list_upcoming_prices.side_effect = self._upcoming
        self.billing.claim_user_reminder.side_effect = self._claim
        self.billing.release_user_reminder.side_effect = self._release
        self.billing.answer_user_reminder.side_effect = self._answer
        self.billing.list_user_reminders.side_effect = lambda user, kind: [
            BillingUserReminder(telegram_id=u, kind=k, dedup_key=d, answer=a)
            for (u, k, d), a in self.claims.items()
            if (u, k) == (user, kind)
        ]
        self.bot = MagicMock(id=7)
        self.bot.get_chat_member = AsyncMock(side_effect=self._member)
        self.bot.send_message = AsyncMock(side_effect=self._post)

    @staticmethod
    def subscription(plan_id: int, until: datetime, **kwargs) -> BillingSubscription:
        plan = BillingPlanSnapshot(id=plan_id, name=NAMES.get(plan_id, "Другой"))
        return BillingSubscription(Status="ACTIVE", ExpireAt=until, Plan=plan, **kwargs)

    def _plans(self) -> list[BillingPlan]:
        return [
            BillingPlan.model_validate(
                {
                    "ID": plan_id,
                    "Name": name,
                    "Durations": [
                        {"Days": d, "Prices": [{"Currency": "RUB", "Price": f"{price}.00"}]}
                        for (p, d), price in self.today.items()
                        if p == plan_id
                    ],
                }
            )
            for plan_id, name in NAMES.items()
        ]

    def _upcoming(self) -> list[BillingUpcomingPrice]:
        return [
            BillingUpcomingPrice.model_validate(
                {
                    "plan_id": p,
                    "days": d,
                    "currency": "RUB",
                    "price": f"{price}.00",
                    "starts_at": "2027-01-31T21:00:00Z",
                }
            )
            for (p, d), price in self.later.items()
        ]

    def _claim(self, *key) -> bool:
        if key in self.claims:
            return False
        self.claims[key] = None
        return True

    def _release(self, *key) -> bool:
        """Like billing: a reminder with an answer stays."""
        if self.claims.get(key, "") is not None:
            return False
        del self.claims[key]
        return True

    def _answer(self, user, kind, key, answer) -> bool:
        self.claims[user, kind, key] = answer
        return True

    def _member(self, channel, bot_id):
        member = MagicMock(spec=ChatMemberAdministrator)
        member.can_post_messages = self.may_post
        return member

    async def _post(self, chat_id, text, **kwargs):
        if self.errors.get(0):
            raise self.errors[0].pop(0)
        self.posts.append((chat_id, text))

    async def _customer(self, user, payload):
        if self.errors.get(user.telegram_id):
            raise self.errors[user.telegram_id].pop(0)
        self.payloads.append(payload)
        self.sent.append((user.telegram_id, self.text(payload)))
        return MagicMock()

    async def _owner(self, payload):
        self.owner.append(self.text(payload))
        return True

    @staticmethod
    def text(payload) -> str:
        text = HUB.get(payload.i18n_key, **payload.i18n_kwargs)
        return text.translate({0x2068: "", 0x2069: ""})

    async def tick(self, now: datetime) -> None:
        notifications = SimpleNamespace(
            notify_user=self._customer,
            notify_super_dev=self._owner,
            translator_hub=SimpleNamespace(get_translator_by_locale=lambda locale: HUB),
        )
        await PriceNotices(
            self.redis, self.billing, notifications, self.bot, "@componovpn", OWNER
        ).tick(now)

    async def day(self, month: int, day: int) -> None:
        for hour in range(24):
            for minute in (0, 30):
                await self.tick(at(month, day, hour, minute))


def test_off_by_default(monkeypatch):
    monkeypatch.delenv("APP_PRICE_NOTICES_ENABLED", raising=False)
    assert PriceNoticesConfig().enabled is False


def test_rounds_are_the_approved_days_at_noon_in_moscow():
    assert [(r.name, r.starts_at.isoformat()) for r in ROUNDS] == [
        ("channel-first", "2027-01-11T12:00:00+03:00"),
        ("bot-first", "2027-01-13T12:00:00+03:00"),
        ("channel-last", "2027-01-25T12:00:00+03:00"),
        ("bot-last", "2027-01-27T12:00:00+03:00"),
    ]


async def test_the_whole_campaign_sends_each_message_once():
    world = World()
    moment = at(1, 1, 0)
    sent_at = []
    while moment < at(2, 3, 0):
        seen = len(world.sent) + len(world.posts)
        await world.tick(moment)
        if len(world.sent) + len(world.posts) > seen:
            sent_at.append(moment)
        moment += timedelta(minutes=30)
    assert [chat for chat, _ in world.posts] == ["@componovpn"] * 2
    assert [user for user, _ in world.sent] == [10, 20, 10, 20]
    assert sent_at == [at(1, 11), at(1, 13), at(1, 25), at(1, 27)]
    assert (
        world.owner
        == [
            "Сообщение о новых ценах опубликовано в канале.",
            "Сообщение о новых ценах получили 2 из 2 подписчиков.",
        ]
        * 2
    )


async def test_channel_texts_are_the_approved_ones():
    world = World()
    await world.day(1, 11)
    await world.day(1, 25)
    first, last = (text for _, text in world.posts)
    assert first.startswith(
        "<b>С 1 февраля Compono подорожает</b>\n\nНовые цены за месяц:\n• Старт"
    )
    assert "год «Старта» сейчас стоит 999 ₽, а с 1 февраля будет стоить 1349 ₽." in first
    assert first.endswith("Вопросы: @compono_support")
    assert last.startswith("<b>Последняя неделя прежних цен</b>")
    assert last.endswith("Продлить: @compono_bot → «Подписка» → «Продлить»")


async def test_each_person_reads_about_their_own_plan():
    world = World()
    await world.day(1, 13)
    start, top = (text for _, text in world.sent)
    assert start == (
        "<b>С 1 февраля ваш тариф подорожает</b>\n\n"
        "«Старт» сейчас стоит 119 ₽ в месяц, с 1 февраля будет 159 ₽. Личная скидка, если она у "
        "вас есть, сохранится.\n\n"
        "До 31 января включительно подписку можно продлить по сегодняшней цене на 1, 3, 6 или 12 "
        "месяцев. Новый срок прибавится к оплаченному: сейчас подписка действует до 14 марта.\n\n"
        "С 1 февраля на «Старте» станет меньше серверов. Нынешние останутся у вас до конца "
        "оплаченного срока, но не дольше 3 месяцев, а при оплате за один месяц не дольше месяца."
    )
    assert "«Макс» сейчас стоит 399 ₽ в месяц, с 1 февраля будет 549 ₽" in top
    assert top.endswith("действует до 5 января 2028 года.")
    button = world.payloads[0].reply_markup.inline_keyboard[0][0]
    assert HUB.get(button.text) == "Продлить по сегодняшней цене"
    assert button.callback_data == f"{GOTO_PREFIX}purchase_periods"


async def test_last_message_skips_those_who_extended():
    world = World()
    world.subscriptions[30] = world.subscription(2, at(2, 1))
    world.subscriptions[40] = world.subscription(2, at(2, 1))
    await world.day(1, 13)
    world.sent.clear()
    world.subscriptions[10].ExpireAt += timedelta(days=30)
    world.subscriptions[20].ExpireAt += timedelta(days=3)
    world.subscriptions[30].Plan.id = 3
    world.subscriptions[50] = world.subscription(1, at(3, 1), CreatedAt=at(1, 1))
    world.subscriptions[60] = world.subscription(1, at(3, 1), CreatedAt=at(1, 20))
    await world.day(1, 27)
    assert [user for user, _ in world.sent] == [20, 40, 50]
    assert world.sent[1][1] == (
        "<b>Прежняя цена действует до 31 января</b>\n\n"
        "С 1 февраля «Про» будет стоить 329 ₽ в месяц вместо 239 ₽. Сейчас его ещё можно продлить "
        "по прежней цене на 1, 3, 6 или 12 месяцев, новый срок прибавится к оплаченному."
    )


async def test_extending_while_the_first_round_is_still_open_counts():
    world = World()
    first = world.subscriptions[10]

    def one_fails(user):
        if user == 20:
            raise RuntimeError("billing")
        return first

    world.billing.get_current_subscription.side_effect = one_fails
    await world.tick(at(1, 13))
    first.ExpireAt += timedelta(days=30)
    await world.tick(at(1, 13, 13))
    await world.tick(at(1, 27))
    assert [user for user, _ in world.sent] == [10]


async def test_trials_and_other_plans_hear_nothing():
    world = World()
    world.subscriptions = {
        1: world.subscription(1, at(2, 1), IsTrial=True),
        2: world.subscription(77, at(2, 1)),
        3: world.subscription(1, datetime(2099, 1, 1, tzinfo=timezone.utc)),
    }
    world.billing.get_current_subscription.side_effect = world.subscriptions.get
    await world.day(1, 13)
    assert not world.sent


@pytest.mark.parametrize("prices", ["today", "later"])
@pytest.mark.parametrize("day", [11, 13])
async def test_nothing_is_sent_when_billing_has_other_prices(prices, day):
    world = World()
    getattr(world, prices)[1, 30] = 129
    await world.day(1, day)
    assert not world.sent and not world.posts
    await world.tick(at(1, day + 1, 1))
    assert len(world.owner) == 2
    assert "цены в системе оплаты" in world.owner[0] and "не хватило времени" in world.owner[1]


async def test_the_post_goes_out_as_soon_as_the_bot_may_post():
    world = World()
    world.may_post = False
    await world.tick(at(1, 11))
    await world.tick(at(1, 11, 12, 5))
    assert not world.posts and len(world.owner) == 1 and "в канале" in world.owner[0]
    world.may_post = True
    await world.tick(at(1, 11, 15))
    assert len(world.posts) == 1


def _no_connection() -> TelegramNetworkError:
    error = TelegramNetworkError(MagicMock(), "down")
    error.__cause__ = ClientConnectorError(MagicMock(), OSError())
    return error


async def test_no_connection_continues_later_without_repeats():
    world = World()
    world.errors = {0: [_no_connection()], 20: [_no_connection()]}
    await world.day(1, 11)
    assert len(world.posts) == 1
    await world.day(1, 13)
    assert [user for user, _ in world.sent] == [10, 20]
    assert world.owner[-1] == "Сообщение о новых ценах получили 2 из 2 подписчиков."


async def test_no_answer_is_never_sent_twice():
    world = World()
    world.errors = {
        0: [TelegramNetworkError(MagicMock(), "timeout")],
        10: [TelegramNetworkError(MagicMock(), "timeout")],
    }
    await world.day(1, 11)
    assert not world.posts and "не подтвердил" in world.owner[-1]
    await world.day(1, 13)
    assert [user for user, _ in world.sent] == [20]


async def test_a_server_error_may_have_posted_so_it_is_not_repeated():
    world = World()
    world.errors = {0: [TelegramServerError(MagicMock(), "Bad Gateway")]}
    await world.day(1, 11)
    assert not world.posts and "не подтвердил" in world.owner[-1]


async def test_the_report_counts_people_nobody_knows_about():
    world = World()

    def lost_answer(*key):
        world.billing.claim_user_reminder.side_effect = world._claim
        world._claim(*key)
        raise RuntimeError("timeout")

    world.subscriptions = {20: world.subscriptions[20], 30: world.subscription(3, at(3, 1))}
    world.billing.get_current_subscription.side_effect = world.subscriptions.get
    world.billing.claim_user_reminder.side_effect = lost_answer
    await world.day(1, 27)
    assert [user for user, _ in world.sent] == [30]
    assert "1 из 2" in world.owner[-1]


async def test_waits_when_told_to_slow_down_and_counts_refusals(no_waiting):
    world = World()
    world.errors = {
        10: [TelegramRetryAfter(MagicMock(), "slow", 7)],
        20: [TelegramBadRequest(MagicMock(), "chat not found")],
    }
    await world.day(1, 13)
    assert [user for user, _ in world.sent] == [10]
    assert (7,) in [call.args for call in no_waiting.await_args_list]
    assert "1 из 2" in world.owner[-1]


async def test_a_lost_redis_does_not_repeat_anything():
    world = World()
    await world.tick(at(1, 11))
    await world.tick(at(1, 13))
    world.redis = KvRedis()
    await world.tick(at(1, 13, 12, 5))
    await world.tick(at(1, 11, 12, 5))
    assert len(world.posts) == 1 and len(world.sent) == 2


async def test_billing_trouble_with_one_person_is_retried():
    world = World()
    real = world.billing.get_current_subscription.side_effect
    calls = iter([RuntimeError("billing"), None])

    def flaky(user):
        if user == 10 and (error := next(calls, None)):
            raise error
        return real(user)

    world.billing.get_current_subscription.side_effect = flaky
    await world.tick(at(1, 13))
    assert [user for user, _ in world.sent] == [20]
    await world.tick(at(1, 13, 12, 5))
    assert [user for user, _ in world.sent] == [20, 10]


async def test_unknown_channel_counts_as_not_ready():
    world = World()
    world.bot.get_chat_member.side_effect = TelegramForbiddenError(MagicMock(), "not a member")
    await world.tick(at(1, 11))
    assert not world.posts and "в канале" in world.owner[0]


async def test_client_reads_upcoming_prices_from_billing_itself(monkeypatch):
    client = BillingClient("http://api", "secret")
    row = {
        "plan_id": 1,
        "days": 30,
        "currency": "RUB",
        "price": "159.00",
        "starts_at": "2027-01-31T21:00:00Z",
    }
    monkeypatch.setattr(client, "_direct_request", AsyncMock(return_value=[row]))
    [price] = await client.list_upcoming_prices()
    client._direct_request.assert_awaited_once_with("GET", "/plans/upcoming-prices")
    assert (price.price, price.starts_at) == (159, price_notice.PRICES_START)
