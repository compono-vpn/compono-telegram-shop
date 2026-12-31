import traceback
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Optional, TypedDict, cast
from uuid import UUID

from aiogram.types import CallbackQuery, Message
from aiogram.utils.formatting import Text
from aiogram_dialog import DialogManager, ShowMode
from aiogram_dialog.widgets.input import MessageInput
from aiogram_dialog.widgets.kbd import Button, Select
from dishka import FromDishka
from dishka.integrations.aiogram_dialog import inject
from loguru import logger
from redis.asyncio import Redis

from src.bot.keyboards import get_user_keyboard
from src.bot.plan_screen import plan_for_period, plan_label, plan_title
from src.bot.plan_screen import price_text as shown_price
from src.bot.proxy_view import (
    PROXY_DURATION_DAYS,
    format_rub,
    format_stars,
    load_proxy_view,
)
from src.bot.states import Subscription
from src.core.constants import PURCHASE_PREFIX, USER_KEY
from src.core.crypto_assets import CryptoAsset
from src.core.enums import (
    PaymentGatewayType,
    PurchaseType,
    SystemNotificationType,
    TransactionStatus,
)
from src.core.i18n.texts import t
from src.core.utils.adapter import DialogDataAdapter
from src.core.utils.formatters import format_user_log as log
from src.core.utils.message_payload import MessagePayload
from src.infrastructure.billing import (
    BillingClient,
    billing_gateway_to_dto,
    billing_plan_to_dto,
    billing_price_details_to_dto,
    billing_promocode_to_dto,
)
from src.infrastructure.billing.client import BillingClientError
from src.infrastructure.taskiq.tasks.cancel_survey import schedule_cancel_survey_check
from src.models.dto import PlanDto, PriceDetailsDto, UserDto
from src.services.bot_payments import (
    BOT_CURRENCY,
    bot_gateways,
    display_currency,
    gateway_value,
    is_bot_payment_gateway,
    is_crypto_gateway,
    offered_crypto_assets,
    offered_plan,
    recorded_pricing,
)
from src.services.channel_incentive import ChannelIncentiveService
from src.services.dedicated_ip import get_choice, send_country_prompt
from src.services.experiment import ExperimentService
from src.services.notification import NotificationService
from src.services.payment_nudge import (
    remember_latest_payment,
    schedule_payment_nudge,
)
from src.services.remnawave import RemnawaveService
from src.services.stars_invoice import create_stars_invoice_link
from src.services.subscription import SubscriptionService
from src.services.trial_activation import first_monthly_plan, get_monthly_trial_plan

from .checkout_experiments import build_checkout_context, track_checkout_event
from .getters import FROM_MENU_KEY

PAYMENT_CACHE_KEY = "payment_cache"
CURRENT_DURATION_KEY = "selected_duration"
CURRENT_METHOD_KEY = "selected_payment_method"
CRYPTO_ASSET_KEY = "selected_crypto_asset"
ONE_TAP_RENEW_KEY = "one_tap_renew"
CHOOSE_PERIOD_KEY = "choose_period"
SHOW_PLANS_KEY = "show_plans"
MONTH_OFFER_KEY = "month_offer"
MONTH_OFFER_DAYS = 30
# A crypto payment page closes after an hour, but billing keeps the payment open longer for money
# that is already on its way.
CRYPTO_PAGE_REUSE = timedelta(minutes=45)


class CachedPaymentData(TypedDict):
    payment_id: str
    payment_url: Optional[str]
    final_pricing: str


def _get_cache_key(dialog_manager: DialogManager, duration: int, gateway_type) -> str:
    """One cached payment per plan, purchase type, duration and method.

    The cache outlives a purchase-type switch («Изменить» → back → «Продлить» keeps it), so a key
    without the plan and the purchase type reused one plan's invoice under another plan's name.
    """
    plan = DialogDataAdapter(dialog_manager).load(PlanDto)
    plan_id = plan.id if plan else None
    purchase_type = dialog_manager.dialog_data.get("purchase_type")
    pt = purchase_type.value if hasattr(purchase_type, "value") else str(purchase_type)
    gt = gateway_type.value if hasattr(gateway_type, "value") else str(gateway_type)
    return f"{plan_id}:{pt}:{duration}:{gt}"


def _load_payment_data(dialog_manager: DialogManager) -> dict[str, CachedPaymentData]:
    if PAYMENT_CACHE_KEY not in dialog_manager.dialog_data:
        dialog_manager.dialog_data[PAYMENT_CACHE_KEY] = {}
    return cast(dict[str, CachedPaymentData], dialog_manager.dialog_data[PAYMENT_CACHE_KEY])


CURRENT_PAYMENT_KEYS = ("payment_id", "payment_url", "final_pricing")


def _drop_current_payment(dialog_manager: DialogManager) -> None:
    """Forget the payment the confirm screen shows, before a new one is made for a new choice.

    The confirm screen reads the payment from dialog data; a failed creation must never leave the
    previous choice's invoice there (it showed one plan and sold another).
    """
    for key in CURRENT_PAYMENT_KEYS:
        dialog_manager.dialog_data.pop(key, None)


def _crypto_page_closing(transaction: Any) -> bool:
    if not is_crypto_gateway(transaction.GatewayType) or transaction.CreatedAt is None:
        return False
    created = transaction.CreatedAt
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) - created > CRYPTO_PAGE_REUSE


async def _reusable_payment(
    dialog_manager: DialogManager, billing: BillingClient, cache_key: str
) -> Optional[CachedPaymentData]:
    """The payment made earlier in this dialog for the same choice, while billing can complete it.

    Billing cancels a PENDING payment after 30-60 minutes; its invoice is then refused at
    pre-checkout, so a new payment is needed. A PENDING one is kept, also when it was already
    charged (billing is completing it): a new payment then could be paid a second time.
    """
    cache = _load_payment_data(dialog_manager)
    cached = cache.get(cache_key)
    if cached is None:
        return None
    try:
        transaction = await billing.get_transaction(UUID(cached["payment_id"]))
    except Exception:
        logger.opt(exception=True).warning(
            f"Could not check cached payment '{cached['payment_id']}', reusing it"
        )
        return cached
    if (
        transaction is not None
        and transaction.Status == TransactionStatus.PENDING.value
        and not _crypto_page_closing(transaction)
    ):
        return cached
    logger.info(f"Cached payment '{cached['payment_id']}' can no longer be paid, making a new one")
    cache.pop(cache_key, None)
    return None


def _save_payment_data(dialog_manager: DialogManager, payment_data: CachedPaymentData) -> None:
    dialog_manager.dialog_data["payment_id"] = payment_data["payment_id"]
    dialog_manager.dialog_data["payment_url"] = payment_data["payment_url"]
    dialog_manager.dialog_data["final_pricing"] = payment_data["final_pricing"]
    pricing = PriceDetailsDto.model_validate_json(payment_data["final_pricing"])
    dialog_manager.dialog_data["is_free"] = pricing.is_free


async def _queue_payment_nudge(
    *,
    redis_client: Redis,
    payment_id: str,
    telegram_id: int,
    payment_url: Optional[str],
    plan_name: str,
    price_text: str,
    user: UserDto,
) -> None:
    try:
        await schedule_payment_nudge(
            redis_client,
            payment_id=payment_id,
            telegram_id=telegram_id,
            payment_url=payment_url or "",
            plan_name=plan_name,
            price_text=price_text,
        )
    except Exception:
        logger.opt(exception=True).warning(f"{log(user)} Could not queue the payment nudge")


async def _create_payment_and_get_data(
    dialog_manager: DialogManager,
    plan: PlanDto,
    duration_days: int,
    gateway_type: PaymentGatewayType,
    billing: BillingClient,
    notification_service: NotificationService,
    redis_client: Redis,
    experiment_service: ExperimentService | None,
    channel_incentive_service: ChannelIncentiveService | None = None,
    gateway_metadata: Optional[dict[str, str]] = None,
) -> Optional[CachedPaymentData]:
    user: UserDto = dialog_manager.middleware_data[USER_KEY]
    _drop_current_payment(dialog_manager)
    duration = plan.get_duration(duration_days)
    purchase_type: PurchaseType = dialog_manager.dialog_data["purchase_type"]

    if not duration:
        logger.error(f"{log(user)} Failed to find duration for payment creation")
        return None

    gt_str = gateway_value(gateway_type)
    if not is_bot_payment_gateway(gt_str):
        logger.error(
            f"{log(user)} Refused to create a '{gt_str}' payment: the bot sells for Stars only"
        )
        await notification_service.notify_user(
            user=user,
            payload=MessagePayload(i18n_key="ntf-subscription-payment-creation-failed"),
        )
        return None
    pt_str = purchase_type.value if hasattr(purchase_type, "value") else str(purchase_type)
    experiment_context = build_checkout_context(
        experiment_service,
        user,
        plan=plan,
        duration_days=duration.days,
        purchase_type=purchase_type,
    )
    channel_discount = (
        await channel_incentive_service.discount_context(user, use_cache=False)
        if channel_incentive_service
        else None
    )

    try:
        # Look up gateway currency from billing service
        billing_gateway = await billing.get_gateway_by_type(gt_str)
        currency = billing_gateway.Currency if billing_gateway else gt_str

        await track_checkout_event(
            dialog_manager=dialog_manager,
            experiment_service=experiment_service,
            user=user,
            event="checkout_started",
            context=experiment_context,
            plan=plan,
            plan_id=plan.id,
            duration_days=duration.days,
            gateway_type=gt_str,
            purchase_type=purchase_type,
        )

        # Use BillingClient to create payment via the Go billing service
        result = await billing.create_payment(
            telegram_id=user.telegram_id,
            plan_id=plan.id,
            duration_days=duration.days,
            currency=currency,
            gateway_type=gt_str,
            purchase_type=pt_str,
            is_test=user.is_dev,
            promocode_id=None,
            gateway_metadata=gateway_metadata,
            experiment=experiment_context.billing_experiment if experiment_context else None,
            channel_discount=channel_discount,
        )
        await track_checkout_event(
            dialog_manager=dialog_manager,
            experiment_service=experiment_service,
            user=user,
            event="payment_link_created",
            context=experiment_context,
            plan=plan,
            plan_id=plan.id,
            duration_days=duration.days,
            gateway_type=gt_str,
            purchase_type=purchase_type,
        )
        is_crypto = is_crypto_gateway(gt_str)
        if not is_crypto:
            await schedule_cancel_survey_check(
                redis_client=redis_client,
                payment_id=result.ID,
                telegram_id=user.telegram_id,
                gateway_type=gt_str,
            )
        pricing = await recorded_pricing(billing, result.ID)

        payment_url = result.URL
        if (
            gt_str == PaymentGatewayType.TELEGRAM_STARS.value
            and not payment_url
            and not pricing.is_free
        ):
            payment_url = await create_stars_invoice_link(
                dialog_manager.middleware_data["bot"],
                payment_id=result.ID,
                title=plan_title(plan.name),
                description=plan_for_period(plan.name, duration.days),
                amount=pricing.final_amount,
            )
            logger.info(f"{log(user)} Created Stars invoice link for payment '{result.ID}'")

        if is_crypto:
            # A transfer can be on its way while billing still waits for it, so nothing may ask
            # for the money again. Billing itself reports an unpaid or underpaid crypto payment.
            await remember_latest_payment(redis_client, user.telegram_id, result.ID)
        elif not pricing.is_free:
            await _queue_payment_nudge(
                redis_client=redis_client,
                payment_id=result.ID,
                telegram_id=user.telegram_id,
                payment_url=payment_url,
                plan_name=plan_label(plan.name),
                price_text=shown_price(pricing.final_amount, currency),
                user=user,
            )

        return CachedPaymentData(
            payment_id=result.ID,
            payment_url=payment_url,
            final_pricing=pricing.model_dump_json(),
        )

    except Exception as exception:
        logger.error(f"{log(user)} Failed to create payment: {exception}")
        traceback_str = traceback.format_exc()
        error_type_name = type(exception).__name__
        error_message = Text(str(exception)[:512])

        await notification_service.error_notify(
            error_id=user.telegram_id,
            traceback_str=traceback_str,
            payload=MessagePayload.not_deleted(
                i18n_key="ntf-event-error",
                i18n_kwargs={
                    "user": True,
                    "user_id": str(user.telegram_id),
                    "user_name": user.name,
                    "username": user.username or False,
                    "error": f"{error_type_name}: Failed to create payment "
                    + f"check due to error: {error_message.as_html()}",
                },
                reply_markup=get_user_keyboard(user.telegram_id),
            ),
        )

        await notification_service.notify_user(
            user=user,
            payload=MessagePayload(i18n_key="ntf-subscription-payment-creation-failed"),
        )
        return None


async def _bot_gateway_row(billing: BillingClient, gateway_type: str) -> Optional[Any]:
    """The active BOT/ALL billing row of this gateway type, or None.

    /gateways/by-type ignores the channel: in prod it returns the PLATEGA WEB row (same
    order_index as the BOT row), so fall back to this type's row in the active bot list.
    """
    row = await billing.get_gateway_by_type(gateway_type)
    if row and bot_gateways([row]):
        return row
    return next(
        (
            g
            for g in bot_gateways(await billing.list_active_gateways())
            if gateway_value(g.Type) == gateway_type
        ),
        None,
    )


@inject
async def on_buy_proxy(
    callback: CallbackQuery,
    widget: Button,
    dialog_manager: DialogManager,
    billing: FromDishka[BillingClient],
    notification_service: FromDishka[NotificationService],
) -> None:
    user: UserDto = dialog_manager.middleware_data[USER_KEY]

    try:
        view = await load_proxy_view(billing, user)
        # Rubles (Platega link from billing) when enabled, else a Telegram Stars invoice.
        gateway_type = (
            PaymentGatewayType.PLATEGA.value
            if view.rubles
            else PaymentGatewayType.TELEGRAM_STARS.value
        )
        if not view.personal_loaded or view.proxy_plan_id <= 0:
            raise ValueError("Proxy plan is not available")
        if view.entitled and not view.can_renew:
            logger.info(f"{log(user)} Already has personal proxy for free, skipping purchase")
            return
        if view.vpn_blocked or not view.has_price:
            raise ValueError("Proxy purchase is not available")
        billing_gateway = await _bot_gateway_row(billing, gateway_type)
        if not billing_gateway:
            raise ValueError(f"Gateway '{gateway_type}' is not available for the bot")
        purchase_type = PurchaseType.RENEW if view.can_renew else PurchaseType.NEW
        result = await billing.create_payment(
            telegram_id=user.telegram_id,
            plan_id=view.proxy_plan_id,
            duration_days=PROXY_DURATION_DAYS,
            currency=billing_gateway.Currency if view.rubles else BOT_CURRENCY,
            gateway_type=gateway_type,
            purchase_type=purchase_type.value,
            is_test=user.is_dev,
        )
        if view.rubles:
            if not result.URL:
                raise ValueError("Payment link is empty")
            transaction = await billing.get_transaction(UUID(str(result.ID)))
            rub_amount = (
                Decimal(transaction.Pricing.final_amount)
                if transaction and transaction.Pricing
                else Decimal(str(view.price_rub))
            )
            logger.info(f"{log(user)} Created proxy ruble payment '{result.ID}'")
            await dialog_manager.start(
                Subscription.PROXY_CONFIRM,
                data={"payment_url": result.URL, "price": format_rub(rub_amount), "rubles": 1},
            )
            return
        # Bill exactly what billing recorded for this payment (proxy prices skip user discounts).
        transaction = await billing.get_transaction(UUID(str(result.ID)))
        amount = (
            Decimal(transaction.Pricing.final_amount)
            if transaction and transaction.Pricing
            else view.price_stars
        )
        if amount is None:
            raise ValueError("Proxy price in stars is unknown")
        payment_url = result.URL or await create_stars_invoice_link(
            dialog_manager.middleware_data["bot"],
            payment_id=UUID(str(result.ID)),
            title=t("proxy-invoice"),
            description=f"{t('proxy-invoice')} · {t('count-days', n=PROXY_DURATION_DAYS)}",
            amount=amount,
        )
    except BillingClientError as exception:
        logger.warning(f"{log(user)} Billing rejected proxy payment: {exception}")
        key = (
            "ntf-proxy-already-included"
            if exception.status_code in (400, 422)
            else "ntf-subscription-payment-creation-failed"
        )
        await notification_service.notify_user(user=user, payload=MessagePayload(i18n_key=key))
        return
    except Exception as exception:
        logger.opt(exception=True).error(f"{log(user)} Failed to create proxy payment: {exception}")
        await notification_service.notify_user(
            user=user,
            payload=MessagePayload(i18n_key="ntf-subscription-payment-creation-failed"),
        )
        return

    logger.info(f"{log(user)} Created proxy Stars payment '{result.ID}'")
    await dialog_manager.start(
        Subscription.PROXY_CONFIRM,
        data={
            "payment_url": payment_url,
            "price": format_stars(amount),
            "rubles": 0,
        },
    )


async def _tell_if_nothing_to_sell(
    user: UserDto, billing: BillingClient, notification_service: NotificationService
) -> bool:
    if not await billing.get_available_plans(user.telegram_id):
        missing = "plans"
    elif not bot_gateways(await billing.list_active_gateways()):
        missing = "gateways"
    else:
        return False
    logger.warning(f"{log(user)} No subscription {missing} to offer")
    await notification_service.notify_user(
        user=user, payload=MessagePayload(i18n_key=f"ntf-subscription-{missing}-not-available")
    )
    return True


@inject
async def on_subscription_start(  # noqa: C901
    start_data: Optional[dict],
    dialog_manager: DialogManager,
    billing: FromDishka[BillingClient],
    experiment_service: FromDishka[ExperimentService],
    channel_incentive_service: FromDishka[ChannelIncentiveService],
    notification_service: FromDishka[NotificationService],
    redis_client: FromDishka[Redis],
) -> None:
    user: UserDto = dialog_manager.middleware_data[USER_KEY]
    subscription = user.current_subscription
    paid = bool(subscription and not subscription.is_trial)
    from_menu = bool((start_data or {}).get(FROM_MENU_KEY))
    month_offer = bool((start_data or {}).get(MONTH_OFFER_KEY))
    show_plans = bool((start_data or {}).get(SHOW_PLANS_KEY))

    if from_menu:
        dialog_manager.dialog_data[FROM_MENU_KEY] = True

    if month_offer or (show_plans and (subscription or from_menu)):
        if await _tell_if_nothing_to_sell(user, billing, notification_service):
            return

    if month_offer and not paid:
        plan = await first_monthly_plan(billing, user.telegram_id)
        dialog_manager.dialog_data["purchase_type"] = PurchaseType.NEW
        if plan is None:
            await dialog_manager.switch_to(state=Subscription.PLANS)
            return
        await track_checkout_event(
            dialog_manager=dialog_manager,
            experiment_service=experiment_service,
            user=user,
            event="plan_viewed",
            plan_id=plan.id,
        )
        DialogDataAdapter(dialog_manager).save(plan)
        await _select_duration(
            dialog_manager,
            MONTH_OFFER_DAYS,
            billing=billing,
            experiment_service=experiment_service,
            channel_incentive_service=channel_incentive_service,
            notification_service=notification_service,
            redis_client=redis_client,
        )
        return

    if month_offer or (show_plans and (subscription or from_menu)):
        logger.info(f"{log(user)} Opened subscription plans menu")
        first_purchase = from_menu and not paid
        dialog_manager.dialog_data["purchase_type"] = (
            PurchaseType.NEW if first_purchase else PurchaseType.CHANGE
        )
        await dialog_manager.switch_to(state=Subscription.PLANS)
        return

    choose_period = bool((start_data or {}).get(CHOOSE_PERIOD_KEY))
    one_tap = bool((start_data or {}).get(ONE_TAP_RENEW_KEY))
    if not (choose_period or one_tap) or not user.current_subscription:
        return

    billing_plans = await billing.get_available_plans(user.telegram_id)
    plans = [billing_plan_to_dto(bp) for bp in billing_plans]
    snapshot = user.current_subscription.plan
    plan = SubscriptionService.find_matching_plan(plan_snapshot=snapshot, plans=plans)

    if not plan:
        logger.warning(f"{log(user)} One-tap renew found no matching plan")
        await notification_service.notify_user(
            user=user,
            payload=MessagePayload(i18n_key="ntf-subscription-renew-plan-unavailable"),
        )
        return

    logger.info(
        f"{log(user)} One-tap renew of plan '{plan.id}' "
        f"for {'a period to choose' if choose_period else f'{snapshot.duration} days'}"
    )
    DialogDataAdapter(dialog_manager).save(plan)
    dialog_manager.dialog_data["purchase_type"] = PurchaseType.RENEW
    dialog_manager.dialog_data["only_single_plan"] = True

    if choose_period or not any(duration.days == snapshot.duration for duration in plan.durations):
        await dialog_manager.switch_to(state=Subscription.DURATION)
        return

    await _select_duration(
        dialog_manager,
        snapshot.duration,
        billing=billing,
        experiment_service=experiment_service,
        channel_incentive_service=channel_incentive_service,
        notification_service=notification_service,
        redis_client=redis_client,
    )


@inject
async def on_purchase_type_select(
    purchase_type: PurchaseType,
    dialog_manager: DialogManager,
    billing: FromDishka[BillingClient],
    experiment_service: FromDishka[ExperimentService],
    notification_service: FromDishka[NotificationService],
) -> None:
    user: UserDto = dialog_manager.middleware_data[USER_KEY]
    billing_plans = await billing.get_available_plans(user.telegram_id)
    plans = [billing_plan_to_dto(bp) for bp in billing_plans]
    billing_gateways = await billing.list_active_gateways()
    gateways = [billing_gateway_to_dto(g) for g in bot_gateways(billing_gateways)]
    dialog_manager.dialog_data["purchase_type"] = purchase_type
    dialog_manager.dialog_data.pop(CURRENT_DURATION_KEY, None)

    if not plans:
        logger.warning(f"{log(user)} No available subscription plans")
        await notification_service.notify_user(
            user=user,
            payload=MessagePayload(i18n_key="ntf-subscription-plans-not-available"),
        )
        return

    if not gateways:
        logger.warning(f"{log(user)} No active payment gateways")
        await notification_service.notify_user(
            user=user,
            payload=MessagePayload(i18n_key="ntf-subscription-gateways-not-available"),
        )
        return

    adapter = DialogDataAdapter(dialog_manager)

    if purchase_type == PurchaseType.RENEW:
        if user.current_subscription:
            matched_plan = SubscriptionService.find_matching_plan(
                plan_snapshot=user.current_subscription.plan,
                plans=plans,
            )
            logger.debug(f"Matched plan for renewal: '{matched_plan}'")

            if matched_plan:
                adapter.save(matched_plan)
                dialog_manager.dialog_data["only_single_plan"] = True
                await dialog_manager.switch_to(state=Subscription.DURATION)
                return
            else:
                logger.warning(f"{log(user)} Tried to renew, but no matching plan found")
                await notification_service.notify_user(
                    user=user,
                    payload=MessagePayload(i18n_key="ntf-subscription-renew-plan-unavailable"),
                )
                return

    if len(plans) == 1:
        logger.info(f"{log(user)} Auto-selected single plan '{plans[0].id}'")
        await track_checkout_event(
            dialog_manager=dialog_manager,
            experiment_service=experiment_service,
            user=user,
            event="plan_viewed",
            plan_id=plans[0].id,
        )
        adapter.save(plans[0])
        dialog_manager.dialog_data["only_single_plan"] = True
        await dialog_manager.switch_to(state=Subscription.DURATION)
        return

    dialog_manager.dialog_data["only_single_plan"] = False
    await dialog_manager.switch_to(state=Subscription.PLANS)


@inject
async def on_subscription_plans(  # noqa: C901
    callback: CallbackQuery,
    widget: Button,
    dialog_manager: DialogManager,
    billing: FromDishka[BillingClient],
    experiment_service: FromDishka[ExperimentService],
    channel_incentive_service: FromDishka[ChannelIncentiveService],
    notification_service: FromDishka[NotificationService],
    redis_client: FromDishka[Redis],
) -> None:
    user: UserDto = dialog_manager.middleware_data[USER_KEY]
    logger.info(f"{log(user)} Opened subscription plans menu")

    billing_plans = await billing.get_available_plans(user.telegram_id)
    plans = [billing_plan_to_dto(bp) for bp in billing_plans]
    billing_gateways = await billing.list_active_gateways()
    gateways = [billing_gateway_to_dto(g) for g in bot_gateways(billing_gateways)]

    if not callback.data:
        raise ValueError("Callback data is empty")

    purchase_type = PurchaseType(callback.data.removeprefix(PURCHASE_PREFIX))
    dialog_manager.dialog_data["purchase_type"] = purchase_type

    dialog_manager.dialog_data.pop(CURRENT_DURATION_KEY, None)

    if not plans:
        logger.warning(f"{log(user)} No available subscription plans")
        await notification_service.notify_user(
            user=user,
            payload=MessagePayload(i18n_key="ntf-subscription-plans-not-available"),
        )
        return

    if not gateways:
        logger.warning(f"{log(user)} No active payment gateways")
        await notification_service.notify_user(
            user=user,
            payload=MessagePayload(i18n_key="ntf-subscription-gateways-not-available"),
        )
        return

    adapter = DialogDataAdapter(dialog_manager)

    if purchase_type == PurchaseType.RENEW:
        if user.current_subscription:
            matched_plan = SubscriptionService.find_matching_plan(
                plan_snapshot=user.current_subscription.plan,
                plans=plans,
            )
            logger.debug(f"Matched plan for renewal: '{matched_plan}'")

            if matched_plan:
                adapter.save(matched_plan)
                dialog_manager.dialog_data["only_single_plan"] = True
                await dialog_manager.switch_to(state=Subscription.DURATION)
                return
            else:
                logger.warning(f"{log(user)} Tried to renew, but no matching plan found")
                await notification_service.notify_user(
                    user=user,
                    payload=MessagePayload(i18n_key="ntf-subscription-renew-plan-unavailable"),
                )
                return

    if len(plans) == 1:
        logger.info(f"{log(user)} Auto-selected single plan '{plans[0].id}'")
        await track_checkout_event(
            dialog_manager=dialog_manager,
            experiment_service=experiment_service,
            user=user,
            event="plan_viewed",
            plan_id=plans[0].id,
        )
        adapter.save(plans[0])
        dialog_manager.dialog_data["only_single_plan"] = True

        if len(plans[0].durations) == 1:
            logger.info(f"{log(user)} Auto-selected duration '{plans[0].durations[0].days}'")
            dialog_manager.dialog_data["selected_duration"] = plans[0].durations[0].days
            dialog_manager.dialog_data["only_single_duration"] = True

            if len(gateways) == 1 and not is_crypto_gateway(gateways[0].type):
                logger.info(f"{log(user)} Auto-selected payment method '{gateways[0].type}'")
                dialog_manager.dialog_data["selected_payment_method"] = gateways[0].type
                dialog_manager.dialog_data["only_single_payment_method"] = True

                payment_data = await _create_payment_and_get_data(
                    dialog_manager=dialog_manager,
                    plan=plans[0],
                    duration_days=plans[0].durations[0].days,
                    gateway_type=gateways[0].type,
                    billing=billing,
                    notification_service=notification_service,
                    redis_client=redis_client,
                    experiment_service=experiment_service,
                    channel_incentive_service=channel_incentive_service,
                )

                if payment_data:
                    _save_payment_data(dialog_manager, payment_data)
                    await dialog_manager.switch_to(state=Subscription.CONFIRM)
                    return

            await dialog_manager.switch_to(state=Subscription.PAYMENT_METHOD)
            return

        await dialog_manager.switch_to(state=Subscription.DURATION)
        return

    dialog_manager.dialog_data["only_single_plan"] = False
    dialog_manager.dialog_data["only_single_duration"] = False
    await dialog_manager.switch_to(state=Subscription.PLANS)


@inject
async def on_plan_select(
    callback: CallbackQuery,
    widget: Select,
    dialog_manager: DialogManager,
    selected_plan: int,
    billing: FromDishka[BillingClient],
    experiment_service: FromDishka[ExperimentService],
    channel_incentive_service: FromDishka[ChannelIncentiveService],
    notification_service: FromDishka[NotificationService],
    redis_client: FromDishka[Redis],
) -> None:
    user: UserDto = dialog_manager.middleware_data[USER_KEY]
    # Select passes whatever id the callback carries (an older message, a modified client). Sell
    # only a plan billing offers this user, the list the screen shows: never the trial, the proxy
    # or a hidden plan, which billing's payment creation would accept by id.
    billing_plan = await offered_plan(billing, user.telegram_id, selected_plan)

    if not billing_plan:
        logger.warning(f"{log(user)} Ignored plan '{selected_plan}': not offered to the user")
        return

    plan = billing_plan_to_dto(billing_plan)
    logger.info(f"{log(user)} Selected plan '{plan.id}'")
    await track_checkout_event(
        dialog_manager=dialog_manager,
        experiment_service=experiment_service,
        user=user,
        event="plan_viewed",
        plan_id=plan.id,
    )
    adapter = DialogDataAdapter(dialog_manager)
    adapter.save(plan)

    dialog_manager.dialog_data.pop(PAYMENT_CACHE_KEY, None)
    dialog_manager.dialog_data.pop(CURRENT_DURATION_KEY, None)
    dialog_manager.dialog_data.pop(CURRENT_METHOD_KEY, None)

    if len(plan.durations) == 1:
        logger.info(f"{log(user)} Auto-selected single duration '{plan.durations[0].days}'")
        dialog_manager.dialog_data["only_single_duration"] = True
        await _select_duration(
            dialog_manager,
            plan.durations[0].days,
            billing=billing,
            experiment_service=experiment_service,
            channel_incentive_service=channel_incentive_service,
            notification_service=notification_service,
            redis_client=redis_client,
        )
        return

    await dialog_manager.switch_to(state=Subscription.DURATION)


@inject
async def on_duration_select(
    callback: CallbackQuery,
    widget: Select,
    dialog_manager: DialogManager,
    selected_duration: int,
    billing: FromDishka[BillingClient],
    experiment_service: FromDishka[ExperimentService],
    channel_incentive_service: FromDishka[ChannelIncentiveService],
    notification_service: FromDishka[NotificationService],
    redis_client: FromDishka[Redis],
) -> None:
    await _select_duration(
        dialog_manager,
        selected_duration,
        billing=billing,
        experiment_service=experiment_service,
        channel_incentive_service=channel_incentive_service,
        notification_service=notification_service,
        redis_client=redis_client,
    )


async def _select_duration(
    dialog_manager: DialogManager,
    selected_duration: int,
    *,
    billing: BillingClient,
    experiment_service: ExperimentService,
    channel_incentive_service: ChannelIncentiveService,
    notification_service: NotificationService,
    redis_client: Redis,
) -> None:
    user: UserDto = dialog_manager.middleware_data[USER_KEY]
    logger.info(f"{log(user)} Selected subscription duration '{selected_duration}' days")
    dialog_manager.dialog_data[CURRENT_DURATION_KEY] = selected_duration

    adapter = DialogDataAdapter(dialog_manager)
    plan = adapter.load(PlanDto)

    if not plan:
        raise ValueError("PlanDto not found in dialog data")

    billing_gateways = await billing.list_active_gateways()
    gateways = [billing_gateway_to_dto(g) for g in bot_gateways(billing_gateways)]
    default_currency = await display_currency(billing)
    purchase_type: PurchaseType | None = dialog_manager.dialog_data.get("purchase_type")
    experiment_context = build_checkout_context(
        experiment_service,
        user,
        plan=plan,
        duration_days=selected_duration,
        purchase_type=purchase_type,
    )
    channel_discount = await channel_incentive_service.discount_context(user)
    await track_checkout_event(
        dialog_manager=dialog_manager,
        experiment_service=experiment_service,
        user=user,
        event="duration_selected",
        context=experiment_context,
        plan=plan,
        plan_id=plan.id,
        duration_days=selected_duration,
        purchase_type=purchase_type,
    )
    price_details = await billing.calculate_price(
        telegram_id=user.telegram_id,
        plan_id=plan.id,
        duration_days=selected_duration,
        currency=default_currency,
        experiment=experiment_context.billing_experiment if experiment_context else None,
        channel_discount=channel_discount,
    )
    pricing = billing_price_details_to_dto(price_details)
    dialog_manager.dialog_data["is_free"] = pricing.is_free

    if not gateways:
        logger.warning(f"{log(user)} No active payment gateways")
        await notification_service.notify_user(
            user=user,
            payload=MessagePayload(i18n_key="ntf-subscription-gateways-not-available"),
        )
        return

    only_gateway = len(gateways) == 1 and not is_crypto_gateway(gateways[0].type)
    if only_gateway or pricing.is_free:
        selected_payment_method = gateways[0].type
        dialog_manager.dialog_data[CURRENT_METHOD_KEY] = selected_payment_method

        cache = _load_payment_data(dialog_manager)
        cache_key = _get_cache_key(dialog_manager, selected_duration, selected_payment_method)
        cached = await _reusable_payment(dialog_manager, billing, cache_key)

        if cached:
            logger.info(f"{log(user)} Re-selected same duration and single gateway")
            _save_payment_data(dialog_manager, cached)
            await dialog_manager.switch_to(state=Subscription.CONFIRM)
            return

        logger.info(f"{log(user)} Auto-selected single gateway '{selected_payment_method}'")

        payment_data = await _create_payment_and_get_data(
            dialog_manager=dialog_manager,
            plan=plan,
            duration_days=selected_duration,
            gateway_type=selected_payment_method,
            billing=billing,
            notification_service=notification_service,
            redis_client=redis_client,
            experiment_service=experiment_service,
            channel_incentive_service=channel_incentive_service,
        )

        if payment_data:
            cache[cache_key] = payment_data
            _save_payment_data(dialog_manager, payment_data)
            await dialog_manager.switch_to(state=Subscription.CONFIRM)
            return

    dialog_manager.dialog_data.pop(CURRENT_METHOD_KEY, None)
    await dialog_manager.switch_to(state=Subscription.PAYMENT_METHOD)


@inject
async def on_payment_method_select(
    callback: CallbackQuery,
    widget: Select,
    dialog_manager: DialogManager,
    selected_payment_method: str,
    billing: FromDishka[BillingClient],
    experiment_service: FromDishka[ExperimentService],
    channel_incentive_service: FromDishka[ChannelIncentiveService],
    notification_service: FromDishka[NotificationService],
    redis_client: FromDishka[Redis],
) -> None:
    user: UserDto = dialog_manager.middleware_data[USER_KEY]
    logger.info(f"{log(user)} Selected payment method '{selected_payment_method}'")

    if not is_bot_payment_gateway(selected_payment_method):
        logger.warning(
            f"{log(user)} Ignored payment method '{selected_payment_method}': Stars only"
        )
        return

    if is_crypto_gateway(selected_payment_method):
        assets = offered_crypto_assets()
        if len(assets) > 1:
            await dialog_manager.switch_to(state=Subscription.CRYPTO_ASSET)
            return
        await _pay_with_crypto(
            dialog_manager,
            assets[0],
            billing=billing,
            experiment_service=experiment_service,
            channel_incentive_service=channel_incentive_service,
            notification_service=notification_service,
            redis_client=redis_client,
        )
        return

    selected_duration = dialog_manager.dialog_data[CURRENT_DURATION_KEY]
    dialog_manager.dialog_data[CURRENT_METHOD_KEY] = selected_payment_method

    cache = _load_payment_data(dialog_manager)
    cache_key = _get_cache_key(dialog_manager, selected_duration, selected_payment_method)
    cached = await _reusable_payment(dialog_manager, billing, cache_key)

    if cached:
        logger.info(f"{log(user)} Re-selected same method and duration")
        _save_payment_data(dialog_manager, cached)
        await dialog_manager.switch_to(state=Subscription.CONFIRM)
        return

    logger.info(f"{log(user)} New combination. Creating new payment")

    adapter = DialogDataAdapter(dialog_manager)
    plan = adapter.load(PlanDto)

    if not plan:
        raise ValueError("PlanDto not found in dialog data")

    payment_data = await _create_payment_and_get_data(
        dialog_manager=dialog_manager,
        plan=plan,
        duration_days=selected_duration,
        gateway_type=selected_payment_method,
        billing=billing,
        notification_service=notification_service,
        redis_client=redis_client,
        experiment_service=experiment_service,
        channel_incentive_service=channel_incentive_service,
    )

    if not payment_data:
        # The user was told it failed; the confirm screen has no payment to show.
        return
    cache[cache_key] = payment_data
    _save_payment_data(dialog_manager, payment_data)
    await dialog_manager.switch_to(state=Subscription.CONFIRM)


@inject
async def on_crypto_asset_select(
    callback: CallbackQuery,
    widget: Select,
    dialog_manager: DialogManager,
    selected_asset_id: str,
    billing: FromDishka[BillingClient],
    experiment_service: FromDishka[ExperimentService],
    channel_incentive_service: FromDishka[ChannelIncentiveService],
    notification_service: FromDishka[NotificationService],
    redis_client: FromDishka[Redis],
) -> None:
    user: UserDto = dialog_manager.middleware_data[USER_KEY]
    asset = next((a for a in offered_crypto_assets() if a.id == selected_asset_id), None)
    if asset is None:
        logger.warning(f"{log(user)} Ignored crypto asset '{selected_asset_id}': not offered")
        return
    await _pay_with_crypto(
        dialog_manager,
        asset,
        billing=billing,
        experiment_service=experiment_service,
        channel_incentive_service=channel_incentive_service,
        notification_service=notification_service,
        redis_client=redis_client,
    )


async def _pay_with_crypto(
    dialog_manager: DialogManager,
    asset: CryptoAsset,
    *,
    billing: BillingClient,
    experiment_service: ExperimentService,
    channel_incentive_service: ChannelIncentiveService,
    notification_service: NotificationService,
    redis_client: Redis,
) -> None:
    user: UserDto = dialog_manager.middleware_data[USER_KEY]
    logger.info(f"{log(user)} Selected crypto asset '{asset.id}' ({asset.chain}/{asset.token})")

    selected_duration = dialog_manager.dialog_data[CURRENT_DURATION_KEY]
    dialog_manager.dialog_data[CURRENT_METHOD_KEY] = PaymentGatewayType.PLAIDLY
    dialog_manager.dialog_data[CRYPTO_ASSET_KEY] = asset.id

    cache = _load_payment_data(dialog_manager)
    cache_key = (
        f"{_get_cache_key(dialog_manager, selected_duration, PaymentGatewayType.PLAIDLY)}"
        f":{asset.id}"
    )

    cached = await _reusable_payment(dialog_manager, billing, cache_key)
    if cached:
        logger.info(f"{log(user)} Re-selected same crypto asset and duration")
        _save_payment_data(dialog_manager, cached)
        await dialog_manager.switch_to(state=Subscription.CONFIRM)
        return

    logger.info(f"{log(user)} New crypto combination. Creating new payment")

    adapter = DialogDataAdapter(dialog_manager)
    plan = adapter.load(PlanDto)

    if not plan:
        raise ValueError("PlanDto not found in dialog data")

    payment_data = await _create_payment_and_get_data(
        dialog_manager=dialog_manager,
        plan=plan,
        duration_days=selected_duration,
        gateway_type=PaymentGatewayType.PLAIDLY,
        billing=billing,
        notification_service=notification_service,
        redis_client=redis_client,
        experiment_service=experiment_service,
        channel_incentive_service=channel_incentive_service,
        gateway_metadata={"chain": asset.chain, "token": asset.token},
    )

    if not payment_data:
        return
    cache[cache_key] = payment_data
    _save_payment_data(dialog_manager, payment_data)
    await dialog_manager.switch_to(state=Subscription.CONFIRM)


@inject
async def on_get_subscription(
    callback: CallbackQuery,
    widget: Button,
    dialog_manager: DialogManager,
    billing: FromDishka[BillingClient],
) -> None:
    user: UserDto = dialog_manager.middleware_data[USER_KEY]
    payment_id = dialog_manager.dialog_data.get("payment_id")
    if not payment_id:
        return
    # handle-free completes any PENDING payment whatever its amount, and aiogram-dialog runs this
    # handler even when `when` hides the button (an old message, a modified client). Only a
    # 0-star pending payment of this user may be completed here.
    transaction = await billing.get_transaction(UUID(payment_id))
    if (
        transaction is None
        or transaction.UserTelegramID != user.telegram_id
        or transaction.Status != TransactionStatus.PENDING.value
        or transaction.Pricing is None
        or Decimal(transaction.Pricing.final_amount or "0") != 0
    ):
        logger.warning(f"{log(user)} Refused free completion of payment '{payment_id}'")
        return
    logger.info(f"{log(user)} Getted free subscription '{payment_id}'")
    await billing.handle_free_payment(UUID(payment_id))


@inject
async def on_promocode_input(
    message: Message,
    widget: MessageInput,
    dialog_manager: DialogManager,
    billing: FromDishka[BillingClient],
    notification_service: FromDishka[NotificationService],
) -> None:
    dialog_manager.show_mode = ShowMode.EDIT
    user: UserDto = dialog_manager.middleware_data[USER_KEY]

    if not message.text:
        return

    code = message.text.strip()

    try:
        await billing.activate_promocode(code=code, telegram_id=user.telegram_id)
        # Activation succeeded
        billing_promocode = await billing.get_promocode_by_code(code.upper())
        if billing_promocode:
            promocode = billing_promocode_to_dto(billing_promocode)
            await notification_service.system_notify(
                payload=MessagePayload.not_deleted(
                    i18n_key="ntf-event-promocode-activated",
                    i18n_kwargs={
                        "user": True,
                        "user_id": str(user.telegram_id),
                        "user_name": user.name,
                        "username": user.username or False,
                        "code": promocode.code,
                        "reward_type": str(promocode.reward_type),
                        "reward": str(promocode.reward),
                    },
                    reply_markup=get_user_keyboard(user.telegram_id),
                ),
                ntf_type=SystemNotificationType.PROMOCODE_ACTIVATED,
            )
            reward_type = promocode.reward_type
        else:
            reward_type = None

        await notification_service.notify_user(
            user=user,
            payload=MessagePayload(
                i18n_key="ntf-promocode-activated", i18n_kwargs={"code": code.upper()}
            ),
        )

        dialog_manager.dialog_data["promocode_reward_type"] = (
            reward_type.value if reward_type else None
        )
        dialog_manager.dialog_data["promocode_code"] = code.upper()
        await dialog_manager.switch_to(state=Subscription.PROMOCODE_SUCCESS)

    except BillingClientError as e:
        logger.warning(f"{log(user)} Promocode activation failed: {e}")
        if e.status_code == 404:
            i18n_key = "ntf-promocode-not-found"
        elif e.status_code == 409:
            i18n_key = "ntf-promocode-already-activated"
        elif e.status_code == 403:
            i18n_key = "ntf-promocode-not-available"
        else:
            i18n_key = "ntf-promocode-activation-failed"
        await notification_service.notify_user(
            user=user,
            payload=MessagePayload(i18n_key=i18n_key),
        )
    except Exception as e:
        logger.warning(f"{log(user)} Promocode activation failed: {e}")
        await notification_service.notify_user(
            user=user,
            payload=MessagePayload(i18n_key="ntf-promocode-activation-failed"),
        )


@inject
async def on_trial_monthly_upgrade(
    callback: CallbackQuery,
    widget: Button,
    dialog_manager: DialogManager,
    billing: FromDishka[BillingClient],
    remnawave_service: FromDishka[RemnawaveService],
) -> None:
    """Revalidate eligibility; quotes and payment creation use the existing flow."""
    user: UserDto = dialog_manager.middleware_data[USER_KEY]
    plan = await get_monthly_trial_plan(user, remnawave_service, billing)
    if plan is None:
        await dialog_manager.switch_to(state=Subscription.MAIN)
        return
    if not bot_gateways(await billing.list_active_gateways()):
        await dialog_manager.switch_to(state=Subscription.MAIN)
        return
    dialog_manager.dialog_data.clear()
    DialogDataAdapter(dialog_manager).save(plan)
    dialog_manager.dialog_data.update(
        {
            "purchase_type": PurchaseType.NEW,
            CURRENT_DURATION_KEY: 30,
            "only_single_plan": False,
            "only_single_duration": False,
        }
    )
    await dialog_manager.switch_to(state=Subscription.PAYMENT_METHOD)


@inject
async def on_dedicated_ip(
    callback: CallbackQuery,
    widget: Button,
    dialog_manager: DialogManager,
    billing: FromDishka[BillingClient],
    notification_service: FromDishka[NotificationService],
) -> None:
    user: UserDto = dialog_manager.middleware_data[USER_KEY]
    dialog_manager.show_mode = ShowMode.NO_UPDATE
    try:
        chosen = await get_choice(billing, user.telegram_id)
        if chosen is not None:
            await notification_service.notify_user(
                user=user,
                payload=MessagePayload(
                    i18n_key="ntf-dedicated-ip-current",
                    i18n_kwargs={"country": chosen.value},
                    auto_delete_after=None,
                    add_close_button=True,
                ),
            )
            return
        await send_country_prompt(
            user=user,
            billing=billing,
            notification_service=notification_service,
            i18n_key="ntf-dedicated-ip-pick",
        )
    except Exception:
        logger.opt(exception=True).warning(f"{log(user)} Could not open the dedicated IP screen")
