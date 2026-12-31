from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.state import State
from aiogram_dialog import BgManagerFactory, ShowMode, StartMode
from dishka import AsyncContainer
from fluentogram.exceptions import FormatError
from loguru import logger
from redis.asyncio import Redis

from src.bot.keyboards import get_crypto_payment_keyboard, get_user_keyboard
from src.bot.states import Subscription
from src.core.config import AppConfig
from src.core.enums import PurchaseType, SystemNotificationType
from src.core.metrics import KAFKA_CONSUMER_DISCARDED_MESSAGES_TOTAL
from src.core.utils.formatters import (
    i18n_format_days,
    i18n_format_device_limit,
    i18n_format_traffic_limit,
)
from src.core.utils.message_payload import MessagePayload
from src.infrastructure.billing import BillingClient
from src.infrastructure.kafka.base_consumer import SupervisedKafkaConsumer
from src.services.dedicated_ip import offer_country_choice
from src.services.notification import NotificationService
from src.services.source_survey import offer_source_survey
from src.services.support_desk import deliver_reply, is_support_event, tell_owner
from src.services.user import UserService

SUPPORT_EVENTS = frozenset({"support_ticket", "support_reply"})
CRYPTO_OUTCOMES = frozenset({"underpaid", "expired", "expired_underpaid", "needs_review"})


def _format_plan_i18n_kwargs(i18n_kwargs: dict) -> None:
    """Convert both current and previous plan numbers into Fluent values."""
    formatters = {
        "plan_traffic_limit": i18n_format_traffic_limit,
        "plan_device_limit": i18n_format_device_limit,
        "plan_duration": i18n_format_days,
    }
    for prefix in ("", "previous_"):
        for field, formatter in formatters.items():
            key = f"{prefix}{field}"
            if key in i18n_kwargs and isinstance(i18n_kwargs[key], int):
                i18n_kwargs[key] = formatter(i18n_kwargs[key])


class UserNotificationConsumer(SupervisedKafkaConsumer):
    """Consumes generic user notification events from Kafka and delivers via Telegram.

    Any service can publish to {env}.compono.notify.user.v1 with:
    {
        "telegram_id": int,
        "type": "system",
        "ntf_type": "SUBSCRIPTION",
        "i18n_key": "ntf-event-subscription-new",
        "i18n_kwargs": { ... },
        "reply_markup_user_id": int | null
    }
    """

    consumer_name = "notification"

    def __init__(self, config: AppConfig, container: AsyncContainer) -> None:
        super().__init__(config, container)
        self._topic = config.kafka_notify_topic
        self._group_id = config.kafka_group_id

    @property
    def topic(self) -> str:
        return self._topic

    @property
    def group_id(self) -> str:
        return self._group_id

    async def _handle_message(self, payload: dict) -> None:
        telegram_id = payload.get("telegram_id")
        if not telegram_id:
            logger.warning("Notification event missing telegram_id, skipping")
            return

        msg_type = payload.get("type", "system")

        try:
            if msg_type == "system":
                await self._handle_system_notify(telegram_id, payload)
            elif msg_type == "redirect":
                await self._handle_redirect(telegram_id, payload)
            elif msg_type == "crypto_payment":
                await self._handle_crypto_payment(telegram_id, payload)
            elif msg_type in SUPPORT_EVENTS and not is_support_event(payload):
                KAFKA_CONSUMER_DISCARDED_MESSAGES_TOTAL.labels(
                    consumer=self.consumer_name, reason="malformed_support_event"
                ).inc()
                logger.error(f"Discarding a malformed '{msg_type}' event")
            elif msg_type == "support_ticket":
                await self._handle_support_ticket(payload)
            elif msg_type == "support_reply":
                await self._handle_support_reply(telegram_id, payload)
            else:
                logger.warning(f"Unknown notification type '{msg_type}', skipping")
        except FormatError as exc:
            # Retrying a malformed Fluent payload can never succeed. Let the
            # base consumer commit this one poison message so later customer
            # redirects are not held behind an exponential restart loop.
            KAFKA_CONSUMER_DISCARDED_MESSAGES_TOTAL.labels(
                consumer=self.consumer_name,
                reason="format_error",
            ).inc()
            logger.error(
                "Discarding malformed notification after translation failure: "
                f"i18n_key={payload.get('i18n_key', '')!r}, error={exc}"
            )

    async def _handle_system_notify(self, telegram_id: int, payload: dict) -> None:
        ntf_type_str = payload.get("ntf_type", "")
        i18n_key = payload.get("i18n_key", "")
        if not i18n_key:
            logger.warning("System notification missing i18n_key, skipping")
            return

        try:
            ntf_type = SystemNotificationType(ntf_type_str)
        except ValueError:
            logger.warning(f"Unknown ntf_type '{ntf_type_str}', skipping")
            return

        i18n_kwargs = payload.get("i18n_kwargs", {})

        _format_plan_i18n_kwargs(i18n_kwargs)

        reply_markup = None
        reply_markup_user_id = payload.get("reply_markup_user_id")
        if reply_markup_user_id:
            reply_markup = get_user_keyboard(int(reply_markup_user_id))

        async with self._container() as request_container:
            notification_service = await request_container.get(NotificationService)
            await notification_service.system_notify(
                ntf_type=ntf_type,
                payload=MessagePayload.not_deleted(
                    i18n_key=i18n_key,
                    i18n_kwargs=i18n_kwargs,
                    reply_markup=reply_markup,
                ),
            )

        logger.info(f"Delivered system notification '{i18n_key}' for user {telegram_id}")

    async def _handle_redirect(self, telegram_id: int, payload: dict) -> None:
        redirect_to = payload.get("redirect_to", "")
        if redirect_to == "proxy_success":
            await self._start_redirect(telegram_id, Subscription.PROXY_SUCCESS, {})
            logger.info(f"Redirected user {telegram_id} to proxy success")
            return
        if redirect_to != "subscription_success":
            logger.warning(f"Unknown redirect_to '{redirect_to}', skipping")
            return

        purchase_type_str = payload.get("purchase_type", "NEW")
        try:
            purchase_type = PurchaseType(purchase_type_str)
        except ValueError:
            purchase_type = PurchaseType.NEW

        await self._start_redirect(
            telegram_id, Subscription.SUCCESS, {"purchase_type": purchase_type}
        )

        logger.info(f"Redirected user {telegram_id} to subscription success")
        await self._offer_dedicated_ip(telegram_id)
        await self._offer_source_survey(telegram_id)

    async def _handle_crypto_payment(self, telegram_id: int, payload: dict) -> None:
        """Tells the payer about an unfinished Plaidly payment; amounts are decimal strings."""
        outcome = payload.get("outcome", "")
        payment_id = payload.get("payment_id", "")
        if outcome not in CRYPTO_OUTCOMES:
            logger.warning(f"Unknown crypto payment outcome '{outcome}', skipping")
            return

        i18n_kwargs = {
            key: str(payload.get(key) or "") for key in ("received", "expected", "missing", "token")
        }
        i18n_kwargs["network"] = str(payload.get("chain") or "").capitalize()

        async with self._container() as request_container:
            user_service = await request_container.get(UserService)
            user = await user_service.get(telegram_id)
            if not user:
                logger.warning(f"No user {telegram_id} for crypto payment '{payment_id}'")
                return
            notification_service = await request_container.get(NotificationService)
            message = MessagePayload(
                i18n_key=f"ntf-crypto-{outcome.replace('_', '-')}",
                i18n_kwargs=i18n_kwargs,
                reply_markup=get_crypto_payment_keyboard(
                    outcome,
                    str(payload.get("payment_url") or ""),
                    desk=(await request_container.get(AppConfig)).support_desk_enabled,
                ),
                auto_delete_after=None,
                add_close_button=False,
            )
            try:
                await notification_service.notify_user(user=user, payload=message)
            except TelegramBadRequest as exc:
                # Telegram refuses this message for good; retrying would hold up every later one.
                KAFKA_CONSUMER_DISCARDED_MESSAGES_TOTAL.labels(
                    consumer=self.consumer_name, reason="telegram_bad_request"
                ).inc()
                logger.error(
                    f"Could not tell {telegram_id} that crypto payment '{payment_id}' is "
                    f"'{outcome}': {exc}"
                )
                return
        logger.info(f"Told {telegram_id} that crypto payment '{payment_id}' is '{outcome}'")

    async def _handle_support_ticket(self, payload: dict) -> None:
        async with self._container() as request_container:
            await tell_owner(
                bot=await request_container.get(Bot),
                config=await request_container.get(AppConfig),
                payload=payload,
            )

    async def _handle_support_reply(self, telegram_id: int, payload: dict) -> None:
        async with self._container() as request_container:
            user_service = await request_container.get(UserService)
            await deliver_reply(
                bot=await request_container.get(Bot),
                redis_client=await request_container.get(Redis),
                billing=await request_container.get(BillingClient),
                user=await user_service.get(telegram_id),
                payload=payload,
            )

    async def _offer_dedicated_ip(self, telegram_id: int) -> None:
        try:
            async with self._container() as request_container:
                billing = await request_container.get(BillingClient)
                notification_service = await request_container.get(NotificationService)
                user_service = await request_container.get(UserService)
                user = await user_service.get(telegram_id)
                subscription = await billing.get_current_subscription(telegram_id)
                plan_tag = subscription.Plan.tag if subscription and subscription.Plan else None
                if user:
                    await offer_country_choice(
                        user=user,
                        plan_tag=plan_tag,
                        billing=billing,
                        notification_service=notification_service,
                        config=await request_container.get(AppConfig),
                        bot=await request_container.get(Bot),
                    )
        except Exception:
            logger.opt(exception=True).warning(
                f"Could not offer the dedicated IP country after payment to {telegram_id}"
            )

    async def _offer_source_survey(self, telegram_id: int) -> None:
        try:
            async with self._container() as request_container:
                user_service = await request_container.get(UserService)
                user = await user_service.get(telegram_id)
                if user:
                    await offer_source_survey(
                        user=user,
                        billing=await request_container.get(BillingClient),
                        notification_service=await request_container.get(NotificationService),
                    )
        except Exception:
            logger.opt(exception=True).warning(
                f"Could not offer the source survey after payment to {telegram_id}"
            )

    async def _start_redirect(self, telegram_id: int, state: State, data: dict) -> None:
        async with self._container() as request_container:
            bot = await request_container.get(Bot)
            bg_factory = await request_container.get(BgManagerFactory)
            bg_manager = bg_factory.bg(
                bot=bot,
                user_id=telegram_id,
                chat_id=telegram_id,
            )
            await bg_manager.start(
                state=state,
                data=data,
                mode=StartMode.RESET_STACK,
                show_mode=ShowMode.DELETE_AND_SEND,
            )
