import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import aiohttp
import pytest
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramNetworkError
from aiogram.types import Dice, Document, PhotoSize, ReplyKeyboardRemove, Voice

from src.bot.middlewares.garbage import GarbageMiddleware
from src.bot.routers.extra import support as router
from src.bot.routers.extra.support import SupportChat
from src.bot.states import DashboardUsers, Help, MainMenu, Subscription
from src.core.config import AppConfig
from src.core.constants import CONTAINER_KEY, SUPPORT_CHAT_KEY, SUPPORT_REPLY, USER_KEY
from src.core.enums import Locale, SupportTopic
from src.core.storage.keys import (
    CancelSurveyAwaitingTextKey,
    OldKeyboardRemovedKey,
    SupportChatKey,
)
from src.infrastructure.billing.client import BillingClientError
from src.infrastructure.kafka.consumer import UserNotificationConsumer
from src.services import support_desk
from tests.conftest import make_config, make_subscription, make_user, unwrap_inject
from tests.test_payment_message_gates import _message, _payment, _throttled

UID = 555001
KEY = SupportChatKey(telegram_id=UID).pack()
KEYBOARD = OldKeyboardRemovedKey(telegram_id=UID).pack()
SURVEY = CancelSurveyAwaitingTextKey(telegram_id=UID).pack()
EVENTS = Path(__file__).parents[1] / "contracts/shop-billing/v1/kafka"
REPLY = {"ticket_id": 7, "message_id": 31, "body": "Готово <b>"}


class FakeRedis:
    def __init__(self, **values):
        self.values = dict(values)

    async def get(self, key):
        value = self.values.get(key)
        return value.encode() if value is not None else None

    async def set(self, key, value, ex=None, nx=False):
        assert ex
        if nx and key in self.values:
            return None
        self.values[key] = value
        return True

    async def delete(self, key):
        self.values.pop(key, None)


def desk_config(on=True):
    config = make_config()
    config.support_desk_enabled = on
    config.support_desk_url = "https://ops.example.com/compono/support/"
    config.bot.dev_id = 42
    config.bot.admin_notifications = True
    return config


def data(redis_client, config=None, state=None):
    from redis.asyncio import Redis

    from src.services.notification import NotificationService

    services = {
        AppConfig: config or desk_config(),
        Redis: redis_client,
        NotificationService: MagicMock(notify_user=AsyncMock()),
    }
    container = MagicMock()
    container.get = AsyncMock(side_effect=services.__getitem__)
    return {
        CONTAINER_KEY: container,
        USER_KEY: make_user(telegram_id=UID),
        "aiogd_context": SimpleNamespace(state=state) if state else None,
    }


@pytest.mark.parametrize(
    ("extra", "chat", "on", "state", "taken"),
    [
        ({"text": "не работает"}, True, True, None, True),
        ({"text": "не работает"}, True, True, Help.PERSON, True),
        ({"text": "не работает"}, True, False, None, False),
        ({"text": "/start"}, True, True, None, False),
        ({"text": "PROMO"}, True, True, Subscription.PROMOCODE, False),
        ({"text": "Anna"}, True, True, DashboardUsers.SEARCH, False),
    ],
)
async def test_which_messages_go_to_support(extra, chat, on, state, taken):
    redis_client = FakeRedis(**({KEY: '{"topic": "paid"}'} if chat else {}))
    result = await SupportChat()(_message(**extra), **data(redis_client, desk_config(on), state))
    assert result == ({SUPPORT_CHAT_KEY: {"topic": "paid"}} if taken else False)


@pytest.mark.parametrize(("privileged", "taken"), [(True, False), (False, True)])
async def test_the_main_menu_search_belongs_to_the_team(privileged, taken):
    payload = data(FakeRedis(**{KEY: "{}"}), state=MainMenu.MAIN)
    payload[USER_KEY] = SimpleNamespace(is_privileged=privileged)
    assert bool(await SupportChat()(_message(text="777"), **payload)) == taken


async def press(button, redis_client, on=True):
    bot = AsyncMock()
    manager = AsyncMock()
    config = desk_config(on)
    config.bot.support_username.get_secret_value.return_value = "help_account"
    await unwrap_inject(router.on_support_button)(
        callback=MagicMock(data=button, answer=AsyncMock()),
        bot=bot,
        user=make_user(telegram_id=UID),
        dialog_manager=manager,
        redis_client=redis_client,
        config=config,
    )
    return bot, manager


async def test_the_reply_button_leaves_other_screens_and_ends_the_survey():
    redis_client = FakeRedis(**{KEY: '{"topic": "paid"}', SURVEY: "payment"})
    _, manager = await press(SUPPORT_REPLY, redis_client)
    assert manager.start.await_args.kwargs["state"] == Help.PERSON
    assert redis_client.values == {KEY: '{"topic": "paid"}'}


@pytest.mark.parametrize("button", [SUPPORT_REPLY, "support:paid"])
async def test_old_buttons_lead_to_the_account_while_the_desk_is_off(button):
    redis_client = FakeRedis()
    bot, manager = await press(button, redis_client, on=False)
    manager.start.assert_not_awaited()
    assert not redis_client.values
    markup = bot.send_message.await_args.kwargs["reply_markup"]
    assert "help_account" in markup.inline_keyboard[0][0].url


async def test_a_payment_never_goes_to_support():
    assert not await SupportChat()(_payment(), **data(FakeRedis(**{KEY: "{}"})))


VOICE = Voice(file_id="v", file_unique_id="v", duration=1)
DICE = Dice(emoji="🎲", value=1)


@pytest.mark.parametrize(
    ("extra", "on", "state", "taken"),
    [
        ({"text": "не работает"}, True, None, True),
        ({"voice": VOICE}, True, None, True),
        ({"dice": DICE}, True, None, False),
        ({"text": "не работает"}, False, None, False),
        ({"text": "/start"}, True, None, False),
        ({"text": "PROMO"}, True, Subscription.PROMOCODE, False),
    ],
)
async def test_a_message_without_a_chat_goes_to_support(extra, on, state, taken):
    payload = data(FakeRedis(), desk_config(on), state)
    result = await SupportChat()(_message(**extra), **payload)
    assert result == ({SUPPORT_CHAT_KEY: {}} if taken else False)


@pytest.mark.parametrize("saved", [{KEY: "{}"}, {}])
async def test_an_album_to_support_is_not_throttled(saved):
    handler = AsyncMock(return_value="handled")
    payload = data(FakeRedis(**saved))
    size = PhotoSize(file_id="s", file_unique_id="s", width=1, height=1)
    message = _message(photo=[size], caption="1")
    assert await _throttled()(handler, message, payload) == "handled"


@pytest.mark.parametrize("chat", [{}, {"topic": "paid"}])
async def test_a_message_to_support_stays_in_the_chat(chat):
    message = MagicMock(text="hi", delete=AsyncMock())
    payload = {USER_KEY: make_user(), SUPPORT_CHAT_KEY: chat}
    await GarbageMiddleware().middleware_logic(AsyncMock(), message, payload)
    message.delete.assert_not_awaited()


async def write(
    chat,
    *,
    waiting=False,
    error=None,
    message=None,
    download_error=None,
    keyboard=False,
    redis_client=None,
    answer=None,
):
    saved = {} if keyboard else {KEYBOARD: "1"}
    redis_client = redis_client or FakeRedis(**{KEY: json.dumps(chat)}, **saved)
    billing = AsyncMock()
    billing.send_support_message.return_value = waiting
    billing.send_support_message.side_effect = error
    bot = AsyncMock()

    async def download(file_id, destination):
        if download_error:
            raise download_error
        destination.write(b"png")

    bot.download.side_effect = download
    sent = message or _message(text="не работает")
    answers = SimpleNamespace(answer=answer or AsyncMock(), react=AsyncMock())
    shown = MagicMock(wraps=sent)
    for name in ("text", "caption", "photo", "document", "message_id"):
        setattr(shown, name, getattr(sent, name))
    shown.answer, shown.react = answers.answer, answers.react
    await unwrap_inject(router.on_support_message)(
        message=shown,
        bot=bot,
        user=make_user(telegram_id=UID),
        support_chat=chat,
        redis_client=redis_client,
        billing=billing,
    )
    return billing, answers, redis_client


async def test_the_first_message_carries_the_check_and_is_confirmed():
    chat = {"topic": "paid", "plan": "active, Pro, 01.02.2027", "check": "payment: applied"}
    billing, answers, redis_client = await write(chat)
    sent = billing.send_support_message.await_args.kwargs
    assert {k: sent[k] for k in chat} == chat
    assert (sent["body"], sent["dedup_key"], sent["file"]) == ("не работает", "1", None)
    assert "Сообщение получено" in answers.answer.await_args.args[0]
    assert redis_client.values[KEY] == "{}"


@pytest.mark.parametrize("waiting", [False, True])
async def test_the_confirmation_takes_an_old_keyboard_away(waiting):
    _, answers, redis_client = await write({}, waiting=waiting, keyboard=True)
    assert isinstance(answers.answer.await_args.kwargs["reply_markup"], ReplyKeyboardRemove)
    assert KEYBOARD in redis_client.values


async def test_a_refusal_leaves_the_old_keyboard_for_later():
    _, answers, redis_client = await write({}, error=BillingClientError(503, "x"), keyboard=True)
    answers.answer.assert_awaited_once()
    assert KEYBOARD not in redis_client.values


async def test_an_album_gets_one_confirmation_while_the_ticket_waits():
    redis_client = FakeRedis(**{KEY: "{}"})
    answer = AsyncMock()
    answer.side_effect = lambda *args, **kwargs: asyncio.sleep(0)
    await asyncio.gather(
        *(write({}, waiting=True, redis_client=redis_client, answer=answer) for _ in range(5))
    )
    answer.assert_awaited_once()


async def test_an_unsent_confirmation_leaves_the_old_keyboard_for_later():
    redis_client = FakeRedis(**{KEY: "{}"})
    answer = AsyncMock(side_effect=TelegramForbiddenError(MagicMock(), "blocked"))
    with pytest.raises(TelegramForbiddenError):
        await write({}, redis_client=redis_client, answer=answer)
    assert KEYBOARD not in redis_client.values


async def test_later_messages_get_a_quiet_mark():
    billing, answers, _ = await write({}, waiting=True)
    assert billing.send_support_message.await_args.kwargs["topic"] == ""
    assert billing.send_support_message.await_args.kwargs["plan"]
    answers.answer.assert_not_awaited()
    answers.react.assert_awaited_once()


async def test_a_picture_is_passed_on():
    sizes = [
        PhotoSize(file_id="s", file_unique_id="s", width=1, height=1, file_size=10),
        PhotoSize(file_id="l", file_unique_id="l", width=9, height=9, file_size=20),
    ]
    billing, _, _ = await write({}, message=_message(photo=sizes, caption="вот"))
    sent = billing.send_support_message.await_args.kwargs
    assert sent["body"] == "вот"
    assert sent["file"] == {"name": "photo.jpg", "content": "cG5n"}


async def test_a_picture_that_cannot_be_read_is_reported_to_the_customer():
    size = PhotoSize(file_id="s", file_unique_id="s", width=1, height=1, file_size=10)
    billing, answers, _ = await write(
        {}, message=_message(photo=[size]), download_error=aiohttp.ClientPayloadError("url")
    )
    billing.send_support_message.assert_not_awaited()
    assert "не отправлено" in answers.answer.await_args.args[0]


async def test_a_message_is_sent_again_after_a_timeout():
    billing, answers, _ = await write({}, error=[BillingClientError(0, "timeout"), False])
    first, second = billing.send_support_message.await_args_list
    assert first == second
    assert "Сообщение получено" in answers.answer.await_args.args[0]


@pytest.mark.parametrize(
    "document",
    [
        Document(file_id="d", file_unique_id="d", mime_type="application/zip", file_size=10),
        Document(file_id="d", file_unique_id="d", mime_type="image/png", file_size=6 * 1024**2),
    ],
)
async def test_other_files_are_refused_in_words(document):
    billing, answers, _ = await write({}, message=_message(document=document))
    billing.send_support_message.assert_not_awaited()
    assert "PDF до 5 МБ" in answers.answer.await_args.args[0]


@pytest.mark.parametrize(
    ("status", "words"),
    [(0, "support@componovpn.com"), (503, "support@componovpn.com"), (429, "слишком много")],
)
async def test_a_lost_message_is_never_confirmed(status, words):
    chat = {"topic": "paid", "plan": "", "check": ""}
    _, answers, redis_client = await write(chat, error=BillingClientError(status, "x"))
    assert "не отправлено" in answers.answer.await_args.args[0]
    assert words in answers.answer.await_args.args[0]
    assert json.loads(redis_client.values[KEY])["topic"] == "paid"


def test_the_plan_note_never_holds_the_link():
    subscription = make_subscription()
    note = support_desk.plan_note(make_user(subscription=subscription))
    assert note.startswith("active, 🚀 Про, ")
    assert "http" not in note and str(subscription.user_remna_id) not in note


@pytest.mark.parametrize(
    ("param", "topic"),
    [
        ("support", SupportTopic.GENERAL),
        ("support-paid", SupportTopic.PAID),
        ("support-dedicated-ip", SupportTopic.DEDICATED_IP),
        ("support-nonsense", SupportTopic.GENERAL),
        ("source-support", None),
        ("", None),
        (None, None),
    ],
)
def test_links_that_open_support(param, topic):
    assert support_desk.topic_from_start_param(param) == topic


@pytest.mark.parametrize(
    ("param", "note"),
    [("support", ""), ("support-paid", ""), ("support-b2b-biz-tg", "link: b2b-biz-tg")],
)
def test_a_named_link_shows_where_the_customer_came_from(param, note):
    assert support_desk.link_note(param, support_desk.topic_from_start_param(param)) == note


async def deliver(error=None, user=None, redis_client=None, report_error=None):
    bot = AsyncMock()
    bot.send_message.side_effect = error
    billing = AsyncMock()
    billing.report_support_delivery.side_effect = report_error
    redis_client = redis_client or FakeRedis()
    await support_desk.deliver_reply(bot, redis_client, billing, user, REPLY)
    return bot, billing, redis_client


async def test_an_answer_reaches_the_customer_in_their_language_once():
    user = make_user(telegram_id=UID)
    user.language = Locale.EN
    bot, billing, redis_client = await deliver(user=user)
    sent = bot.send_message.await_args.kwargs
    assert sent["text"] == "<b>💬 Support reply</b>\n\nГотово &lt;b&gt;"
    assert sent["reply_markup"].inline_keyboard[0][0].callback_data == SUPPORT_REPLY
    billing.report_support_delivery.assert_awaited_once_with(31, "sent")
    assert redis_client.values[KEY] == "{}"

    again, billing, _ = await deliver(user=user, redis_client=redis_client)
    again.send_message.assert_not_awaited()
    billing.report_support_delivery.assert_awaited_once_with(31, "sent")


@pytest.mark.parametrize(
    ("error", "result"),
    [
        (TelegramForbiddenError(MagicMock(), "blocked"), "blocked"),
        (TelegramBadRequest(MagicMock(), "chat not found"), "failed"),
    ],
)
async def test_the_operator_learns_that_an_answer_did_not_arrive(error, result):
    _, billing, redis_client = await deliver(error, make_user(telegram_id=UID))
    billing.report_support_delivery.assert_awaited_once_with(31, result)
    assert KEY not in redis_client.values


async def test_an_answer_waits_while_telegram_is_unreachable():
    redis_client = FakeRedis()
    with pytest.raises(TelegramNetworkError):
        await deliver(
            TelegramNetworkError(MagicMock(), "timeout"), make_user(), redis_client=redis_client
        )
    assert not redis_client.values


async def test_a_new_answer_keeps_the_chosen_topic():
    redis_client = FakeRedis(**{KEY: '{"topic": "paid"}'})
    await deliver(user=make_user(telegram_id=UID), redis_client=redis_client)
    assert redis_client.values[KEY] == '{"topic": "paid"}'


async def test_a_failing_report_does_not_hold_up_other_notices(monkeypatch):
    monkeypatch.setattr(support_desk, "REPORT_PAUSES", (0, 0))
    bot, billing, _ = await deliver(
        user=make_user(telegram_id=UID), report_error=BillingClientError(503, "x")
    )
    bot.send_message.assert_awaited_once()
    assert billing.report_support_delivery.await_count == 3


@pytest.mark.parametrize("name", ["support_ticket", "support_reply"])
def test_events_of_billing_are_understood(name):
    event = json.loads((EVENTS / f"notify_user_{name}.json").read_text())
    assert support_desk.is_support_event(event)
    for field in set(event) & {"ticket_id", "message_id", "body"}:
        assert not support_desk.is_support_event(event | {field: None})
        assert not support_desk.is_support_event({k: v for k, v in event.items() if k != field})


async def test_a_malformed_event_is_dropped():
    container = MagicMock()
    consumer = UserNotificationConsumer(make_config(), container)
    await consumer._handle_message({"type": "support_reply", "telegram_id": UID, "body": "x"})
    container.assert_not_called()


def test_logs_never_print_values_of_variables():
    source = Path("src/core/logger.py").read_text()
    assert source.count("diagnose=False") == source.count("logger.add(")


async def tell(config=None, error=None):
    bot = AsyncMock()
    bot.send_message.side_effect = error
    payload = {"ticket_id": 7, "topic": "paid", "plan": "active, A<B, 01.02.2027", "again": False}
    await support_desk.tell_owner(bot, config or desk_config(), payload)
    return bot


async def test_the_owner_hears_about_a_new_ticket():
    sent = (await tell()).send_message.await_args.kwargs
    assert sent["chat_id"] == 42
    assert "7" in sent["text"] and "оплата прошла" in sent["text"] and "A&lt;B" in sent["text"]
    button = sent["reply_markup"].inline_keyboard[0][0]
    assert button.url == "https://ops.example.com/compono/support/7/"


async def test_staging_does_not_ring_the_owner():
    config = desk_config()
    config.bot.admin_notifications = False
    (await tell(config)).send_message.assert_not_awaited()


async def test_a_refused_notice_goes_to_ops(monkeypatch):
    post = AsyncMock()
    monkeypatch.setattr(support_desk, "post_ops_event", post)
    await tell(error=TelegramForbiddenError(MagicMock(), "blocked"))
    post.assert_awaited_once()
