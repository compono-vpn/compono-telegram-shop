"""APP_BOT_CRYPTO_PAYMENTS=true (COM-232): Plaidly next to rubles and Stars, off by default."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError

from src.bot.keyboards import get_crypto_payment_keyboard
from src.bot.routers.subscription.getters import (
    confirm_getter,
    crypto_asset_getter,
    payment_method_getter,
)
from src.bot.routers.subscription.handlers import (
    _select_duration,
    on_crypto_asset_select,
    on_payment_method_select,
)
from src.bot.states import Subscription
from src.core.config import AppConfig
from src.core.constants import GOTO_PREFIX
from src.core.enums import PaymentGatewayType
from src.infrastructure.billing.models import BillingPriceDetails
from src.infrastructure.kafka.consumer import UserNotificationConsumer
from src.services import bot_payments
from src.services.bot_payments import bot_gateways, is_bot_payment_gateway, offered_crypto_assets
from src.services.notification import NotificationService
from src.services.user import UserService
from tests.conftest import (
    make_experiment_service,
    make_i18n,
    make_user,
    recorded_price,
    unwrap_inject,
)
from tests.test_ruble_payments import _hub
from tests.test_stars_only import _billing, _dm, _NoIncentive, _plan, invoice, row  # noqa: F401

pytestmark = pytest.mark.rubles

CHECKOUT = "https://checkout.plaidly.io/ps_1"
ROWS = [
    row("PLAIDLY", currency="USD"),
    row("PLATEGA"),
    row("TELEGRAM_STARS", currency="XTR"),
]


@pytest.fixture
def crypto(monkeypatch):
    monkeypatch.setenv("APP_BOT_CRYPTO_PAYMENTS", "true")


@pytest.fixture
def two_coins(crypto, monkeypatch):
    monkeypatch.setenv("APP_BOT_CRYPTO_ASSETS", "usdc-sol, usdt-sol")


def _checkout(rows=ROWS):
    billing = _billing(rows)
    billing.create_payment.side_effect = lambda **_: MagicMock(ID=str(uuid4()), URL=CHECKOUT)
    dm = _dm(_plan())
    dm.dialog_data["selected_duration"] = 30
    return billing, dm


async def _press(handler, dm, billing, value, redis=None):
    await unwrap_inject(handler)(
        MagicMock(), MagicMock(), dm, value, billing, make_experiment_service(),
        _NoIncentive(), AsyncMock(), redis or AsyncMock(),
    )  # fmt: skip


def _pending(gateway="PLAIDLY", age=timedelta()):
    price = recorded_price()
    price.GatewayType = gateway
    price.CreatedAt = datetime.now(timezone.utc) - age
    return price


class TestSwitch:
    def test_crypto_is_off_by_default(self, monkeypatch):
        monkeypatch.delenv("APP_BOT_CRYPTO_PAYMENTS", raising=False)
        assert bot_payments.BotPaymentsConfig().crypto_payments is False
        assert not is_bot_payment_gateway("PLAIDLY")
        assert [g.Type for g in bot_gateways(ROWS)] == ["PLATEGA", "TELEGRAM_STARS"]

    def test_crypto_is_offered_last(self, crypto):
        assert [g.Type for g in bot_gateways(ROWS)] == ["PLATEGA", "TELEGRAM_STARS", "PLAIDLY"]

    @pytest.mark.parametrize("kind", ["PLATEGA_CRYPTO", "CRYPTOMUS", "HELEKET", "CRYPTOPAY", "TON"])
    def test_other_crypto_methods_stay_out(self, crypto, kind):
        assert not is_bot_payment_gateway(kind)

    def test_crypto_needs_the_ruble_mode(self, crypto, monkeypatch):
        monkeypatch.setenv("APP_BOT_RUBLE_PAYMENTS", "false")
        assert not is_bot_payment_gateway("PLAIDLY")

    def test_only_known_stablecoins_are_offered(self, crypto, monkeypatch):
        monkeypatch.setenv("APP_BOT_CRYPTO_ASSETS", "sol,usdt-sol,nonsense, usdc-sol")
        assert [a.id for a in offered_crypto_assets()] == ["usdt-sol", "usdc-sol"]

    def test_without_a_usable_coin_crypto_is_not_offered(self, crypto, monkeypatch):
        monkeypatch.setenv("APP_BOT_CRYPTO_ASSETS", "sol")
        assert not is_bot_payment_gateway("PLAIDLY")


class TestCheckout:
    async def _methods(self, billing, dm):
        result = await unwrap_inject(payment_method_getter)(
            dm, make_user(), billing, make_i18n(), MagicMock(), _NoIncentive()
        )
        return [m["gateway_type"] for m in result["payment_methods"]]

    async def test_a_plan_without_a_dollar_price_keeps_the_other_methods(self, crypto):
        billing, dm = _checkout()

        async def price(currency, **_):
            if currency == "USD":
                raise ValueError("no price")
            return BillingPriceDetails(original_amount="119", final_amount="119")

        billing.calculate_price.side_effect = price
        assert await self._methods(billing, dm) == [
            PaymentGatewayType.PLATEGA,
            PaymentGatewayType.TELEGRAM_STARS,
        ]

    async def test_the_banner_and_the_buttons_name_what_is_paid(self, crypto):
        billing, dm = _checkout()

        async def price(currency, **_):
            amount = "1.49" if currency == "USD" else "119"
            return BillingPriceDetails(original_amount=amount, final_amount=amount)

        billing.calculate_price.side_effect = price
        screen = await unwrap_inject(payment_method_getter)(
            dm, make_user(), billing, _hub(), MagicMock(), _NoIncentive()
        )
        assert [m["label"] for m in screen["payment_methods"]] == [
            "СБП · 119 ₽",
            "Telegram Stars · 119 ★",
            "Криптовалюта · 1,49 $",
        ]
        assert screen["card"].label.endswith("на месяц") and screen["card"].big == "119 ₽"

        await _press(on_payment_method_select, dm, billing, PaymentGatewayType.PLATEGA)
        screen = await unwrap_inject(confirm_getter)(dm, _hub(), billing)
        assert (screen["card"].label, screen["card"].big) == ("«Старт» на месяц", "119 ₽")
        assert screen["price_text"] == "119 ₽"

    async def test_one_coin_goes_straight_to_the_payment_page(self, crypto):
        billing, dm = _checkout()
        redis = AsyncMock()
        await _press(on_payment_method_select, dm, billing, PaymentGatewayType.PLAIDLY, redis)

        kwargs = billing.create_payment.await_args.kwargs
        assert (kwargs["gateway_type"], kwargs["currency"]) == ("PLAIDLY", "USD")
        assert kwargs["gateway_metadata"] == {"chain": "solana", "token": "USDC"}
        assert dm.dialog_data["payment_url"] == CHECKOUT
        dm.switch_to.assert_awaited_once_with(state=Subscription.CONFIRM)

        redis.zadd.assert_not_awaited()
        assert redis.set.await_args.args[1] == dm.dialog_data["payment_id"]

        screen = await unwrap_inject(confirm_getter)(dm, make_i18n(), billing)
        assert (screen["url"], screen["is_webapp"]) == (CHECKOUT, True)
        assert not screen["can_change_crypto_asset"]
        assert screen["currency"] == "$"

    async def test_another_method_after_crypto_shows_no_crypto_instructions(self, crypto):
        billing, dm = _checkout()

        async def text():
            screen = await unwrap_inject(confirm_getter)(dm, make_i18n(), billing)
            screen["period"] = "30 дней"
            screen["devices"] = screen["traffic"] = "5"
            return _hub().get("msg-subscription-confirm", **screen)

        await _press(on_payment_method_select, dm, billing, PaymentGatewayType.PLAIDLY)
        assert "ровно ту сумму" in await text()
        await _press(on_payment_method_select, dm, billing, PaymentGatewayType.PLATEGA)
        shown = await text()
        assert "USDC" not in shown and "ровно ту сумму" not in shown

    async def test_several_coins_open_the_choice(self, two_coins):
        billing, dm = _checkout()
        await _press(on_payment_method_select, dm, billing, PaymentGatewayType.PLAIDLY)
        billing.create_payment.assert_not_awaited()
        dm.switch_to.assert_awaited_once_with(state=Subscription.CRYPTO_ASSET)
        shown = (await crypto_asset_getter(dm))["crypto_assets"]
        assert [a["id"] for a in shown] == ["usdc-sol", "usdt-sol"]

        await _press(on_crypto_asset_select, dm, billing, "usdt-sol")
        metadata = billing.create_payment.await_args.kwargs["gateway_metadata"]
        assert metadata == {"chain": "solana", "token": "USDT"}
        screen = await unwrap_inject(confirm_getter)(dm, make_i18n(), billing)
        assert screen["can_change_crypto_asset"]

    async def test_a_coin_that_is_not_offered_creates_nothing(self, crypto):
        billing, dm = _checkout()
        for asset_id in ("sol", "usdt-sol", "nonsense"):
            await _press(on_crypto_asset_select, dm, billing, asset_id)
        billing.create_payment.assert_not_awaited()

    @pytest.mark.parametrize(
        ("age", "created"), [(timedelta(minutes=5), 1), (timedelta(minutes=50), 2)]
    )
    async def test_an_open_page_is_reused_and_a_closing_one_is_not(self, crypto, age, created):
        billing, dm = _checkout()
        await _press(on_payment_method_select, dm, billing, PaymentGatewayType.PLAIDLY)
        billing.get_transaction.return_value = _pending(age=age)
        await _press(on_payment_method_select, dm, billing, PaymentGatewayType.PLAIDLY)
        assert billing.create_payment.await_count == created

    async def test_an_old_ruble_payment_is_still_reused(self, crypto):
        billing, dm = _checkout()
        await _press(on_payment_method_select, dm, billing, PaymentGatewayType.PLATEGA)
        billing.get_transaction.return_value = _pending("PLATEGA", timedelta(minutes=50))
        await _press(on_payment_method_select, dm, billing, PaymentGatewayType.PLATEGA)
        assert billing.create_payment.await_count == 1

    async def test_crypto_as_the_only_method_is_not_picked_silently(self, crypto):
        billing, dm = _checkout([row("PLAIDLY", currency="USD")])
        await _select_duration(
            dm, 30, billing=billing, experiment_service=make_experiment_service(),
            channel_incentive_service=_NoIncentive(), notification_service=AsyncMock(),
            redis_client=AsyncMock(),
        )  # fmt: skip
        billing.create_payment.assert_not_awaited()
        dm.switch_to.assert_awaited_once_with(state=Subscription.PAYMENT_METHOD)


NOTICE = {
    "telegram_id": 777,
    "type": "crypto_payment",
    "payment_id": "p1",
    "received": "1.5",
    "expected": "4.99",
    "missing": "3.49",
    "token": "USDC",
    "chain": "solana",
    "payment_url": CHECKOUT,
}


async def _deliver(payload, user, error=None):
    notifications = AsyncMock()
    notifications.notify_user.side_effect = error
    users = SimpleNamespace(get=AsyncMock(return_value=user))
    config = SimpleNamespace(support_desk_enabled=False)
    services = {
        UserService: users, NotificationService: notifications, AppConfig: config
    }
    request = SimpleNamespace(get=AsyncMock(side_effect=services.__getitem__))
    container = MagicMock()
    container.return_value.__aenter__ = AsyncMock(return_value=request)
    container.return_value.__aexit__ = AsyncMock(return_value=False)
    await UserNotificationConsumer(MagicMock(), container)._handle_message(payload)
    return notifications.notify_user


class TestNotices:
    @pytest.mark.parametrize(
        ("outcome", "words", "buttons"),
        [
            ("underpaid", ["1.5 из 4.99 USDC", "3.49 USDC", "Solana"], [CHECKOUT]),
            ("expired", ["4.99 USDC"], [GOTO_PREFIX]),
            ("expired_underpaid", ["1.5 из 4.99 USDC"], []),
        ],
    )
    async def test_the_customer_reads_what_happened(self, outcome, words, buttons):
        notify = await _deliver({**NOTICE, "outcome": outcome}, make_user(telegram_id=777))
        payload = notify.await_args.kwargs["payload"]
        text = _hub().get(payload.i18n_key, **payload.i18n_kwargs)
        plain = text.replace("\u2068", "").replace("\u2069", "")
        for word in words:
            assert word in plain
        targets = [
            b.url or b.callback_data for r in payload.reply_markup.inline_keyboard for b in r
        ]
        assert len(targets) == len(buttons) + 1
        assert all(want in got for want, got in zip(buttons, targets))
        assert targets[-1] == "https://t.me/compono_support"
        assert payload.auto_delete_after is None

    async def test_needs_review_carries_only_the_price(self):
        message = {
            "telegram_id": 777, "type": "crypto_payment", "payment_id": "p1",
            "outcome": "needs_review", "expected": "4.99",
        }  # fmt: skip
        notify = await _deliver(message, make_user(telegram_id=777))
        payload = notify.await_args.kwargs["payload"]
        assert "4.99" in _hub().get(payload.i18n_key, **payload.i18n_kwargs)

    async def test_an_unknown_outcome_or_user_sends_nothing(self):
        assert not (await _deliver({**NOTICE, "outcome": "new"}, make_user())).await_count
        assert not (await _deliver({**NOTICE, "outcome": "expired"}, None)).await_count

    async def test_a_message_telegram_refuses_does_not_hold_up_the_next_ones(self):
        refused = TelegramBadRequest(method=MagicMock(), message="chat not found")
        sent = await _deliver({**NOTICE, "outcome": "expired"}, make_user(), refused)
        assert sent.await_count == 1

    async def test_a_temporary_failure_is_retried(self):
        broken = TelegramNetworkError(method=MagicMock(), message="timeout")
        with pytest.raises(TelegramNetworkError):
            await _deliver({**NOTICE, "outcome": "expired"}, make_user(), broken)

    def test_an_underpaid_notice_without_a_page_has_no_dead_button(self):
        keyboard = get_crypto_payment_keyboard("underpaid", "")
        assert [b.text for r in keyboard.inline_keyboard for b in r] == ["btn-ruble-support"]
