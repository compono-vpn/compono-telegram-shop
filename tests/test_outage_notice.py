"""Outage notices (COM-231): nothing reaches a customer without the owner's tap."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError, TelegramRetryAfter
from aiogram.types import Message
from aiohttp import ClientConnectorError

from src.bot.routers.extra.outage_notice import on_outage_decision, router
from src.core.config.base import BaseConfig
from src.core.storage.keys import OutageDeliveredKey, OutageLockKey
from src.infrastructure.billing import BillingClient
from src.services import outage_notice
from src.services.outage_notice import (
    OutageNotices,
    OutageNoticesConfig,
    parse_servers,
    record_decision,
)
from tests.conftest import make_user, unwrap_inject
from tests.reminder_fakes import KvRedis
from tests.test_ruble_payments import _hub

DE, FI, NL = (f"{n} · Белый список" for n in ("🇩🇪 Germany", "🇫🇮 Finland", "🇳🇱 Netherlands"))
CUSTOMERS = [1, 2, 3]
MINUTE = 60


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    sleep = AsyncMock()
    monkeypatch.setattr(outage_notice.asyncio, "sleep", sleep)
    monkeypatch.setenv("APP_OUTAGE_NOTICES_ENABLED", "true")
    return sleep


class World:
    def __init__(self) -> None:
        self.redis = KvRedis()
        self.now = 1_000_000.0
        self.billing = AsyncMock()
        self.billing.active_customer_ids.return_value = list(CUSTOMERS)
        self.to_owner: list = []
        self.to_customers: list[tuple[int, str]] = []
        self.errors: dict[int, list[Exception]] = {}

    async def _owner(self, payload):
        self.to_owner.append(payload)
        return True

    async def _customer(self, user, payload):
        if self.errors.get(user.telegram_id):
            raise self.errors[user.telegram_id].pop(0)
        self.to_customers.append((user.telegram_id, self.text(payload)))
        return MagicMock()

    @staticmethod
    def text(payload) -> str:
        return (
            _hub().get(payload.i18n_key, **payload.i18n_kwargs).translate({0x2068: "", 0x2069: ""})
        )

    async def minutes(self, count: int, down: tuple[str, ...] = ()) -> None:
        for _ in range(count):
            await self.tick(down)

    async def tick(
        self, down: tuple[str, ...] = (), listed: tuple[str, ...] = (DE, FI, NL)
    ) -> None:
        self.now += MINUTE
        notices = OutageNotices(
            self.redis,
            self.billing,
            SimpleNamespace(notify_super_dev=self._owner, notify_user=self._customer),
        )
        await notices.tick({name: name not in down for name in listed}, self.now)

    @property
    def offers(self) -> list:
        return [p for p in self.to_owner if p.reply_markup]

    async def tap(self, decision: str, offer=None):
        data = (offer or self.offers[-1]).reply_markup.inline_keyboard[0]
        button = next(b for b in data if b.text == f"btn-outage-{decision}")
        _, choice, kind, incident_id = button.callback_data.split(":")
        assert choice == decision
        return await record_decision(self.redis, int(incident_id), kind, decision)


async def test_off_by_default(monkeypatch):
    monkeypatch.delenv("APP_OUTAGE_NOTICES_ENABLED", raising=False)
    assert issubclass(OutageNoticesConfig, BaseConfig)
    assert OutageNoticesConfig().enabled is False


async def test_a_short_failure_is_not_mentioned():
    world = World()
    await world.minutes(10, (DE,))
    await world.minutes(20)
    assert not world.to_owner and not world.to_customers


async def test_without_a_tap_no_customer_hears_anything():
    world = World()
    await world.minutes(120, (DE,))
    await world.minutes(30)
    assert len(world.offers) == 1
    assert not world.to_customers


async def test_one_pair_of_messages_each_after_its_own_tap():
    world = World()
    await world.minutes(11, (DE,))
    offer = world.text(world.offers[0])
    assert DE in offer and f"{FI}, {NL}" in offer

    assert await world.tap("send") is True
    await world.tick((DE,))
    assert [i for i, _ in world.to_customers] == CUSTOMERS
    assert world.to_customers[0][1] in offer
    await world.minutes(60, (DE,))
    assert len(world.to_customers) == 3 and len(world.offers) == 1

    await world.minutes(6)
    assert len(world.offers) == 2 and len(world.to_customers) == 3
    assert await world.tap("send") is True
    await world.tick()
    assert [i for i, _ in world.to_customers] == CUSTOMERS * 2
    assert "снова работает" in world.to_customers[-1][1]
    await world.minutes(60)
    assert len(world.offers) == 2 and len(world.to_customers) == 6


async def test_skip_sends_nothing_and_offers_no_recovery():
    world = World()
    await world.minutes(11, (DE,))
    assert await world.tap("skip") is True
    assert await world.tap("send") is False
    await world.minutes(30, (DE,))
    await world.minutes(30)
    assert len(world.offers) == 1 and not world.to_customers


async def test_a_flapping_server_is_not_announced_as_working():
    world = World()
    await world.minutes(11, (DE,))
    await world.tap("send")
    await world.tick((DE,))
    for _ in range(5):
        await world.minutes(4)
        await world.tick((DE,))
    assert len(world.offers) == 1


async def test_works_again_waits_for_the_next_recovery_if_the_server_is_down_again():
    world = World()
    await world.minutes(11, (DE,))
    await world.tap("send")
    await world.tick((DE,))
    await world.minutes(6)
    await world.tap("send")
    await world.tick((DE,))
    assert len(world.to_customers) == 3
    assert world.to_owner[-1].i18n_key == "ntf-outage-changed"
    await world.minutes(6)
    assert await world.tap("send") is True
    await world.tick()
    assert [i for i, _ in world.to_customers] == CUSTOMERS * 2


async def test_a_server_gone_from_the_monitor_is_not_announced_as_working():
    world = World()
    await world.minutes(11, (DE,))
    await world.tap("send")
    await world.tick((DE,))
    for _ in range(20):
        await world.tick(listed=(FI, NL))
    assert len(world.offers) == 1


async def test_a_second_outage_is_offered_while_the_first_goes_on():
    world = World()
    await world.minutes(11, (DE,))
    await world.tap("send")
    await world.tick((DE,))
    await world.minutes(11, (DE, FI))
    assert len(world.offers) == 2
    text = world.text(world.offers[1])
    assert f"Сервер {FI} временно" in text and f"другой сервер: {NL}" in text
    await world.minutes(6, (FI,))
    assert f"Сервер {DE} снова" in world.text(world.offers[2])


async def test_after_all_were_down_the_rest_is_offered_once_one_is_back():
    world = World()
    await world.minutes(15, (DE, FI, NL))
    assert not world.offers
    await world.tick((DE, NL))
    assert len(world.offers) == 1
    assert f"другой сервер: {FI}" in world.text(world.offers[0])


async def test_minutes_without_a_reading_do_not_count_as_downtime():
    world = World()
    await world.tick((DE,))
    world.now += 20 * MINUTE
    await world.tick((DE,))
    assert not world.to_owner
    await world.minutes(10, (DE,))
    assert len(world.offers) == 1


async def test_a_long_sending_keeps_others_out():
    world = World()
    world.errors = {1: [TelegramRetryAfter(method=MagicMock(), message="slow", retry_after=900)]}
    await world.minutes(11, (DE,))
    await world.tap("send")
    seen = []
    original = world.redis.set

    async def spy(key, value, **kwargs):
        if key == OutageLockKey().pack():
            seen.append(kwargs["ex"])
        return await original(key, value, **kwargs)

    world.redis.set = spy
    await world.tick((DE,))
    assert seen[0] == 600 and seen.count(1500) == 1
    assert len(seen) == 1 + 2 * len(CUSTOMERS) + 1


async def test_a_crash_in_the_middle_of_sending_repeats_nobody():
    world = World()
    await world.minutes(11, (DE,))
    await world.tap("send")
    world.errors = {2: [RuntimeError("the pod is gone")]}
    with pytest.raises(RuntimeError):
        await world.tick((DE,))
    await world.tick((DE,))
    assert [i for i, _ in world.to_customers] == [1, 3]


async def test_unreachable_telegram_leaves_the_rest_for_the_next_minute():
    world = World()
    await world.minutes(11, (DE,))
    await world.tap("send")
    unreachable = TelegramNetworkError(method=MagicMock(), message="no connection")
    unreachable.__cause__ = ClientConnectorError(MagicMock(), OSError())
    world.errors = {2: [unreachable]}
    await world.tick((DE,))
    assert [i for i, _ in world.to_customers] == [1]
    await world.tick((DE,))
    assert [i for i, _ in world.to_customers] == CUSTOMERS
    assert world.text(world.to_owner[-1]) == "Сообщение о серверах получили 3 из 3 клиентов."


async def test_an_ignored_recovery_offer_does_not_hide_the_next_outage():
    world = World()
    await world.minutes(11, (DE,))
    await world.tap("send")
    await world.tick((DE,))
    await world.minutes(60)
    await world.minutes(11, (DE,))
    assert [o.i18n_key for o in world.offers] == [
        "ntf-outage-offer-down",
        "ntf-outage-offer-up",
        "ntf-outage-offer-down",
    ]


async def test_switched_off_the_buttons_do_nothing(monkeypatch):
    world = World()
    await world.minutes(11, (DE,))
    monkeypatch.setenv("APP_OUTAGE_NOTICES_ENABLED", "false")
    assert await world.tap("send") is None


def test_the_worker_knows_the_task():
    from src.infrastructure.taskiq import tasks
    from src.infrastructure.taskiq.broker import broker

    assert "outage_notice" in tasks.__all__
    assert any(name.endswith(":check_outage_notices_task") for name in broker.get_all_tasks())


async def test_a_text_that_became_untrue_is_not_sent():
    world = World()
    await world.minutes(11, (DE,))
    first = world.offers[0]
    await world.tap("send")
    await world.tick((DE, FI))
    assert not world.to_customers
    assert len(world.offers) == 2, "a new text without the second broken server is offered"
    assert f"другой сервер: {NL}" in world.text(world.offers[1])
    assert await world.tap("send", first) is None


async def test_an_outdated_offer_cannot_be_sent():
    world = World()
    await world.minutes(11, (DE,))
    await world.minutes(8)
    assert await world.tap("send") is None
    await world.minutes(3)
    assert not world.to_customers


async def test_all_servers_down_has_no_send_button():
    world = World()
    await world.minutes(12, (DE, FI, NL))
    assert [p.i18n_key for p in world.to_owner] == ["ntf-outage-all-down"]


async def test_a_restart_continues_and_only_reached_customers_hear_of_the_recovery():
    world = World()
    world.errors = {2: [TelegramBadRequest(method=MagicMock(), message="chat not found")]}
    await world.minutes(11, (DE,))
    await world.tap("send")
    incident_id = int(world.offers[0].reply_markup.inline_keyboard[0][0].callback_data[-7:])
    key = OutageDeliveredKey(incident_id=incident_id, kind="down").pack()
    await world.redis.set(key, '{"1": true}')
    await world.tick((DE,))
    assert [i for i, _ in world.to_customers] == [3]
    assert world.text(world.to_owner[-1]) == "Сообщение о серверах получили 2 из 3 клиентов."
    await world.minutes(6)
    await world.tap("send")
    await world.tick()
    assert [i for i, _ in world.to_customers] == [3, 1, 3]


async def test_sending_cut_short_before_the_server_came_back_still_ends_with_a_recovery_notice():
    world = World()
    await world.minutes(11, (DE,))
    await world.tap("send")
    incident_id = int(world.offers[0].reply_markup.inline_keyboard[0][0].callback_data[-7:])
    key = OutageDeliveredKey(incident_id=incident_id, kind="down").pack()
    await world.redis.set(key, '{"1": true}')
    await world.minutes(7)
    assert not world.to_customers
    await world.tap("send")
    await world.tick()
    assert [i for i, _ in world.to_customers] == [1]


async def test_telegram_asking_to_slow_down_is_obeyed(no_waiting):
    world = World()
    world.errors = {1: [TelegramRetryAfter(method=MagicMock(), message="slow", retry_after=7)]}
    await world.minutes(11, (DE,))
    await world.tap("send")
    await world.tick((DE,))
    no_waiting.assert_any_await(7)
    assert [i for i, _ in world.to_customers] == CUSTOMERS


async def test_billing_failure_keeps_the_decision_for_the_next_minute():
    world = World()
    await world.minutes(11, (DE,))
    await world.tap("send")
    world.billing.active_customer_ids.side_effect = RuntimeError("billing is away")
    with pytest.raises(RuntimeError):
        await world.tick((DE,))
    world.billing.active_customer_ids.side_effect = None
    await world.tick((DE,))
    assert [i for i, _ in world.to_customers] == CUSTOMERS


async def test_two_checks_never_run_at_once():
    world = World()
    await world.redis.set(OutageLockKey().pack(), "1")
    await world.minutes(30, (DE,))
    assert not world.to_owner


def test_the_monitor_output():
    text = "\n".join(
        [
            "# HELP compono_node_up x",
            f'compono_node_up{{address="a",name="{DE}"}} 0.0',
            f'compono_node_up{{address="a",name="{FI}"}} 1.0',
            'compono_node_up{address="b",name="🇩🇪 Germany · Direct"} 0.0',
            'compono_node_up{address="0.0.0.0",name="App · Белый список"} 0.0',
            "compono_monitor_egress_up 1.0",
            'compono_subscription_fetch_up{host="main.example"} 1.0',
            'compono_subscription_fetch_up{host="mirror.example"} 0.0',
        ]
    )
    assert parse_servers(text, "Белый список", "main.example") == {DE: False, FI: True}
    blind = text.replace("egress_up 1.0", "egress_up 0.0")
    assert parse_servers(blind, "Белый список", "main.example") is None
    stale = text.replace('main.example"} 1.0', 'main.example"} 0.0')
    assert parse_servers(stale, "Белый список", "main.example") is None
    assert parse_servers("", "Белый список", "main.example") is None


async def test_an_unreadable_monitor_changes_nothing():
    world = World()
    await OutageNotices(world.redis, world.billing, MagicMock()).tick(None)
    assert not world.redis.values


async def _press(world, data):
    callback = MagicMock(data=data, message=MagicMock(spec=Message))
    callback.answer = AsyncMock()
    callback.message.edit_reply_markup = AsyncMock()
    i18n = MagicMock(get=lambda key: key)
    await unwrap_inject(on_outage_decision)(callback, make_user(), world.redis, i18n)
    return callback.answer.await_args.args


async def test_the_button_answers_what_happened():
    world = World()
    await world.minutes(11, (DE,))
    send = world.offers[0].reply_markup.inline_keyboard[0][0].callback_data
    assert await _press(world, send) == ("ntf-outage-answer-send",)
    assert await _press(world, send) == ("ntf-outage-answer-decided",)
    assert await _press(world, "out:send:down:1") == ("ntf-outage-answer-late",)
    assert await _press(world, "out:send:down") == ()
    assert await _press(world, "out:drop:down:1") == ()


def test_only_admins_reach_the_buttons():
    filters = [f.callback for f in router.callback_query._handler.filters]
    assert [type(f).__name__ for f in filters] == ["PrivilegedFilter"]


async def test_the_audience_is_billings_active_customers():
    client = BillingClient.__new__(BillingClient)
    client._direct_request = AsyncMock(return_value=[{"TelegramID": 5}, {"TelegramID": 6}])
    assert await client.active_customer_ids() == [5, 6]
    assert client._direct_request.await_args.kwargs["params"] == {"audience": "SUBSCRIBED"}
