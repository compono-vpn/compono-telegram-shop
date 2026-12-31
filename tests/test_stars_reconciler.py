from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiogram.exceptions import TelegramRetryAfter
from aiogram.methods import GetStarTransactions
from aiogram.types import StarTransaction, StarTransactions, TransactionPartnerUser, User

from src.core.enums import UserRole
from src.services import stars_reconciler
from src.services.stars_charges import CHARGE_KEY
from src.services.stars_reconciler import (
    CHECKED_KEY,
    SINCE_KEY,
    UNREAD_ALERT_KEY,
    StarsLedgerUnreadError,
    StarsReconciler,
)
from tests.conftest import make_user

UID = 555
PAYMENT_ID = "6f1c1f0e-8a0b-4a43-9a51-2a3c2f6d9b11"
NOW = datetime(2026, 12, 26, 12, 0, tzinfo=timezone.utc)


def _partner(payload: str | None = PAYMENT_ID) -> TransactionPartnerUser:
    return TransactionPartnerUser(
        transaction_type="invoice_payment",
        user=User(id=UID, is_bot=False, first_name="A"),
        invoice_payload=payload,
    )


def paid(charge="ch1", ago=timedelta(minutes=20), payload=PAYMENT_ID) -> StarTransaction:
    return StarTransaction(id=charge, amount=119, date=NOW - ago, source=_partner(payload))


def returned(charge="ch1", ago=timedelta(minutes=10)) -> StarTransaction:
    return StarTransaction(id=charge, amount=119, date=NOW - ago, receiver=_partner())


class FakeRedis:
    def __init__(self, first: str | None = None) -> None:
        self.lifetimes = {}
        self.data = {SINCE_KEY: (NOW - timedelta(days=30)).isoformat()}
        if first:
            self.data[CHARGE_KEY.format(payment_id=PAYMENT_ID)] = first

    async def set(self, key, value, nx=False, ex=None):
        if nx and key in self.data:
            return None
        self.data[key] = value
        self.lifetimes[key] = ex
        return True

    async def get(self, key):
        value = self.data.get(key)
        return value.encode() if isinstance(value, str) else value

    async def delete(self, key):
        self.data.pop(key, None)


def _reconciler(ledger, status, *, first=None, role=UserRole.USER, kind="RENEW"):
    bot = AsyncMock()
    bot.get_star_transactions.side_effect = lambda offset, limit: StarTransactions(
        transactions=ledger[offset : offset + limit]
    )
    billing = AsyncMock()
    billing.get_transaction.return_value = (
        SimpleNamespace(
            Status=status,
            GatewayType="TELEGRAM_STARS",
            PurchaseType=kind,
            Plan=SimpleNamespace(type="BOTH"),
            UserTelegramID=UID,
            CreatedAt=NOW - timedelta(minutes=40),
            UpdatedAt=NOW - timedelta(minutes=20),
        )
        if status
        else None
    )
    users = AsyncMock()
    users.get.return_value = make_user(telegram_id=UID).model_copy(update={"role": role})
    return StarsReconciler(
        bot=bot,
        billing=billing,
        user_service=users,
        notification_service=AsyncMock(),
        redis_client=FakeRedis(first),
        now=NOW,
    )


def _refunded(r) -> list[str]:
    return [
        call.kwargs["telegram_payment_charge_id"]
        for call in r.bot.refund_star_payment.await_args_list
    ]


async def test_pending_payment_is_completed():
    r = _reconciler([paid()], "PENDING")
    await r.run()
    r.billing.handle_free_payment.assert_awaited_once()
    assert _refunded(r) == []


async def test_cancelled_payment_is_refunded_and_the_user_told():
    r = _reconciler([paid()], "CANCELED")
    await r.run()
    assert _refunded(r) == ["ch1"]
    assert "вернули" in r.bot.send_message.await_args.args[1]
    r.notification_service.error_notify.assert_awaited_once()


async def test_completed_payment_is_left_alone():
    r = _reconciler([paid()], "COMPLETED")
    await r.run()
    assert _refunded(r) == []
    r.billing.handle_free_payment.assert_not_awaited()
    r.billing.refund_payment.assert_not_awaited()
    r.notification_service.error_notify.assert_not_awaited()


async def test_refund_made_in_telegram_reaches_billing():
    r = _reconciler([paid(), returned()], "COMPLETED")
    await r.run()
    r.billing.refund_payment.assert_awaited_once()


async def test_refund_of_an_old_payment_reaches_billing():
    r = _reconciler([paid(ago=timedelta(days=25)), returned()], "COMPLETED")
    await r.run()
    r.billing.refund_payment.assert_awaited_once()


@pytest.mark.parametrize("status", ["REFUNDED", "CANCELED"])
async def test_settled_refund_does_nothing(status):
    r = _reconciler([paid(), returned()], status)
    await r.run()
    r.billing.refund_payment.assert_not_awaited()
    assert _refunded(r) == []


@pytest.mark.parametrize("first, second", [("ch1", "ch2"), ("ch2", "ch1"), (None, "ch2")])
async def test_only_the_extra_charge_is_refunded(first, second):
    ledger = [paid("ch1", timedelta(minutes=30)), paid("ch2")]
    r = _reconciler(ledger, "COMPLETED", first=first)
    await r.run()
    assert _refunded(r) == [second]
    r.billing.refund_payment.assert_not_awaited()


async def test_refunded_second_charge_does_not_revoke_the_order():
    ledger = [paid("ch1", timedelta(minutes=30)), paid("ch2"), returned("ch2")]
    r = _reconciler(ledger, "COMPLETED", first="ch1")
    await r.run()
    assert _refunded(r) == []
    r.billing.refund_payment.assert_not_awaited()


@pytest.mark.parametrize("ago", [timedelta(minutes=2), timedelta(days=8)])
async def test_fresh_and_old_charges_are_not_touched(ago):
    r = _reconciler([paid(ago=ago)], "CANCELED")
    await r.run()
    r.billing.get_transaction.assert_not_awaited()


@pytest.mark.parametrize("status", [None, "REFUNDED", "FAILED"])
async def test_unclear_payment_only_alerts_once(status):
    r = _reconciler([paid()], status)
    await r.run()
    await r.run()
    assert _refunded(r) == []
    r.notification_service.error_notify.assert_awaited_once()


async def test_refused_refund_alerts_once_and_is_tried_again():
    r = _reconciler([paid()], "CANCELED")
    r.bot.refund_star_payment.side_effect = RuntimeError("CHARGE_NOT_FOUND")
    await r.run()
    await r.run()
    assert r.bot.refund_star_payment.await_count == 2
    r.notification_service.error_notify.assert_awaited_once()
    r.bot.send_message.assert_not_awaited()


async def test_developer_payments_are_ignored():
    r = _reconciler([paid(), returned()], "COMPLETED", role=UserRole.DEV)
    await r.run()
    r.billing.refund_payment.assert_not_awaited()


async def test_other_ledger_rows_are_ignored():
    r = _reconciler([paid(payload="gift"), paid(payload=None)], "CANCELED")
    await r.run()
    r.billing.get_transaction.assert_not_awaited()


async def test_every_page_is_read(monkeypatch):
    monkeypatch.setattr(stars_reconciler, "PAGE_SIZE", 2)
    filler = [paid(f"x{i}", timedelta(days=30), payload=None) for i in range(4)]
    r = _reconciler([*filler, paid()], "PENDING")
    await r.run()
    r.billing.handle_free_payment.assert_awaited_once()


async def test_one_broken_payment_does_not_stop_the_rest():
    other = "11111111-1111-4111-8111-111111111111"
    r = _reconciler([paid(), paid("ch9", payload=other)], "PENDING")
    r.billing.handle_free_payment.side_effect = [RuntimeError("billing down"), None]
    await r.run()
    r.notification_service.error_notify.assert_awaited_once()
    assert r.billing.handle_free_payment.await_count == 2


async def test_first_run_leaves_older_charges_alone():
    r = _reconciler([paid()], "CANCELED")
    r.redis_client.data.clear()
    await r.run()
    r.billing.get_transaction.assert_not_awaited()


def _current(r, minutes_ago):
    created = NOW - timedelta(minutes=minutes_ago)
    r.billing.get_current_subscription.return_value = SimpleNamespace(CreatedAt=created)


async def test_order_that_would_buy_nothing_waits_for_the_cancel():
    r = _reconciler([paid()], "PENDING", kind="NEW")
    _current(r, 10)
    await r.run()
    r.billing.handle_free_payment.assert_not_awaited()
    assert _refunded(r) == []


@pytest.mark.parametrize("sub_age, reported", [(19, True), (30, False), (None, False)])
async def test_refund_cuts_only_the_subscription_the_payment_created(sub_age, reported):
    r = _reconciler([paid(), returned(ago=timedelta(minutes=6))], "COMPLETED", kind="NEW")
    r.billing.get_current_subscription.return_value = None
    if sub_age is not None:
        _current(r, sub_age)
    await r.run()
    assert r.billing.refund_payment.await_count == int(reported)
    assert r.notification_service.error_notify.await_count == int(not reported)


async def test_kept_charge_is_recorded_for_late_updates():
    r = _reconciler([paid("ch1", timedelta(minutes=30)), paid("ch2")], "COMPLETED")
    await r.run()
    assert r.redis_client.data[CHARGE_KEY.format(payment_id=PAYMENT_ID)] == "ch1"


async def test_charge_refunded_by_the_handler_is_not_an_error():
    r = _reconciler([paid()], "CANCELED")
    r.bot.refund_star_payment.side_effect = RuntimeError("CHARGE_ALREADY_REFUNDED")
    await r.run()
    r.notification_service.error_notify.assert_not_awaited()


async def test_undelivered_alert_is_sent_on_the_next_run():
    r = _reconciler([paid()], "FAILED")
    r.notification_service.error_notify.side_effect = [RuntimeError("down")] * 2 + [None]
    with pytest.raises(RuntimeError):
        await r.run()
    await r.run()
    assert r.notification_service.error_notify.await_count == 3


def _busy(seconds: int) -> TelegramRetryAfter:
    return TelegramRetryAfter(method=GetStarTransactions(), message="slow", retry_after=seconds)


def _answers(r, *answers) -> AsyncMock:
    r.bot.get_star_transactions.side_effect = [
        answer if isinstance(answer, Exception) else StarTransactions(transactions=answer)
        for answer in answers
    ]
    r.sleep = AsyncMock()
    return r.sleep


async def test_busy_telegram_is_asked_again_after_the_wait_it_names():
    r = _reconciler([], "PENDING")
    sleep = _answers(r, _busy(8), [paid()])
    await r.run()
    sleep.assert_awaited_once_with(8)
    r.billing.handle_free_payment.assert_awaited_once()


@pytest.mark.parametrize("answers", [[_busy(8)] * 3, [_busy(3600)]])
async def test_busy_telegram_leaves_the_work_to_the_next_run(answers):
    r = _reconciler([paid()], "PENDING")
    r.sleep = AsyncMock()
    r.redis_client.data[CHECKED_KEY] = (NOW - timedelta(minutes=359)).isoformat()
    r.bot.get_star_transactions.side_effect = answers
    await r.run()
    assert r.sleep.await_count == len(answers) - 1
    r.billing.handle_free_payment.assert_not_awaited()
    assert r.redis_client.data[CHECKED_KEY] == (NOW - timedelta(minutes=359)).isoformat()


async def test_other_failures_are_reported_at_once():
    r = _reconciler([paid()], "PENDING")
    r.bot.get_star_transactions.side_effect = RuntimeError("broken")
    with pytest.raises(RuntimeError):
        await r.run()
    assert CHECKED_KEY not in r.redis_client.data


async def test_telegram_busy_for_six_hours_is_reported_once():
    r = _reconciler([paid()], "PENDING")
    r.redis_client.data[CHECKED_KEY] = (NOW - timedelta(hours=6)).isoformat()
    r.bot.get_star_transactions.side_effect = [_busy(3600)] * 3
    with pytest.raises(StarsLedgerUnreadError, match="6 ч"):
        await r.run()
    await r.run()
    await r.run()
    assert r.redis_client.lifetimes[UNREAD_ALERT_KEY] == 24 * 3600


async def test_read_ledger_lets_the_next_long_wait_be_reported():
    r = _reconciler([paid()], "COMPLETED")
    r.redis_client.data[UNREAD_ALERT_KEY] = "1"
    await r.run()
    r.redis_client.data[CHECKED_KEY] = (NOW - timedelta(hours=6)).isoformat()
    r.bot.get_star_transactions.side_effect = [_busy(3600)]
    with pytest.raises(StarsLedgerUnreadError):
        await r.run()


async def test_busy_telegram_with_no_earlier_check_starts_the_wait():
    r = _reconciler([paid()], "PENDING")
    r.bot.get_star_transactions.side_effect = [_busy(3600)]
    await r.run()
    assert r.redis_client.data[CHECKED_KEY] == NOW.isoformat()


async def test_read_ledger_restarts_the_wait():
    r = _reconciler([paid()], "COMPLETED")
    r.redis_client.data[CHECKED_KEY] = (NOW - timedelta(hours=9)).isoformat()
    await r.run()
    assert r.redis_client.data[CHECKED_KEY] == NOW.isoformat()


async def test_charge_seen_on_two_pages_is_not_refunded_as_a_second_one(monkeypatch):
    monkeypatch.setattr(stars_reconciler, "PAGE_SIZE", 1)
    r = _reconciler([], "PENDING")
    _answers(r, [paid()], _busy(8), [paid()], [])
    await r.run()
    assert _refunded(r) == []
    r.billing.handle_free_payment.assert_awaited_once()
