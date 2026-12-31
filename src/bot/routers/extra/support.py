import base64
from io import BytesIO
from typing import Any, Optional, Union

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import BaseFilter, CommandObject, CommandStart
from aiogram.types import CallbackQuery, Message, ReactionTypeEmoji
from aiogram_dialog import DialogManager, ShowMode, StartMode
from aiogram_dialog.api.internal import CONTEXT_KEY
from dishka import FromDishka
from dishka.integrations.aiogram_dialog import inject
from loguru import logger
from redis.asyncio import Redis

from src.bot.states import DashboardUser, DashboardUsers, Help, Subscription
from src.core.config import AppConfig
from src.core.constants import CONTAINER_KEY, SUPPORT_CHAT_KEY, SUPPORT_PREFIX, SUPPORT_REPLY
from src.core.enums import SupportTopic
from src.core.i18n.texts import t
from src.core.metrics import SUPPORT_MESSAGES_TOTAL
from src.core.utils.formatters import format_user_log as log
from src.infrastructure.billing import BillingClient
from src.infrastructure.billing.client import BillingClientError
from src.models.dto import UserDto
from src.services.support_desk import current_chat, keep_chat, open_chat, topic_from_start_param

router = Router(name=__name__)

MAX_FILE_BYTES = 5 * 1024 * 1024
ACCEPTED_DOCUMENTS = ("image/jpeg", "image/png", "image/webp", "application/pdf")
TEXT_INPUT_GROUPS = (DashboardUser, DashboardUsers)


def expects_text(data: dict[str, Any]) -> bool:
    context = data.get(CONTEXT_KEY)
    state = context.state if context else None
    return state == Subscription.PROMOCODE or any(state in group for group in TEXT_INPUT_GROUPS)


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
        return False if chat is None else {SUPPORT_CHAT_KEY: chat}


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
    await open_chat(redis_client, user, topic)
    await show_support(dialog_manager)


@inject
@router.callback_query(F.data.startswith(SUPPORT_PREFIX))
async def on_support_button(
    callback: CallbackQuery,
    user: UserDto,
    dialog_manager: DialogManager,
    redis_client: FromDishka[Redis],
) -> None:
    if callback.data == SUPPORT_REPLY:
        await keep_chat(redis_client, user.telegram_id)
        if isinstance(callback.message, Message):
            await callback.message.answer(t("help-support-write"))
        await callback.answer()
        return
    topic = SupportTopic((callback.data or "").removeprefix(SUPPORT_PREFIX))
    logger.info(f"{log(user)} Opened support by button, topic '{topic}'")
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
        waiting = await billing.send_support_message(
            telegram_id=user.telegram_id,
            name=user.name,
            username=user.username or "",
            language=str(user.language),
            topic=support_chat.get("topic", ""),
            plan=support_chat.get("plan", ""),
            check=support_chat.get("check", ""),
            body=body,
            dedup_key=str(message.message_id),
            file=await _download(bot, attachment) if attachment else None,
        )
    except (BillingClientError, TelegramAPIError, OSError, TimeoutError) as exception:
        status = getattr(exception, "status_code", None)
        result = {429: "too-many", 400: "unsupported"}.get(status or 0, "failed")
        SUPPORT_MESSAGES_TOTAL.labels(result=result.replace("-", "_")).inc()
        logger.error(f"{log(user)} Support message was not taken: {type(exception).__name__}")
        await message.answer(t(f"help-support-{result}"))
        return

    SUPPORT_MESSAGES_TOTAL.labels(result="received").inc()
    logger.info(f"{log(user)} Wrote to support")
    await keep_chat(redis_client, user.telegram_id)
    if not waiting:
        await message.answer(t("help-support-received"))
        return
    try:
        await message.react([ReactionTypeEmoji(emoji="👌")])
    except TelegramAPIError as exception:
        logger.debug(f"{log(user)} Could not react to a support message: {exception}")
