"""Which payment methods the bot sells with.

Telegram Stars is always offered. Ruble gateways (Platega SBP and the other ruble gateways the bot
offered before v0.61.5) are offered next to Stars while APP_BOT_RUBLE_PAYMENTS is on (the default,
owner decision 2026-11-18). With it off the bot sells for Telegram Stars only (bot terms 6.2) and
points people who want rubles to @compono_support. Crypto through Plaidly is offered after them
while APP_BOT_CRYPTO_PAYMENTS is on (off by default, COM-232), in the coins APP_BOT_CRYPTO_ASSETS
lists. The other crypto gateways and TON never appear in the bot checkout, whatever billing's
is_active flag says.

Telegram invoices (pre-checkout, successful_payment) are always Stars: use is_stars_gateway there.
"""

from typing import Any, Iterable, Optional

from src.core.config.base import BaseConfig
from src.core.crypto_assets import CRYPTO_ASSETS_BY_ID, STABLECOINS, CryptoAsset
from src.core.enums import Currency, PaymentGatewayType, PlanType, PurchaseType
from src.infrastructure.billing.client import BillingClient
from src.infrastructure.billing.converters import billing_price_details_to_dto
from src.models.dto import PriceDetailsDto

STARS_GATEWAYS = frozenset({PaymentGatewayType.TELEGRAM_STARS.value})
CRYPTO_GATEWAYS = frozenset({PaymentGatewayType.PLAIDLY.value})
# Ruble gateways the pre-v0.61.5 checkout offered. PLATEGA_CRYPTO, CRYPTOMUS, HELEKET, CRYPTOPAY and
# TON stay out of the bot.
RUBLE_GATEWAYS = frozenset(
    {
        PaymentGatewayType.PLATEGA.value,
        PaymentGatewayType.YOOKASSA.value,
        PaymentGatewayType.YOOMONEY.value,
        PaymentGatewayType.ROBOKASSA.value,
    }
)
# Kept for the Stars-only mode and Stars-only callers.
BOT_PAYMENT_GATEWAYS = STARS_GATEWAYS
BOT_CURRENCY = Currency.XTR.value
BOT_CHANNELS = ("BOT", "ALL")
RUBLE_SUPPORT_URL = "https://t.me/compono_support"


class BotPaymentsConfig(BaseConfig, env_prefix="APP_BOT_"):
    ruble_payments: bool = True
    crypto_payments: bool = False
    crypto_assets: str = "usdc-sol"


def ruble_payments_enabled() -> bool:
    """APP_BOT_RUBLE_PAYMENTS (default true). Read on every call so a test or restart flips it."""
    return BotPaymentsConfig().ruble_payments


def offered_crypto_assets() -> list[CryptoAsset]:
    """Coins the bot sells for, in the configured order; empty while crypto is off.

    Crypto needs the ruble mode: with it off every screen says the bot sells for Stars only.
    """
    config = BotPaymentsConfig()
    if not (config.ruble_payments and config.crypto_payments):
        return []
    ids = [asset_id.strip() for asset_id in config.crypto_assets.split(",")]
    assets = [CRYPTO_ASSETS_BY_ID[i] for i in ids if i in CRYPTO_ASSETS_BY_ID]
    return [asset for asset in assets if asset.token in STABLECOINS]


def gateway_value(gateway_type: Any) -> str:
    return gateway_type.value if hasattr(gateway_type, "value") else str(gateway_type)


def is_stars_gateway(gateway_type: Any) -> bool:
    return gateway_value(gateway_type) in STARS_GATEWAYS


def is_crypto_gateway(gateway_type: Any) -> bool:
    return gateway_value(gateway_type) in CRYPTO_GATEWAYS


def allowed_gateway_types() -> frozenset[str]:
    if not ruble_payments_enabled():
        return STARS_GATEWAYS
    if offered_crypto_assets():
        return STARS_GATEWAYS | RUBLE_GATEWAYS | CRYPTO_GATEWAYS
    return STARS_GATEWAYS | RUBLE_GATEWAYS


def is_bot_payment_gateway(gateway_type: Any) -> bool:
    """True for a method the bot may create a payment with (Stars, rubles and crypto when on)."""
    return gateway_value(gateway_type) in allowed_gateway_types()


def bot_gateways(gateways: Iterable[Any]) -> list[Any]:
    """Billing gateway rows the bot may offer: active, BOT/ALL channel, an allowed type.

    Crypto comes last: callers take the first row for a free order, and crypto needs a coin choice.
    """
    allowed = allowed_gateway_types()
    rows = [
        g
        for g in gateways
        if g.IsActive and g.Channel in BOT_CHANNELS and gateway_value(g.Type) in allowed
    ]
    return sorted(rows, key=lambda g: is_crypto_gateway(g.Type))


async def display_currency(billing: Any) -> str:
    """Currency of the prices the bot shows: billing's default (RUB) with rubles on, else XTR."""
    if ruble_payments_enabled():
        return await billing.get_default_currency()
    return BOT_CURRENCY


async def offered_plan(billing: Any, telegram_id: int, plan_id: int) -> Optional[Any]:
    """The plan only if billing's plan list offers it to this user, else None.

    Billing's payment creation accepts any plan id, so every checkout entry (a plan button, an
    old reminder, the 30% offer) must sell only an offered plan: never the trial, the proxy plan
    (billing records it without the user's discount, the invoice would carry it) or an archived
    plan.
    """
    if not plan_id:
        return None
    offered = await billing.get_available_plans(telegram_id)
    return next((p for p in offered if p.ID == plan_id), None)


async def recorded_pricing(billing: BillingClient, payment_id: Any) -> PriceDetailsDto:
    transaction = await billing.get_transaction(payment_id)
    if transaction is None or transaction.Pricing is None:
        raise ValueError(f"Payment '{payment_id}' has no recorded price in billing")
    return billing_price_details_to_dto(transaction.Pricing)


async def new_purchase_superseded(billing: BillingClient, transaction: Any) -> bool:
    """True when billing would complete this NEW payment and buy nothing.

    Billing skips a NEW purchase when the user's current subscription was created after the
    payment (its retry guard in PurchaseSubscription): a trial taken or another order bought since.
    A proxy payment never reaches that guard (billing grants it in HandlePaymentSucceeded), so a
    newer VPN subscription does not stop it.
    """
    if transaction.PurchaseType != PurchaseType.NEW.value or transaction.CreatedAt is None:
        return False
    if getattr(transaction.Plan, "type", None) == PlanType.PROXY.value:
        return False
    current = await billing.get_current_subscription(transaction.UserTelegramID)
    return bool(current and current.CreatedAt and current.CreatedAt > transaction.CreatedAt)
