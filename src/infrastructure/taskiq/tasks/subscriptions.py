import traceback
from datetime import datetime, timedelta
from typing import Optional, cast
from uuid import UUID

from aiogram.utils.formatting import Text
from dishka.integrations.taskiq import FromDishka, inject
from loguru import logger
from redis.asyncio import Redis

from src.bot.keyboards import get_connect_keyboard, get_user_keyboard
from src.core.config import AppConfig
from src.core.enums import (
    PurchaseType,
    SubscriptionStatus,
    SystemNotificationType,
    TransactionStatus,
)
from src.core.storage.keys import PurchaseIdempotencyKey, TrialIdempotencyKey
from src.core.utils.formatters import (
    i18n_format_days,
    i18n_format_device_limit,
    i18n_format_traffic_limit,
)
from src.core.utils.message_payload import MessagePayload
from src.core.utils.time import datetime_now
from src.core.utils.types import RemnaUserDto
from src.infrastructure.api import ApiClient
from src.infrastructure.taskiq.broker import broker
from src.infrastructure.taskiq.idempotency import already_applied, mark_applied
from src.models.dto import (
    PlanSnapshotDto,
    SubscriptionDto,
    TransactionDto,
    UserDto,
)
from src.services.dedicated_ip import is_ultra_tag
from src.services.notification import NotificationService
from src.services.plan import PlanService
from src.services.referral import ReferralService
from src.services.remnawave import RemnawaveService
from src.services.subscription import SubscriptionService
from src.services.transaction import TransactionService
from src.services.user import UserService

from .notifications import schedule_not_connected_reminder
from .redirects import (
    redirect_to_failed_subscription_task,
    redirect_to_successed_payment_task,
    redirect_to_successed_trial_task,
)


@broker.task(retry_on_error=True)
@inject
async def auto_assign_trial_task(
    user: UserDto,
    plan_service: FromDishka[PlanService],
) -> None:
    trial_plan = await plan_service.get_trial_plan()

    if not trial_plan or not trial_plan.durations:
        logger.info(f"No active trial plan, skipping auto-trial for user '{user.telegram_id}'")
        return

    plan = PlanSnapshotDto.from_plan(trial_plan, trial_plan.durations[0].days)
    await trial_subscription_task.kiq(user, plan, True)
    logger.info(f"Auto-assigned trial for new user '{user.telegram_id}'")


@broker.task(retry_on_error=True)
@inject
async def trial_subscription_task(
    user: UserDto,
    plan: PlanSnapshotDto,
    skip_redirect: bool,
    config: FromDishka[AppConfig],
    api_client: FromDishka[ApiClient],
    subscription_service: FromDishka[SubscriptionService],
    notification_service: FromDishka[NotificationService],
    redis_client: FromDishka[Redis],
) -> None:
    logger.info(f"Started trial for user '{user.telegram_id}'")

    idempotency_key = TrialIdempotencyKey(telegram_id=user.telegram_id)
    if await already_applied(redis_client, idempotency_key):
        logger.info(
            f"Trial already provisioned for user '{user.telegram_id}', skipping duplicate task run"
        )
        return

    try:
        # Single API call — API owns identity + Remnawave provisioning + linkage
        result = await api_client.provision_user(
            telegram_id=user.telegram_id,
            plan=plan,
            name=user.name,
            username=user.username,
            language=user.language.value if user.language else None,
        )
        await mark_applied(redis_client, idempotency_key)

        trial_subscription = SubscriptionDto(
            user_remna_id=UUID(result.remnawave_user_id),
            status=SubscriptionStatus(result.status),
            is_trial=True,
            traffic_limit=plan.traffic_limit,
            device_limit=plan.device_limit,
            traffic_limit_strategy=plan.traffic_limit_strategy,
            tag=plan.tag,
            internal_squads=plan.internal_squads,
            external_squad=plan.external_squad,
            expire_at=datetime.fromisoformat(result.expire_at),
            url=result.subscription_url,
            plan=plan,
        )
        await subscription_service.create(user, trial_subscription)
        logger.debug(f"Created new trial subscription for user '{user.telegram_id}'")

        await notification_service.system_notify(
            ntf_type=SystemNotificationType.TRIAL_GETTED,
            payload=MessagePayload.not_deleted(
                i18n_key="ntf-event-subscription-trial",
                i18n_kwargs={
                    "user_id": str(user.telegram_id),
                    "user_name": user.name,
                    "username": user.username or False,
                    "plan_name": plan.name,
                    "plan_type": plan.type,
                    "plan_traffic_limit": i18n_format_traffic_limit(plan.traffic_limit),
                    "plan_device_limit": i18n_format_device_limit(plan.device_limit),
                    "plan_duration": i18n_format_days(plan.duration),
                },
                reply_markup=get_user_keyboard(user.telegram_id),
            ),
        )
        connect_url = SubscriptionService.build_connect_url(
            result.subscription_url, config.website_url
        )
        await schedule_not_connected_reminder(redis_client, user.telegram_id, connect_url)

        if skip_redirect:
            await notification_service.notify_user(
                user=user,
                payload=MessagePayload.not_deleted(
                    i18n_key="ntf-trial-auto-assigned",
                    reply_markup=get_connect_keyboard(connect_url),
                ),
            )
        else:
            await redirect_to_successed_trial_task.kiq(user)

        logger.info(f"Trial subscription task completed successfully for user '{user.telegram_id}'")

    except Exception as exception:
        logger.exception(
            f"Failed to give trial for user '{user.telegram_id}' exception: {exception}"
        )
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
                    "error": f"{error_type_name}: {error_message.as_html()}",
                },
                reply_markup=get_user_keyboard(user.telegram_id),
            ),
        )

        if not skip_redirect:
            await redirect_to_failed_subscription_task.kiq(user)


async def _handle_new_purchase(
    user: UserDto,
    plan: PlanSnapshotDto,
    api_client: ApiClient,
    subscription_service: SubscriptionService,
    redis_client: Redis,
    payment_id: UUID,
) -> None:
    """Handle a NEW purchase type (no existing trial)."""
    idempotency_key = PurchaseIdempotencyKey(payment_id=payment_id)
    if await already_applied(redis_client, idempotency_key):
        logger.info(
            f"Purchase '{payment_id}' already provisioned for user "
            f"'{user.telegram_id}', skipping duplicate task run"
        )
        return

    # Single API call — API owns identity + Remnawave provisioning + linkage
    result = await api_client.provision_user(
        telegram_id=user.telegram_id,
        plan=plan,
        name=user.name,
        username=user.username,
        language=user.language.value if user.language else None,
    )
    await mark_applied(redis_client, idempotency_key)

    new_subscription = SubscriptionDto(
        user_remna_id=UUID(result.remnawave_user_id),
        status=SubscriptionStatus(result.status),
        traffic_limit=plan.traffic_limit,
        device_limit=plan.device_limit,
        traffic_limit_strategy=plan.traffic_limit_strategy,
        tag=plan.tag,
        internal_squads=plan.internal_squads,
        external_squad=plan.external_squad,
        expire_at=datetime.fromisoformat(result.expire_at),
        url=result.subscription_url,
        plan=plan,
    )
    await subscription_service.create(user, new_subscription)
    logger.debug(f"Created new subscription for user '{user.telegram_id}'")


async def _handle_renew_purchase(
    user: UserDto,
    plan: PlanSnapshotDto,
    subscription: SubscriptionDto,
    transaction: TransactionDto,
    remnawave_service: RemnawaveService,
    subscription_service: SubscriptionService,
    redis_client: Redis,
) -> None:
    """Handle a RENEW purchase type."""
    idempotency_key = PurchaseIdempotencyKey(payment_id=transaction.payment_id)
    if await already_applied(redis_client, idempotency_key):
        logger.info(
            f"Renewal '{transaction.payment_id}' already applied for user "
            f"'{user.telegram_id}', skipping duplicate task run"
        )
        return

    base_date = max(subscription.expire_at, datetime_now())
    new_expire = base_date + timedelta(days=transaction.plan.duration)
    subscription.expire_at = new_expire

    updated_user = await remnawave_service.updated_user(
        user=user,
        uuid=subscription.user_remna_id,
        subscription=subscription,
        keep_squads=True,
    )
    await mark_applied(redis_client, idempotency_key)

    subscription.expire_at = updated_user.expire_at
    subscription.plan = plan
    await subscription_service.update(subscription)
    logger.debug(f"Renewed subscription for user '{user.telegram_id}'")


async def _handle_change_purchase(
    user: UserDto,
    plan: PlanSnapshotDto,
    subscription: SubscriptionDto,
    remnawave_service: RemnawaveService,
    subscription_service: SubscriptionService,
    redis_client: Redis,
    payment_id: UUID,
) -> None:
    """Handle a CHANGE purchase type (or upgrade from trial)."""
    idempotency_key = PurchaseIdempotencyKey(payment_id=payment_id)
    if await already_applied(redis_client, idempotency_key):
        logger.info(
            f"Change '{payment_id}' already applied for user "
            f"'{user.telegram_id}', skipping duplicate task run"
        )
        return

    subscription.status = SubscriptionStatus.DISABLED
    await subscription_service.update(subscription)

    remaining = subscription.expire_at - datetime_now()
    remaining_days = max(remaining.total_seconds() / 86400, 0)
    total_days = plan.duration + remaining_days
    new_expire = datetime_now() + timedelta(days=total_days)

    internal_squads = await remnawave_service.preserve_beta_tester_squad(
        current_squads=subscription.internal_squads,
        target_squads=plan.internal_squads,
    )

    temp_subscription = SubscriptionDto(
        user_remna_id=subscription.user_remna_id,
        status=SubscriptionStatus.ACTIVE,
        traffic_limit=plan.traffic_limit,
        device_limit=plan.device_limit,
        traffic_limit_strategy=plan.traffic_limit_strategy,
        tag=plan.tag,
        internal_squads=internal_squads,
        external_squad=plan.external_squad,
        expire_at=new_expire,
        url=subscription.url,
        plan=plan,
    )

    updated_user = await remnawave_service.updated_user(
        user=user,
        uuid=subscription.user_remna_id,
        subscription=temp_subscription,
        reset_traffic=True,
    )
    await mark_applied(redis_client, idempotency_key)

    new_subscription = SubscriptionDto(
        user_remna_id=updated_user.uuid,
        status=updated_user.status,
        traffic_limit=plan.traffic_limit,
        device_limit=plan.device_limit,
        traffic_limit_strategy=plan.traffic_limit_strategy,
        tag=plan.tag,
        internal_squads=internal_squads,
        external_squad=plan.external_squad,
        expire_at=updated_user.expire_at,
        url=updated_user.subscription_url,
        plan=plan,
    )
    await subscription_service.create(user, new_subscription)
    logger.debug(f"Changed subscription for user '{user.telegram_id}'")


async def _flush_pending_referral_rewards(
    referral_service: ReferralService,
    user_telegram_id: int,
) -> None:
    try:
        await referral_service.flush_pending_rewards(user_telegram_id)
    except Exception:
        logger.opt(exception=True).error(
            f"Failed to flush pending referral rewards for user '{user_telegram_id}'"
        )


@broker.task(retry_on_error=True)
@inject
async def purchase_subscription_task(
    transaction: TransactionDto,
    subscription: Optional[SubscriptionDto],
    config: FromDishka[AppConfig],
    api_client: FromDishka[ApiClient],
    remnawave_service: FromDishka[RemnawaveService],
    subscription_service: FromDishka[SubscriptionService],
    transaction_service: FromDishka[TransactionService],
    notification_service: FromDishka[NotificationService],
    referral_service: FromDishka[ReferralService],
    redis_client: FromDishka[Redis],
) -> None:
    purchase_type = transaction.purchase_type
    user = cast(UserDto, transaction.user)
    plan = transaction.plan

    if not user:
        logger.error(f"User not found for transaction '{transaction.id}'")
        return

    logger.info(f"Purchase subscription started: '{purchase_type}' for user '{user.telegram_id}'")
    has_trial = subscription and subscription.is_trial

    try:
        if purchase_type == PurchaseType.NEW and not has_trial:
            await _handle_new_purchase(
                user,
                plan,
                api_client,
                subscription_service,
                redis_client,
                transaction.payment_id,
            )
        elif purchase_type == PurchaseType.RENEW and not has_trial:
            if not subscription:
                raise ValueError(f"No subscription found for renewal for user '{user.telegram_id}'")
            await _handle_renew_purchase(
                user,
                plan,
                subscription,
                transaction,
                remnawave_service,
                subscription_service,
                redis_client,
            )
        elif purchase_type == PurchaseType.CHANGE or has_trial:
            if not subscription:
                raise ValueError(f"No subscription found for change for user '{user.telegram_id}'")
            await _handle_change_purchase(
                user,
                plan,
                subscription,
                remnawave_service,
                subscription_service,
                redis_client,
                transaction.payment_id,
            )
        else:
            raise Exception(
                f"Unknown purchase type '{purchase_type}' for user '{user.telegram_id}'"
            )

        if purchase_type == PurchaseType.NEW and not has_trial:
            sub = await subscription_service.get_current(user.telegram_id)
            if sub:
                connect_url = SubscriptionService.build_connect_url(sub.url, config.website_url)
                await schedule_not_connected_reminder(redis_client, user.telegram_id, connect_url)

        await _flush_pending_referral_rewards(referral_service, user.telegram_id)

        redirect_extra = {"plan_tag": plan.tag} if is_ultra_tag(plan.tag) else {}
        await redirect_to_successed_payment_task.kiq(user, purchase_type, **redirect_extra)
        logger.info(f"Purchase subscription task completed for user '{user.telegram_id}'")

    except Exception as exception:
        logger.exception(
            f"Failed to process purchase type '{purchase_type}' for user "
            f"'{user.telegram_id}' exception: {exception}"
        )
        traceback_str = traceback.format_exc()
        error_type_name = type(exception).__name__
        error_message = Text(str(exception)[:512])

        transaction.status = TransactionStatus.FAILED
        await transaction_service.update(transaction)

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
                    "error": f"{error_type_name}: {error_message.as_html()}",
                },
                reply_markup=get_user_keyboard(user.telegram_id),
            ),
        )

        await redirect_to_failed_subscription_task.kiq(user)


@broker.task
@inject
async def delete_current_subscription_task(
    remna_user: RemnaUserDto,
    user_service: FromDishka[UserService],
    subscription_service: FromDishka[SubscriptionService],
) -> None:
    logger.info(f"Delete current subscription started for user '{remna_user.telegram_id}'")

    if not remna_user.telegram_id:
        logger.debug(f"Skipping RemnaUser '{remna_user.username}': telegram_id is empty")
        return

    user = await user_service.get(remna_user.telegram_id)

    if not user:
        logger.debug(f"User '{remna_user.telegram_id}' not found, skipping deletion")
        return

    subscription = await subscription_service.get_current(user.telegram_id)

    if not subscription:
        logger.debug(f"No current subscription for user '{user.telegram_id}', skipping deletion")
        return

    if subscription.user_remna_id != remna_user.uuid:
        logger.debug(f"Subscription user UUID differs for '{user.telegram_id}', skipping deletion")
        return

    subscription.status = SubscriptionStatus.DELETED
    await subscription_service.update(subscription)
    await user_service.delete_current_subscription(user.telegram_id)


@broker.task
@inject
async def update_status_current_subscription_task(
    user_telegram_id: int,
    status: SubscriptionStatus,
    user_service: FromDishka[UserService],
    subscription_service: FromDishka[SubscriptionService],
) -> None:
    logger.info(f"Update status current subscription started for user '{user_telegram_id}'")

    user = await user_service.get(user_telegram_id)

    if not user:
        logger.debug(f"User '{user_telegram_id}' not found, skipping status update")
        return

    subscription = await subscription_service.get_current(user.telegram_id)

    if not subscription:
        logger.debug(
            f"No current subscription for user '{user.telegram_id}', skipping status update"
        )
        return

    subscription.status = status
    await subscription_service.update(subscription)
