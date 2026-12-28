import asyncio
import uuid
from typing import Any, Optional, Union, cast

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError
from aiogram.types import (
    BufferedInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    ReplyKeyboardMarkup,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder
from fluentogram import TranslatorHub
from loguru import logger
from redis.asyncio import Redis

from src.__version__ import __version__
from src.bot.keyboards import get_remnashop_keyboard
from src.bot.states import Notification
from src.core.config import AppConfig
from src.core.constants import REPOSITORY, TIME_24H
from src.core.enums import (
    Locale,
    MediaType,
    MessageEffect,
    SystemNotificationType,
    UserNotificationType,
    UserRole,
)
from src.core.i18n.translator import get_translated_kwargs
from src.core.storage.keys import NotificationDedupKey
from src.core.utils.formatters import i18n_postprocess_text
from src.core.utils.message_payload import MessagePayload
from src.core.utils.types import AnyKeyboard
from src.infrastructure.redis.repository import RedisRepository
from src.models.dto import UserDto
from src.models.dto.user import BaseUserDto
from src.services.settings import SettingsService

from .base import BaseService
from .user import UserService


class NotificationService(BaseService):
    user_service: UserService
    settings_service: SettingsService

    def __init__(
        self,
        config: AppConfig,
        bot: Bot,
        redis_client: Redis,
        redis_repository: RedisRepository,
        translator_hub: TranslatorHub,
        #
        user_service: UserService,
        settings_service: SettingsService,
    ) -> None:
        super().__init__(config, bot, redis_client, redis_repository, translator_hub)
        self.user_service = user_service
        self.settings_service = settings_service

    async def notify_user(
        self,
        user: Optional[BaseUserDto],
        payload: MessagePayload,
        ntf_type: Optional[UserNotificationType] = None,
    ) -> Optional[Message]:
        if not user:
            logger.warning("Skipping user notification: user object is empty")
            return None

        if ntf_type and not await self.settings_service.is_notification_enabled(ntf_type):
            logger.debug(
                f"Skipping user notification for '{user.telegram_id}': "
                f"notification type is disabled in settings"
            )
            return None

        if ntf_type and await self._is_duplicate(user.telegram_id, ntf_type):
            logger.debug(
                f"Skipping duplicate notification '{ntf_type.value}' for '{user.telegram_id}'"
            )
            return None

        logger.debug(
            f"Attempting to send user notification '{payload.i18n_key}' to '{user.telegram_id}'"
        )

        result = await self._send_message(user, payload)

        if result and ntf_type:
            await self._mark_sent(user.telegram_id, ntf_type)

        return result

    async def system_notify(
        self,
        payload: MessagePayload,
        ntf_type: SystemNotificationType,
    ) -> list[bool]:
        if not self.config.bot.admin_notifications:
            logger.info(f"Admin notifications are off, skipping '{payload.i18n_key}'")
            return []

        devs = await self.user_service.get_by_role(role=UserRole.DEV)

        if not devs:
            devs = [self._get_temp_dev()]

        if not await self.settings_service.is_notification_enabled(ntf_type):
            logger.debug("Skipping system notification: notification type is disabled in settings")
            return []

        logger.debug(
            f"Attempting to send system notification '{payload.i18n_key}' to '{len(devs)}' devs"
        )

        async def send_to_dev(dev: UserDto) -> bool:
            return bool(await self._send_message(user=dev, payload=payload))

        tasks = [send_to_dev(dev) for dev in devs]
        results = await asyncio.gather(*tasks)

        return cast(list[bool], results)

    async def notify_super_dev(self, payload: MessagePayload) -> bool:
        if not self.config.bot.admin_notifications:
            logger.info(f"Admin notifications are off, skipping '{payload.i18n_key}'")
            return False

        dev = await self.user_service.get(telegram_id=self.config.bot.dev_id)

        if not dev:
            dev = self._get_temp_dev()

        logger.debug(
            f"Attempting to send super dev notification '{payload.i18n_key}' to '{dev.telegram_id}'"
        )

        return bool(await self._send_message(user=dev, payload=payload))

    async def remnashop_notify(self) -> bool:
        if not self.config.bot.admin_notifications:
            logger.info("Admin notifications are off, skipping 'ntf-remnashop-info'")
            return False

        dev = await self.user_service.get(self.config.bot.dev_id) or self._get_temp_dev()
        payload = MessagePayload(
            i18n_key="ntf-remnashop-info",
            i18n_kwargs={"version": __version__, "repository": REPOSITORY},
            reply_markup=get_remnashop_keyboard(),
            auto_delete_after=None,
            add_close_button=True,
            message_effect=MessageEffect.LOVE,
        )
        return bool(await self._send_message(user=dev, payload=payload))

    async def error_notify(
        self,
        traceback_str: str,
        payload: MessagePayload,
        error_id: Optional[Union[str, int]] = str(uuid.uuid4()),
    ) -> None:
        if not self.config.bot.admin_notifications:
            logger.error(f"Admin notifications are off, error '{error_id}': {traceback_str}")
            return

        file_data = BufferedInputFile(
            file=traceback_str.encode(),
            filename=f"error_{error_id}.txt",
        )
        payload.media = file_data
        payload.media_type = MediaType.DOCUMENT
        payload.i18n_kwargs.update(self.config.build.data)
        await self.notify_super_dev(payload=payload)

    async def _is_duplicate(self, telegram_id: int, ntf_type: UserNotificationType) -> bool:
        key = NotificationDedupKey(telegram_id=telegram_id, ntf_type=ntf_type.value)
        return await self.redis_repository.exists(key)

    async def _mark_sent(self, telegram_id: int, ntf_type: UserNotificationType) -> None:
        key = NotificationDedupKey(telegram_id=telegram_id, ntf_type=ntf_type.value)
        await self.redis_repository.set(key, value=None, ex=TIME_24H)

    #

    async def _send_message(self, user: BaseUserDto, payload: MessagePayload) -> Optional[Message]:
        reply_markup = self._prepare_reply_markup(
            payload.reply_markup,
            payload.add_close_button,
            payload.auto_delete_after,
            user.language,
            user.telegram_id,
        )
        try:
            if (payload.media or payload.media_id) and payload.media_type:
                sent_message = await self._send_media_message(user, payload, reply_markup)
            else:
                if (payload.media or payload.media_id) and not payload.media_type:
                    logger.warning(
                        f"Validation warning: Media provided without media_type "
                        f"for chat '{user.telegram_id}'. Sending as text message"
                    )
                sent_message = await self._send_text_message(user, payload, reply_markup)

            if payload.auto_delete_after is not None and sent_message:
                asyncio.create_task(
                    self._schedule_message_deletion(
                        chat_id=user.telegram_id,
                        message_id=sent_message.message_id,
                        delay=payload.auto_delete_after,
                    )
                )

            return sent_message

        except TelegramForbiddenError as exception:
            if "bot was blocked by the user" in exception.message.lower():
                logger.info(f"Notification '{payload.i18n_key}' skipped: recipient blocked the bot")
                return None
            logger.exception(
                f"Failed to send notification '{payload.i18n_key}' "
                f"to '{user.telegram_id}': {exception}"
            )
            return None

    async def _send_media_message(
        self,
        user: BaseUserDto,
        payload: MessagePayload,
        reply_markup: Optional[AnyKeyboard],
    ) -> Message:
        message_text = self._get_translated_text(
            locale=user.language,
            i18n_key=payload.i18n_key,
            i18n_kwargs=payload.i18n_kwargs,
        )

        assert payload.media_type
        send_func = payload.media_type.get_function(self.bot)
        media_arg_name = payload.media_type.lower()

        media_input = payload.media or payload.media_id
        if media_input is None:
            raise ValueError(f"Missing media content for {payload.media_type}")

        tg_payload = {
            "chat_id": user.telegram_id,
            "caption": message_text,
            "reply_markup": reply_markup,
            "message_effect_id": payload.message_effect,
            media_arg_name: media_input,
        }
        return cast(Message, await send_func(**tg_payload))

    async def _send_text_message(
        self,
        user: BaseUserDto,
        payload: MessagePayload,
        reply_markup: Optional[AnyKeyboard],
    ) -> Message:
        message_text = self._get_translated_text(
            locale=user.language,
            i18n_key=payload.i18n_key,
            i18n_kwargs=payload.i18n_kwargs,
        )

        return await self.bot.send_message(
            chat_id=user.telegram_id,
            text=message_text,
            message_effect_id=payload.message_effect,
            reply_markup=reply_markup,
            disable_web_page_preview=True,
        )

    def _prepare_reply_markup(
        self,
        reply_markup: Optional[AnyKeyboard],
        add_close_button: bool,
        auto_delete_after: Optional[int],
        locale: Locale,
        chat_id: int,
    ) -> Optional[AnyKeyboard]:
        if reply_markup is None:
            if add_close_button and auto_delete_after is None:
                close_button = self._get_close_notification_button(locale=locale)
                return self._get_close_notification_keyboard(close_button)
            return None

        if not add_close_button or auto_delete_after is not None:
            return self._translate_keyboard_texts(reply_markup, locale)

        close_button = self._get_close_notification_button(locale=locale)

        if isinstance(reply_markup, InlineKeyboardMarkup):
            translated_markup = self._translate_keyboard_texts(reply_markup, locale)
            translated_markup = cast(InlineKeyboardMarkup, translated_markup)
            builder = InlineKeyboardBuilder.from_markup(translated_markup)
            builder.row(close_button)
            return builder.as_markup()

        if isinstance(reply_markup, ReplyKeyboardMarkup):
            return self._translate_keyboard_texts(reply_markup, locale)

        logger.warning(
            f"Unsupported reply_markup type '{type(reply_markup).__name__}' "
            f"for chat '{chat_id}'. Close button will not be added"
        )
        return reply_markup

    def _get_close_notification_button(self, locale: Locale) -> InlineKeyboardButton:
        i18n = self.translator_hub.get_translator_by_locale(locale=locale)
        button_text = i18n.get("btn-notification-close")
        return InlineKeyboardButton(text=button_text, callback_data=Notification.CLOSE.state)

    def _get_close_notification_keyboard(
        self,
        button: InlineKeyboardButton,
    ) -> InlineKeyboardMarkup:
        builder = InlineKeyboardBuilder()
        builder.row(button)
        return builder.as_markup()

    async def _schedule_message_deletion(self, chat_id: int, message_id: int, delay: int) -> None:
        logger.debug(
            f"Scheduling message '{message_id}' for auto-deletion in '{delay}' (chat '{chat_id}')"
        )
        try:
            await asyncio.sleep(delay)
            await self.bot.delete_message(chat_id=chat_id, message_id=message_id)
            logger.debug(
                f"Message '{message_id}' in chat '{chat_id}' deleted after '{delay}' seconds"
            )
        except Exception as exception:
            logger.error(
                f"Failed to delete message '{message_id}' in chat '{chat_id}': {exception}"
            )

    def _get_translated_text(
        self,
        locale: Locale,
        i18n_key: str,
        i18n_kwargs: dict[str, Any] = {},
    ) -> str:
        if not i18n_key:
            return i18n_key

        i18n = self.translator_hub.get_translator_by_locale(locale=locale)
        kwargs = get_translated_kwargs(i18n, i18n_kwargs)
        return i18n_postprocess_text(i18n.get(i18n_key, **kwargs))

    def _translate_keyboard_texts(self, keyboard: AnyKeyboard, locale: Locale) -> AnyKeyboard:  # noqa: C901
        if isinstance(keyboard, InlineKeyboardMarkup):
            new_inline_keyboard = []

            for row_inline in keyboard.inline_keyboard:
                new_row_inline = []
                for button_inline in row_inline:
                    if button_inline.text:
                        try:
                            button_inline.text = self._get_translated_text(
                                locale, button_inline.text
                            )
                        except Exception:
                            button_inline.text = button_inline.text
                    new_row_inline.append(button_inline)
                new_inline_keyboard.append(new_row_inline)

            return InlineKeyboardMarkup(inline_keyboard=new_inline_keyboard)

        elif isinstance(keyboard, ReplyKeyboardMarkup):
            new_keyboard = []

            for row in keyboard.keyboard:
                new_row = []
                for button in row:
                    if button.text:
                        try:
                            button.text = self._get_translated_text(locale, button.text)
                        except Exception:
                            button.text = button.text
                    new_row.append(button)
                new_keyboard.append(new_row)

            return ReplyKeyboardMarkup(
                keyboard=new_keyboard, **keyboard.model_dump(exclude={"keyboard"})
            )

        return keyboard

    def _get_temp_dev(self) -> UserDto:
        temp_dev = UserDto(
            telegram_id=self.config.bot.dev_id,
            name="TempDev",
            role=UserRole.DEV,
        )

        logger.warning("Fallback to temporary dev user from environment for notifications")
        return temp_dev
