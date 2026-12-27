"""Server notices (COM-228): three days ahead, once, only to people who really lose countries."""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter

from src.core.utils.time import MSK
from src.infrastructure.billing import BillingClient
from src.infrastructure.billing.models import (
    BillingPlan,
    BillingPlanSnapshot,
    BillingServerGraceEnding,
    BillingSubscription,
)
from src.services import server_notice
from src.services.server_notice import ServerNotices, ServerNoticesConfig
from tests.reminder_fakes import KvRedis
from tests.test_ruble_payments import _hub

HUB = _hub()
ENDS_AT = datetime(2027, 2, 28, 21, tzinfo=timezone.utc)
UNTIL = datetime(2027, 5, 3, 9, tzinfo=timezone.utc)
NOON = datetime(2027, 2, 26, 12, tzinfo=MSK)


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(server_notice.asyncio, "sleep", AsyncMock())


class World:
    def __init__(self, *endings: tuple[int, int]) -> None:
        self.redis = KvRedis()
        self.claims: set = set()
        self.sent: list[tuple[int, str]] = []
        self.errors: list[Exception] = []
        self.billing = AsyncMock()
        self.billing.list_ending_server_grace.return_value = [
            BillingServerGraceEnding(telegram_id=u, plan_id=p, ends_at=ENDS_AT) for u, p in endings
        ]
        self.billing.list_plans.return_value = [
            BillingPlan(ID=1, Name="⚡️ Старт"),
            BillingPlan(ID=2, Name="🚀 Про"),
            BillingPlan(ID=3, Name="💎 Макс"),
        ]
        self.billing.get_current_subscription.return_value = BillingSubscription(
            Status="ACTIVE", ExpireAt=UNTIL, Plan=BillingPlanSnapshot(id=2, name="🚀 Про")
        )
        self.billing.claim_user_reminder.side_effect = self._claim
        self.billing.release_user_reminder.side_effect = lambda *key: self.claims.discard(key)

    def _claim(self, *key) -> bool:
        new = key not in self.claims
        self.claims.add(key)
        return new

    async def _send(self, user, payload) -> bool:
        if self.errors:
            raise self.errors.pop(0)
        text = HUB.get(payload.i18n_key, **payload.i18n_kwargs)
        self.sent.append((user.telegram_id, text.translate({0x2068: "", 0x2069: ""})))
        return True

    async def tick(self, now: datetime = NOON) -> None:
        notifications = SimpleNamespace(notify_user=self._send)
        await ServerNotices(self.redis, self.billing, notifications).tick(now)


def test_off_by_default(monkeypatch):
    monkeypatch.delenv("APP_SERVER_NOTICES_ENABLED", raising=False)
    assert ServerNoticesConfig().enabled is False


async def test_the_texts():
    world = World((10, 2), (20, 1))
    await world.tick()
    assert world.sent == [
        (
            10,
            "1 марта на вашем тарифе Про станет 5 стран: Финляндия, Швеция, Нидерланды, "
            "Германия и Литва. Подписка работает до 3 мая, как и раньше.\n\n"
            "Все страны есть на тарифе Макс.",
        ),
        (
            20,
            "1 марта на вашем тарифе Старт станет 3 страны: Финляндия, Швеция и Нидерланды. "
            "Подписка работает до 3 мая, как и раньше.\n\n"
            "Все страны есть на тарифе Макс.",
        ),
    ]
    world.billing.list_ending_server_grace.assert_awaited_once_with(3)


async def test_once_per_person():
    world = World((10, 2))
    await world.tick()
    await world.tick()
    assert len(world.sent) == 1


@pytest.mark.parametrize("hour", [0, 11, 21])
async def test_not_outside_the_daytime(hour):
    world = World((10, 2))
    await world.tick(NOON.replace(hour=hour))
    assert world.sent == []
    assert not world.claims


async def test_other_plans_get_nothing():
    world = World((10, 3), (20, 99))
    await world.tick()
    assert world.sent == []
    assert not world.claims


async def test_no_subscription_no_message():
    world = World((10, 2))
    world.billing.get_current_subscription.return_value = None
    await world.tick()
    assert world.sent == []
    assert not world.claims


async def test_a_blocked_bot_does_not_stop_the_others():
    world = World((10, 2), (20, 2))
    world.errors = [TelegramForbiddenError(None, "blocked")]
    await world.tick()
    assert [user for user, _ in world.sent] == [20]
    await world.tick()
    assert [user for user, _ in world.sent] == [20]


async def test_telegram_asking_to_wait_is_tried_again():
    world = World((10, 2))
    world.errors = [TelegramRetryAfter(None, "slow down", 1)]
    await world.tick()
    assert world.sent == []
    await world.tick()
    assert len(world.sent) == 1


async def test_a_failing_customer_does_not_stop_the_others():
    world = World((10, 2), (20, 2))
    subscription = world.billing.get_current_subscription.return_value
    world.billing.get_current_subscription.side_effect = [RuntimeError("500"), subscription]
    await world.tick()
    assert [user for user, _ in world.sent] == [20]


async def test_a_disabled_subscription_gets_nothing():
    world = World((10, 2))
    world.billing.get_current_subscription.return_value.Status = "DISABLED"
    await world.tick()
    assert world.sent == []
    assert not world.claims


async def test_a_second_worker_waits():
    world = World((10, 2))
    world.redis.values["server_notice_lock"] = "1"
    await world.tick()
    assert world.sent == []


async def test_client_reads_billing():
    client = BillingClient.__new__(BillingClient)
    client._direct_request = AsyncMock(
        return_value=[{"telegram_id": 10, "plan_id": 2, "ends_at": "2027-02-28T21:00:00Z"}]
    )
    assert await client.list_ending_server_grace(3) == [
        BillingServerGraceEnding(telegram_id=10, plan_id=2, ends_at=ENDS_AT)
    ]
    client._direct_request.assert_awaited_once_with(
        "GET", "/server-grace/ending", params={"days": 3}
    )
