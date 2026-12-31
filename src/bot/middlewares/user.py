import asyncio
from typing import Any, Awaitable, Callable, Optional, cast

from aiogram.types import Message, SuccessfulPayment, TelegramObject
from aiogram.types import User as AiogramUser
from aiogram_dialog.api.internal import FakeUser
from dishka import AsyncContainer
from loguru import logger

from src.bot.keyboards import get_user_keyboard
from src.core.config import AppConfig
from src.core.constants import (
    CONTAINER_KEY,
    IS_SUPER_DEV_KEY,
    USER_KEY,
)
from src.core.enums import MiddlewareEventType, SystemNotificationType
from src.core.i18n.texts import use_language
from src.core.metrics import NEW_USERS_BY_CHANNEL_TOTAL, NEW_USERS_TOTAL
from src.core.utils.attribution import (
    DecodedStart,
    attribution_from_touch,
    decode_start_param,
    source_line_for_start,
    source_tag,
    touch_from_decoded,
)
from src.core.utils.message_payload import MessagePayload
from src.infrastructure.billing import BillingClient
from src.infrastructure.billing.converters import billing_subscription_to_dto
from src.models.dto import UserDto
from src.services.languages import count_language
from src.services.notification import NotificationService
from src.services.referral import ReferralService
from src.services.user import UserService

from .base import EventTypedMiddleware, is_payment_message

# Waits between user loads for a successful_payment while billing does not answer (3 in all).
PAYMENT_USER_RETRY_DELAYS = (1, 3)


class UserMiddleware(EventTypedMiddleware):
    __event_types__ = [
        MiddlewareEventType.MESSAGE,
        MiddlewareEventType.CALLBACK_QUERY,
        MiddlewareEventType.ERROR,
        MiddlewareEventType.AIOGD_UPDATE,
        MiddlewareEventType.MY_CHAT_MEMBER,
        MiddlewareEventType.PRE_CHECKOUT_QUERY,
    ]

    async def middleware_logic(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        aiogram_user: Optional[AiogramUser] = self._get_aiogram_user(event)

        if aiogram_user is None or aiogram_user.is_bot:
            logger.warning("Terminating middleware: event from bot or missing user")
            return

        container: AsyncContainer = data[CONTAINER_KEY]
        config: AppConfig = await container.get(AppConfig)
        if is_payment_message(event):
            user = await self._load_user_for_payment(cast(Message, event), aiogram_user, container)
        else:
            user = await self._load_user(event, aiogram_user, container)

        data[USER_KEY] = user
        use_language(user.language)
        await count_language(container, user, aiogram_user.language_code)
        data[IS_SUPER_DEV_KEY] = user.telegram_id == config.bot.dev_id

        return await handler(event, data)

    async def _load_user_for_payment(
        self, message: Message, aiogram_user: AiogramUser, container: AsyncContainer
    ) -> UserDto:
        """Load the user of a successful_payment, riding out a short billing outage.

        Telegram has already taken the stars and will not send this update again, so the payment
        handler must run. If billing stays down, the alert names what a person needs.
        """
        for attempt, delay in enumerate((*PAYMENT_USER_RETRY_DELAYS, None), start=1):
            try:
                return await self._load_user(message, aiogram_user, container)
            except Exception as exception:
                if delay is None:
                    payment = cast(SuccessfulPayment, message.successful_payment)
                    # Ids first: the #EventError text is cut at 512 characters.
                    raise RuntimeError(
                        f"Stars payment '{payment.invoice_payload}' (charge "
                        f"'{payment.telegram_payment_charge_id}') of user '{aiogram_user.id}': "
                        f"could not load the user; stars kept, complete it with handle-free or "
                        f"refund the charge. Error: {exception}"
                    ) from exception
                logger.opt(exception=True).warning(
                    f"Could not load user '{aiogram_user.id}' for a Stars payment "
                    f"(attempt {attempt}), retrying in {delay}s"
                )
                await asyncio.sleep(delay)
        raise AssertionError("unreachable")

    async def _load_user(
        self, event: TelegramObject, aiogram_user: AiogramUser, container: AsyncContainer
    ) -> UserDto:
        notification_service: NotificationService = await container.get(NotificationService)
        user_service: UserService = await container.get(UserService)
        referral_service: ReferralService = await container.get(ReferralService)
        user: Optional[UserDto] = await user_service.get(telegram_id=aiogram_user.id)

        billing: BillingClient = await container.get(BillingClient)

        if user is None:
            NEW_USERS_TOTAL.inc()
            start_param = self._start_param(event)
            decoded = decode_start_param(start_param)
            source = source_tag(decoded)
            attribution = attribution_from_touch(touch_from_decoded(decoded)) if decoded else None
            NEW_USERS_BY_CHANNEL_TOTAL.labels(
                channel=decoded.channel if decoded and decoded.version == 1 else "legacy_or_direct"
            ).inc()
            user = await user_service.create(aiogram_user, source=source, attribution=attribution)

            # Sync user to billing so pricing/promocodes work
            try:
                await billing.create_user(
                    {
                        "telegram_id": user.telegram_id,
                        "username": user.username,
                        "name": user.name,
                        "source": source,
                        "attribution": attribution,
                    }
                )
            except Exception:
                logger.opt(exception=True).warning("Failed to sync new user to billing")
            referrer = await referral_service.get_referrer_by_event(event, user.telegram_id)

            base_i18n_kwargs = {
                "user_id": str(user.telegram_id),
                "user_name": user.name,
                "username": user.username or False,
                "source": source_line_for_start(start_param),
            }

            if referrer:
                referrer_i18n_kwargs = {
                    "has_referrer": True,
                    "referrer_user_id": str(referrer.telegram_id),
                    "referrer_user_name": referrer.name,
                    "referrer_username": referrer.username or False,
                }
            else:
                referrer_i18n_kwargs = {"has_referrer": False}

            await notification_service.system_notify(
                payload=MessagePayload.not_deleted(
                    i18n_key="ntf-event-new-user",
                    i18n_kwargs={**base_i18n_kwargs, **referrer_i18n_kwargs},
                    reply_markup=get_user_keyboard(user.telegram_id),
                ),
                ntf_type=SystemNotificationType.USER_REGISTERED,
            )

            if await referral_service.is_referral_event(event, user.telegram_id):
                referral_code = await referral_service.get_ref_code_by_event(event)
                logger.info(f"Registered with referral code: '{referral_code}'")
                await referral_service.handle_referral(user, referral_code)

        elif not isinstance(aiogram_user, FakeUser):
            await user_service.compare_and_update(user, aiogram_user)
            await self._record_returning_touch(billing, user.telegram_id, event)

        await user_service.update_recent_activity(telegram_id=user.telegram_id)

        # Replace ORM-loaded subscription with billing API version (has derived expiry)
        try:
            billing_sub = await billing.get_current_subscription(user.telegram_id)
            if billing_sub:
                user.current_subscription = billing_subscription_to_dto(billing_sub)
            else:
                user.current_subscription = None
        except Exception:
            logger.opt(exception=True).warning(
                "Failed to fetch subscription from billing API, using ORM value"
            )

        return user

    @staticmethod
    def _start_param(event: TelegramObject) -> Optional[str]:
        if not hasattr(event, "text") or not event.text:
            return None
        parts = event.text.split()
        if len(parts) <= 1:
            return None
        return parts[1]

    @classmethod
    def _parse_start(cls, event: TelegramObject) -> Optional[DecodedStart]:
        return decode_start_param(cls._start_param(event))

    @classmethod
    def _parse_source(cls, event: TelegramObject) -> Optional[str]:
        return source_tag(cls._parse_start(event))

    @classmethod
    async def _record_returning_touch(
        cls, billing: BillingClient, telegram_id: int, event: TelegramObject
    ) -> None:
        text = getattr(event, "text", None)
        if not text or not text.startswith("/start"):
            return
        decoded = cls._parse_start(event)
        if decoded is None:
            return
        try:
            await billing.update_user(
                telegram_id, {"attribution_touch": touch_from_decoded(decoded)}
            )
        except Exception:
            logger.opt(exception=True).warning("Failed to record returning-user touch")
