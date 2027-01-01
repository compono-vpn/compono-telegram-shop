from __future__ import annotations

import asyncio
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Any, Optional
from uuid import UUID

from aiogram import Bot
from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fluentogram import TranslatorHub
from loguru import logger
from pydantic import BaseModel
from redis.asyncio import Redis

from src.bot.banner_card import Card
from src.bot.menu_card import offer_card, subscription_card, trial_card
from src.bot.plan_screen import (
    MONTH_DAYS,
    format_limits,
    format_period,
    plan_for_period,
    plan_title,
    price_text,
)
from src.bot.proxy_view import free_url, load_proxy_view, primary_desktop_url, primary_phone_url
from src.bot.routers.menu.handlers import _record_trial_activation
from src.bot.routers.subscription.checkout_experiments import build_checkout_context
from src.bot.routers.subscription.month_offer import MonthOffer, month_offer
from src.bot.screen_views import saw_screen
from src.core.config import AppConfig
from src.core.constants import API_V1
from src.core.enums import PurchaseType, SubscriptionStatus, SupportTopic
from src.core.i18n.texts import choose_language, speaking, t
from src.core.utils.formatters import format_user_log as log
from src.infrastructure.billing import BillingClient, billing_price_details_to_dto
from src.infrastructure.billing.client import BillingClientError
from src.infrastructure.billing.converters import (
    billing_gateway_to_dto,
    billing_plan_to_dto,
    billing_settings_to_dto,
)
from src.models.dto import PlanDto, UserDto
from src.services.bot_payments import (
    bot_gateways,
    display_currency,
    is_crypto_gateway,
    is_stars_gateway,
    offered_crypto_assets,
    offered_plan,
)
from src.services.channel_incentive import ChannelIncentiveService
from src.services.dedicated_ip import is_ultra_tag
from src.services.experiment import ExperimentService
from src.services.notification import NotificationService
from src.services.referral import ReferralService
from src.services.remnawave import RemnawaveService
from src.services.settings import SettingsService
from src.services.subscription import SubscriptionService
from src.services.support_desk import support_link
from src.services.trial_activation import Connection, load_connection
from src.services.user import UserService

from .auth import current_user, telegram_id
from .checkout import CheckoutSession, can_buy, create_payment, purchase_type_for
from .words import words

PREFIX = f"{API_V1}/app"
PRICES_AT_ONCE = 6

router = APIRouter(prefix=PREFIX)
CurrentUser = Annotated[UserDto, Depends(current_user)]


class Choice(BaseModel):
    plan_id: int
    days: int


class PayRequest(Choice):
    method: str
    price: str


def _card(card: Card) -> dict[str, str]:
    return {"label": card.label, "big": card.big, "sub": card.sub}


def _coin() -> str:
    asset = offered_crypto_assets()[0]
    return t("coin-network", coin=asset.token, network=asset.chain.capitalize())


def _change_note(user: UserDto, plan: PlanDto) -> str:
    if purchase_type_for(user, plan.id) != PurchaseType.CHANGE:
        return ""
    current = user.current_subscription
    return t("change-note-endless" if current and current.is_unlimited else "change-note")


def _connect_label(connection: Connection) -> str:
    if not connection.used:
        return t("btn-menu-connect")
    return t("btn-menu-connect-more" if connection.takes_another_device else "btn-menu-guide")


def _connect_url(connection: Connection, subscription_url: str, website_url: str) -> str:
    if connection.needs_only_the_guide:
        return SubscriptionService.build_guide_url(subscription_url, website_url)
    return SubscriptionService.build_connect_url(subscription_url, website_url)


def _buy_label(paid: bool, out_of_traffic: bool, offer: Optional[MonthOffer]) -> str:
    if out_of_traffic:
        return t("btn-menu-change")
    if paid:
        return t("btn-menu-renew")
    return t("btn-app-buy-from", price=offer.price) if offer else t("btn-app-buy")


async def _purchases_open(user: UserDto, settings_service: SettingsService) -> bool:
    if not can_buy(user):
        return False
    return user.is_privileged or (await settings_service.get()).purchases_allowed


async def _chosen_plan(
    billing: BillingClient, user: UserDto, choice: Choice, settings_service: SettingsService
) -> PlanDto:
    if not await _purchases_open(user, settings_service):
        raise HTTPException(403, "purchases_closed")
    row = await offered_plan(billing, user.telegram_id, choice.plan_id)
    plan = billing_plan_to_dto(row) if row else None
    if plan is None or not plan.get_duration(choice.days):
        raise HTTPException(404, "plan_not_offered")
    return plan


class Prices:
    """Asks billing for the price the bot shows and charges for the same choice."""

    def __init__(
        self, billing: BillingClient, experiments: ExperimentService, user: UserDto, discount: Any
    ) -> None:
        self.billing = billing
        self.experiments = experiments
        self.user = user
        self.discount = discount
        self.limit = asyncio.Semaphore(PRICES_AT_ONCE)

    async def get(self, plan: PlanDto, days: int, currency: str) -> Any:
        if plan.id is None:
            raise ValueError("Plan has no id")
        context = build_checkout_context(
            self.experiments,
            self.user,
            plan=plan,
            duration_days=days,
            purchase_type=purchase_type_for(self.user, plan.id),
        )
        async with self.limit:
            details = await self.billing.calculate_price(
                telegram_id=self.user.telegram_id,
                plan_id=plan.id,
                duration_days=days,
                currency=currency,
                experiment=context.billing_experiment if context else None,
                channel_discount=self.discount,
            )
        return billing_price_details_to_dto(details)


@router.get("/words")
@inject
async def app_words(
    config: FromDishka[AppConfig],
    bot: FromDishka[Bot],
    user_service: FromDishka[UserService],
    code: str = "",
    authorization: Annotated[str, Header()] = "",
) -> dict[str, str]:
    """Open to anyone: the words also explain why somebody may not enter."""
    try:
        user = await user_service.get(telegram_id(authorization, bot.token))
    except HTTPException:
        user = None
    language = user.language if user else choose_language(code, config.locales)
    with speaking(language):
        return {"language": language.value, **words()}


@router.get("/me")
@inject
async def me(
    user: CurrentUser,
    config: FromDishka[AppConfig],
    bot: FromDishka[Bot],
    billing: FromDishka[BillingClient],
    experiment_service: FromDishka[ExperimentService],
    channel_incentive_service: FromDishka[ChannelIncentiveService],
    referral_service: FromDishka[ReferralService],
    settings_service: FromDishka[SettingsService],
    remnawave_service: FromDishka[RemnawaveService],
    translator_hub: FromDishka[TranslatorHub],
    again: bool = False,
) -> dict[str, Any]:
    subscription = user.current_subscription
    paid = bool(subscription and not subscription.is_trial)
    active = bool(subscription and subscription.is_active)
    # Renewing does not reset the traffic, so only another plan helps.
    out_of_traffic = bool(
        paid and subscription and subscription.get_status == SubscriptionStatus.LIMITED
    )
    buying = await _purchases_open(user, settings_service)

    trial = None
    if not subscription and not await billing.has_used_trial(user.telegram_id):
        if await experiment_service.is_trial_offer_enabled(user):
            trial = await billing.get_trial_plan()
    offer = None
    if buying and not paid:
        offer = await month_offer(billing, experiment_service, channel_incentive_service, user)

    connection = Connection()
    if active:
        connection = await load_connection(user, remnawave_service, billing)
    if subscription:
        card = subscription_card(subscription, offer, connection.used)
    else:
        card = trial_card(trial) if trial else offer_card(offer)

    i18n = translator_hub.get_translator_by_locale(locale=user.language)
    referral = billing_settings_to_dto(await billing.get_settings()).referral
    proxy = await load_proxy_view(billing, user)
    if not again:
        saw_screen(user, "app_home")
    return {
        "card": _card(card),
        "trial": bool(trial),
        "buy": _buy_label(paid, out_of_traffic, offer) if buying else "",
        "plan_id": subscription.plan.id if paid and subscription else None,
        "out_of_traffic": out_of_traffic,
        "connect_url": _connect_url(connection, subscription.url, config.website_url)
        if active and subscription and subscription.url
        else "",
        "connect_label": _connect_label(connection),
        "connect_first": active and not connection.used,
        "connect_more": connection.takes_another_device,
        "has_devices": bool(active and subscription and subscription.has_devices_limit),
        "proxy_url": (
            (primary_phone_url(proxy) or primary_desktop_url(proxy)) if proxy.entitled else ""
        )
        or (free_url(proxy) if proxy.personal_loaded else ""),
        "support_url": await support_link(
            config, bot, SupportTopic.GENERAL, i18n.get("contact-support-help")
        ),
        "invite": {
            "url": await referral_service.get_ref_link(user.referral_code),
            "text": i18n.get("app-invite-message", invitee_discount=referral.invitee_reward.amount),
        }
        if referral.enable
        else None,
    }


@router.get("/plans")
@inject
async def plans(
    user: CurrentUser,
    billing: FromDishka[BillingClient],
    experiment_service: FromDishka[ExperimentService],
    channel_incentive_service: FromDishka[ChannelIncentiveService],
    settings_service: FromDishka[SettingsService],
) -> dict[str, Any]:
    if not await _purchases_open(user, settings_service):
        raise HTTPException(403, "purchases_closed")
    offered = [billing_plan_to_dto(p) for p in await billing.get_available_plans(user.telegram_id)]
    currency = await display_currency(billing)
    prices = Prices(
        billing, experiment_service, user, await channel_incentive_service.discount_context(user)
    )

    async def duration(plan: PlanDto, days: int) -> Optional[dict[str, Any]]:
        try:
            pricing = await prices.get(plan, days, currency)
        except Exception:
            logger.opt(exception=True).warning(f"No price for plan '{plan.id}', {days} days")
            return None
        monthly = ""
        if days > MONTH_DAYS and pricing.final_amount > 0:
            months = Decimal(12) if days == 365 else Decimal(days) / MONTH_DAYS
            each = (Decimal(str(pricing.final_amount)) / months).quantize(Decimal(1))
            monthly = t("price-monthly", price=price_text(each, currency))
        return {
            "days": days,
            "period": format_period(days),
            "price": price_text(pricing.final_amount, currency),
            "monthly": monthly,
            "discount": int(pricing.discount_percent or 0),
        }

    async def row(plan: PlanDto) -> dict[str, Any]:
        durations = await asyncio.gather(*(duration(plan, d.days) for d in plan.durations))
        return {
            "id": plan.id,
            "title": plan_title(plan.name),
            "limits": format_limits(plan, own_ip=is_ultra_tag(getattr(plan, "tag", None))),
            "change_note": _change_note(user, plan),
            "durations": [priced for priced in durations if priced],
        }

    saw_screen(user, "app_plans")
    rows = await asyncio.gather(*(row(plan) for plan in offered))
    return {"plans": [priced for priced in rows if priced["durations"]]}


@router.post("/methods")
@inject
async def methods(
    choice: Choice,
    user: CurrentUser,
    config: FromDishka[AppConfig],
    billing: FromDishka[BillingClient],
    experiment_service: FromDishka[ExperimentService],
    channel_incentive_service: FromDishka[ChannelIncentiveService],
    settings_service: FromDishka[SettingsService],
    translator_hub: FromDishka[TranslatorHub],
) -> dict[str, Any]:
    plan = await _chosen_plan(billing, user, choice, settings_service)
    i18n = translator_hub.get_translator_by_locale(locale=user.language)
    prices = Prices(
        billing, experiment_service, user, await channel_incentive_service.discount_context(user)
    )
    rows = []
    for gateway in map(billing_gateway_to_dto, bot_gateways(await billing.list_active_gateways())):
        try:
            pricing = await prices.get(plan, choice.days, gateway.currency.value)
        except Exception:
            if not is_crypto_gateway(gateway.type):
                raise
            logger.opt(exception=True).warning(f"No crypto price for plan '{plan.id}'")
            continue
        rows.append(
            {
                "id": gateway.type.value,
                "title": i18n.get("gateway-name", gateway_type=gateway.type),
                "price": price_text(pricing.final_amount, gateway.currency.value),
                "sub": _coin() if is_crypto_gateway(gateway.type) else "",
                "crypto": is_crypto_gateway(gateway.type),
                "free": pricing.is_free,
            }
        )
    saw_screen(user, "app_payment_method")
    return {
        "title": plan_for_period(plan.name, choice.days),
        "change_note": _change_note(user, plan),
        "methods": rows,
    }


@router.post("/pay")
@inject
async def pay(
    choice: PayRequest,
    user: CurrentUser,
    bot: FromDishka[Bot],
    redis_client: FromDishka[Redis],
    billing: FromDishka[BillingClient],
    notification_service: FromDishka[NotificationService],
    experiment_service: FromDishka[ExperimentService],
    channel_incentive_service: FromDishka[ChannelIncentiveService],
    settings_service: FromDishka[SettingsService],
) -> dict[str, Any]:
    plan = await _chosen_plan(billing, user, choice, settings_service)
    rows = map(billing_gateway_to_dto, bot_gateways(await billing.list_active_gateways()))
    gateway = next((row for row in rows if row.type.value == choice.method), None)
    if gateway is None:
        raise HTTPException(404, "method_not_offered")

    prices = Prices(
        billing, experiment_service, user, await channel_incentive_service.discount_context(user)
    )
    pricing = await prices.get(plan, choice.days, gateway.currency.value)
    if pricing.is_free:
        raise HTTPException(409, "free_in_bot")
    if price_text(pricing.final_amount, gateway.currency.value) != choice.price:
        raise HTTPException(409, "price_changed")

    lock = redis_client.lock(f"mini_app_pay:{user.telegram_id}", timeout=60, blocking_timeout=20)
    async with lock:
        payment = await create_payment(
            CheckoutSession(redis_client, user, bot),
            plan,
            choice.days,
            gateway.type,
            Decimal(str(pricing.final_amount)),
            billing=billing,
            notification_service=notification_service,
            experiment_service=experiment_service,
            channel_incentive_service=channel_incentive_service,
        )
    if payment is None or not payment["payment_url"]:
        raise HTTPException(502, "payment_failed")
    saw_screen(user, "app_confirm")
    return {
        "id": str(payment["payment_id"]),
        "url": payment["payment_url"],
        "invoice": is_stars_gateway(gateway.type),
    }


@router.get("/payments/{payment_id}")
@inject
async def payment_status(
    payment_id: UUID, user: CurrentUser, billing: FromDishka[BillingClient]
) -> dict[str, str]:
    transaction = await billing.get_transaction(payment_id)
    if transaction is None or transaction.UserTelegramID != user.telegram_id:
        raise HTTPException(404, "not_found")
    return {"status": transaction.Status}


@router.post("/trial")
@inject
async def start_trial(
    user: CurrentUser,
    billing: FromDishka[BillingClient],
    experiment_service: FromDishka[ExperimentService],
) -> dict[str, bool]:
    plan = None
    if not user.current_subscription and await experiment_service.is_trial_offer_enabled(user):
        plan = await billing.get_trial_plan()
    if plan is None:
        raise HTTPException(409, "trial_unavailable")
    try:
        await billing.create_trial_subscription(user.telegram_id, plan.ID)
    except BillingClientError as error:
        if error.status_code == 409 or "already used trial" in error.message:
            raise HTTPException(409, "trial_used") from None
        raise
    _record_trial_activation(experiment_service, user)
    logger.info(f"{log(user)} Started the trial in the mini app")
    return {"ok": True}


def _device(device: Any) -> dict[str, Optional[str]]:
    return {
        "id": device.hwid,
        "title": device.device_model or device.platform or "VPN",
        "sub": device.platform if device.device_model else None,
    }


@router.get("/devices")
@inject
async def devices(
    user: CurrentUser, remnawave_service: FromDishka[RemnawaveService]
) -> dict[str, Any]:
    subscription = user.current_subscription
    if not subscription:
        return {"limit": 0, "devices": []}
    found = await remnawave_service.get_devices_user(user)
    return {"limit": subscription.device_limit, "devices": [_device(d) for d in found]}


@router.delete("/devices/{device_id:path}")
@inject
async def delete_device(
    device_id: str, user: CurrentUser, remnawave_service: FromDishka[RemnawaveService]
) -> dict[str, bool]:
    owned = {device.hwid for device in await remnawave_service.get_devices_user(user)}
    if device_id not in owned:
        raise HTTPException(404, "not_found")
    await remnawave_service.delete_device(user=user, hwid=device_id)
    return {"ok": True}


def register_mini_app(app: FastAPI, dist: Path) -> None:
    app.include_router(router)
    if not (dist / "index.html").is_file():
        logger.warning("The mini app is not built, only its API is served")
        return
    assets = GZipMiddleware(StaticFiles(directory=dist / "assets"), minimum_size=1000)
    app.mount(f"{PREFIX}/assets", assets)

    @app.get(f"{PREFIX}/", include_in_schema=False)
    async def index() -> FileResponse:
        return FileResponse(dist / "index.html")
