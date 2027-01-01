import base64
from io import BytesIO
from typing import Any, Optional, Union

import aiohttp
from aiogram import Bot, F, Router
from aiogram.enums import ContentType
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import BaseFilter, CommandObject, CommandStart
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    ReactionTypeEmoji,
)
from aiogram_dialog import DialogManager, ShowMode, StartMode
from aiogram_dialog.api.internal import CONTEXT_KEY
from dishka import FromDishka
from dishka.integrations.aiogram_dialog import inject
from loguru import logger
from redis.asyncio import Redis

from src.bot.states import DashboardUser, DashboardUsers, Help, MainMenu, Subscription
from src.core.config import AppConfig
from src.core.constants import (
    CONTAINER_KEY,
    SUPPORT_CHAT_KEY,
    SUPPORT_PREFIX,
    SUPPORT_REPLY,
    USER_KEY,
)
from src.core.enums import SupportTopic
from src.core.i18n.texts import t
from src.core.metrics import SUPPORT_MESSAGES_TOTAL
from src.core.utils.formatters import format_user_log as log
from src.infrastructure.billing import BillingClient
from src.infrastructure.billing.client import BillingClientError
from src.models.dto import UserDto
from src.services.config_request import asks_for_config
from src.services.support_desk import (
    continue_chat,
    current_chat,
    keep_chat,
    link_note,
    open_chat,
    plan_note,
    support_link,
    topic_from_start_param,
)

router = Router(name=__name__)

MAX_FILE_BYTES = 5 * 1024 * 1024
ACCEPTED_DOCUMENTS = ("image/jpeg", "image/png", "image/webp", "application/pdf")
TEXT_INPUT_GROUPS = (DashboardUser, DashboardUsers)
FIRST_MESSAGE_TYPES = (
    ContentType.TEXT,
    ContentType.PHOTO,
    ContentType.DOCUMENT,
    ContentType.VOICE,
    ContentType.VIDEO,
    ContentType.VIDEO_NOTE,
)


def expects_text(data: dict[str, Any]) -> bool:
    context = data.get(CONTEXT_KEY)
    state = context.state if context else None
    if state == MainMenu.MAIN:
        return bool(data[USER_KEY].is_privileged)
    return state == Subscription.PROMOCODE or any(state in group for group in TEXT_INPUT_GROUPS)


def wants_connection(message: Message, data: dict[str, Any]) -> bool:
    subscription = data[USER_KEY].current_subscription
    return bool(
        subscription
        and subscription.is_active
        and subscription.url
        and asks_for_config(message.text or "")
    )


class ConfigRequest(BaseFilter):
    async def __call__(self, message: Message, **data: Any) -> bool:
        return not expects_text(data) and wants_connection(message, data)


class SupportChat(BaseFilter):
    async def __call__(self, message: Message, **data: Any) -> Union[bool, dict[str, Any]]:
        if not message.from_user or message.successful_payment:
            return False
        if (message.text or "").lstrip().startswith("/") or expects_text(data):
            return False
        container = data[CONTAINER_KEY]
        config = await container.get(AppConfig)
        if not config.support_desk_enabled:
            return False
        chat = await current_chat(await container.get(Redis), message.from_user.id)
        if chat is None and (
            message.content_type not in FIRST_MESSAGE_TYPES or wants_connection(message, data)
        ):
            return False
        return {SUPPORT_CHAT_KEY: chat or {}}


async def show_support(dialog_manager: DialogManager) -> None:
    await dialog_manager.start(
        state=Help.PERSON,
        mode=StartMode.RESET_STACK,
        show_mode=ShowMode.DELETE_AND_SEND,
    )


async def _desk_is_on(message: Message, config: AppConfig) -> bool:
    return config.support_desk_enabled


def _is_support_start(message: Message, command: CommandObject) -> bool:
    return topic_from_start_param(command.args) is not None


@inject
@router.message(CommandStart(deep_link=True, ignore_case=True), _is_support_start, _desk_is_on)
async def on_support_start(
    message: Message,
    command: CommandObject,
    user: UserDto,
    dialog_manager: DialogManager,
    redis_client: FromDishka[Redis],
) -> None:
    topic = topic_from_start_param(command.args) or SupportTopic.GENERAL
    logger.info(f"{log(user)} Opened support by link, topic '{topic}'")
    await open_chat(redis_client, user, topic, link_note(command.args, topic))
    await show_support(dialog_manager)


@inject
@router.callback_query(F.data.startswith(SUPPORT_PREFIX))
async def on_support_button(
    callback: CallbackQuery,
    bot: Bot,
    user: UserDto,
    dialog_manager: DialogManager,
    redis_client: FromDishka[Redis],
    config: FromDishka[AppConfig],
) -> None:
    is_reply = callback.data == SUPPORT_REPLY
    topic = SupportTopic.GENERAL
    if not is_reply:
        topic = SupportTopic((callback.data or "").removeprefix(SUPPORT_PREFIX))
    if not config.support_desk_enabled:
        text = t("btn-help-person")
        url = await support_link(config, bot, topic, t("help-person-general"))
        button = InlineKeyboardButton(text=text, url=url)
        await bot.send_message(
            chat_id=user.telegram_id,
            text=text,
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[button]]),
        )
        await callback.answer()
        return
    logger.info(f"{log(user)} Opened support by button '{callback.data}'")
    if is_reply:
        await keep_chat(redis_client, user.telegram_id)
    else:
        await open_chat(redis_client, user, topic)
    await show_support(dialog_manager)
    await callback.answer()


def _attachment(message: Message) -> Optional[tuple[str, str]]:
    if message.photo:
        sizes = [size for size in message.photo if (size.file_size or 0) <= MAX_FILE_BYTES]
        return (sizes[-1].file_id, "photo.jpg") if sizes else None
    document = message.document
    if (
        document
        and document.mime_type in ACCEPTED_DOCUMENTS
        and (document.file_size or 0) <= MAX_FILE_BYTES
    ):
        return document.file_id, document.file_name or "file"
    return None


async def _download(bot: Bot, attachment: tuple[str, str]) -> dict[str, str]:
    file_id, name = attachment
    buffer = BytesIO()
    await bot.download(file_id, destination=buffer)
    return {"name": name, "content": base64.b64encode(buffer.getvalue()).decode()}


async def _send(billing: BillingClient, request: dict[str, Any]) -> bool:
    try:
        return await billing.send_support_message(**request)
    except BillingClientError as exception:
        if exception.status_code:
            raise
    return await billing.send_support_message(**request)


@inject
@router.message(SupportChat())
async def on_support_message(
    message: Message,
    bot: Bot,
    user: UserDto,
    support_chat: dict[str, str],
    redis_client: FromDishka[Redis],
    billing: FromDishka[BillingClient],
) -> None:
    body = message.text or message.caption or ""
    attachment = _attachment(message)
    if not message.text and not attachment:
        SUPPORT_MESSAGES_TOTAL.labels(result="unsupported").inc()
        await message.answer(t("help-support-unsupported"))
        return

    try:
        request = {
            "telegram_id": user.telegram_id,
            "name": user.name,
            "username": user.username or "",
            "language": str(user.language),
            "topic": support_chat.get("topic", ""),
            "plan": support_chat.get("plan") or plan_note(user),
            "check": support_chat.get("check", ""),
            "body": body,
            "dedup_key": str(message.message_id),
            "file": await _download(bot, attachment) if attachment else None,
        }
        waiting = await _send(billing, request)
    except (
        BillingClientError,
        TelegramAPIError,
        aiohttp.ClientError,
        OSError,
        TimeoutError,
    ) as exception:
        status = getattr(exception, "status_code", None)
        result = {429: "too-many", 400: "unsupported"}.get(status or 0, "failed")
        SUPPORT_MESSAGES_TOTAL.labels(result=result.replace("-", "_")).inc()
        logger.error(f"{log(user)} Support message was not taken: {type(exception).__name__}")
        await message.answer(t(f"help-support-{result}"))
        return

    SUPPORT_MESSAGES_TOTAL.labels(result="received").inc()
    logger.info(f"{log(user)} Wrote to support")
    await continue_chat(redis_client, user.telegram_id)
    if not waiting:
        await message.answer(t("help-support-received"))
        return
    try:
        await message.react([ReactionTypeEmoji(emoji="👌")])
    except TelegramAPIError as exception:
        logger.debug(f"{log(user)} Could not react to a support message: {exception}")


@router.message(ConfigRequest())
async def on_config_request(message: Message, user: UserDto, dialog_manager: DialogManager) -> None:
    logger.info(f"{log(user)} Asked for the config, opening the connection screen")
    await dialog_manager.start(
        state=MainMenu.CONNECT,
        mode=StartMode.RESET_STACK,
        show_mode=ShowMode.DELETE_AND_SEND,
    )
