import asyncio
import json
from html import escape
from typing import Any, Optional

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from loguru import logger
from redis.asyncio import Redis

from src.core.config import AppConfig
from src.core.constants import SUPPORT_REPLY, T_ME
from src.core.enums import SupportTopic
from src.core.i18n.texts import speaking, t
from src.core.metrics import SUPPORT_MESSAGES_TOTAL
from src.core.storage.keys import (
    CancelSurveyAwaitingTextKey,
    OldKeyboardRemovedKey,
    SupportChatKey,
    SupportReplyKey,
)
from src.core.utils.formatters import format_username_to_url
from src.infrastructure.billing import BillingClient
from src.infrastructure.billing.client import BillingClientError
from src.models.dto import UserDto
from src.services.help_checks import plan_state, plan_until
from src.services.ops_notify import post_ops_event

CHAT_TTL = 7 * 24 * 60 * 60
KEYBOARD_TTL = 180 * 24 * 60 * 60
START_PARAM = "support"
REPORT_PAUSES = (1, 2, 4)


def plan_note(user: UserDto) -> str:
    subscription = user.current_subscription
    if not subscription:
        return plan_state(subscription).value
    until = plan_until(subscription) or "no end date"
    return f"{plan_state(subscription).value}, {subscription.plan.name}, {until}"


async def _save_chat(redis_client: Redis, telegram_id: int, chat: str) -> None:
    await redis_client.set(SupportChatKey(telegram_id=telegram_id).pack(), chat, CHAT_TTL)
    await redis_client.delete(CancelSurveyAwaitingTextKey(telegram_id=telegram_id).pack())


async def open_chat(
    redis_client: Redis, user: UserDto, topic: SupportTopic, check: str = ""
) -> None:
    chat = {"topic": topic.value, "plan": plan_note(user), "check": check}
    await _save_chat(redis_client, user.telegram_id, json.dumps(chat))


async def keep_chat(redis_client: Redis, telegram_id: int) -> None:
    chat = await current_chat(redis_client, telegram_id)
    await _save_chat(redis_client, telegram_id, json.dumps(chat or {}))


async def continue_chat(redis_client: Redis, telegram_id: int) -> None:
    await _save_chat(redis_client, telegram_id, "{}")


async def claim_keyboard_removal(redis_client: Redis, telegram_id: int) -> bool:
    key = OldKeyboardRemovedKey(telegram_id=telegram_id).pack()
    return bool(await redis_client.set(key, "1", ex=KEYBOARD_TTL, nx=True))


async def release_keyboard_removal(redis_client: Redis, telegram_id: int) -> None:
    await redis_client.delete(OldKeyboardRemovedKey(telegram_id=telegram_id).pack())


async def current_chat(redis_client: Redis, telegram_id: int) -> Optional[dict[str, str]]:
    raw = await redis_client.get(SupportChatKey(telegram_id=telegram_id).pack())
    return json.loads(raw) if raw else None


def topic_from_start_param(param: Optional[str]) -> Optional[SupportTopic]:
    head, _, topic = (param or "").partition("-")
    if head != START_PARAM:
        return None
    try:
        return SupportTopic(topic) if topic else SupportTopic.GENERAL
    except ValueError:
        return SupportTopic.GENERAL


def link_note(param: Optional[str], topic: SupportTopic) -> str:
    name = (param or "").partition("-")[2]
    return f"link: {name}" if name and name != topic.value else ""


async def support_link(config: AppConfig, bot: Bot, topic: SupportTopic, text: str) -> str:
    if config.support_desk_enabled:
        return f"{T_ME}{(await bot.me()).username}?start={START_PARAM}-{topic}"
    return format_username_to_url(config.bot.support_username.get_secret_value(), text)


def is_support_event(payload: dict[str, Any]) -> bool:
    numbers = [payload.get("telegram_id"), payload.get("ticket_id")]
    if payload.get("type") == "support_reply":
        numbers.append(payload.get("message_id"))
        if not isinstance(payload.get("body"), str) or not payload["body"].strip():
            return False
    return all(type(number) is int and number > 0 for number in numbers)


async def tell_owner(bot: Bot, config: AppConfig, payload: dict[str, Any]) -> None:
    ticket_id = int(payload["ticket_id"])
    if not config.bot.admin_notifications:
        logger.info(f"Admin notifications are off, support ticket {ticket_id} is not announced")
        return
    try:
        topic = t(f"help-topic-{SupportTopic(payload.get('topic') or 'general')}")
    except ValueError:
        topic = ""
    url = f"{config.support_desk_url.rstrip('/')}/{ticket_id}/"
    text = t(
        "ntf-support-ticket",
        number=str(ticket_id),
        topic=topic,
        plan=escape(str(payload.get("plan") or "")),
        again=int(bool(payload.get("again"))),
    )
    button = InlineKeyboardButton(text=t("btn-support-open"), url=url)
    try:
        await bot.send_message(
            chat_id=config.bot.dev_id,
            text=text,
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[button]]),
        )
    except (TelegramForbiddenError, TelegramBadRequest) as exception:
        logger.error(f"Could not tell the owner about support ticket {ticket_id}: {exception}")
        await post_ops_event(
            config,
            title=f"Compono support ticket {ticket_id}",
            summary=url,
            details={"ticket": str(ticket_id)},
            key=f"compono-support:{ticket_id}",
        )


async def deliver_reply(
    bot: Bot,
    redis_client: Redis,
    billing: BillingClient,
    user: Optional[UserDto],
    payload: dict[str, Any],
) -> None:
    message_id = int(payload["message_id"])
    key = SupportReplyKey(message_id=message_id).pack()
    done = await redis_client.get(key)
    result = done.decode() if isinstance(done, bytes) else done
    if not result:
        result = await _send_reply(bot, user, payload)
        await redis_client.set(key, result, CHAT_TTL)
        SUPPORT_MESSAGES_TOTAL.labels(result=f"reply_{result}").inc()
    if user and result == "sent":
        await keep_chat(redis_client, user.telegram_id)
    logger.info(f"Support answer {message_id} of ticket {payload.get('ticket_id')}: {result}")
    await _report(billing, message_id, result)


async def _report(billing: BillingClient, message_id: int, result: str) -> None:
    for pause in (*REPORT_PAUSES, None):
        try:
            await billing.report_support_delivery(message_id, result)
            return
        except BillingClientError as exception:
            status = exception.status_code
            if pause is None or 400 <= status < 500:
                logger.error(f"Billing did not take the delivery of answer {message_id}: {status}")
                return
        await asyncio.sleep(pause)


async def _send_reply(bot: Bot, user: Optional[UserDto], payload: dict[str, Any]) -> str:
    if not user:
        return "failed"
    with speaking(user.language):
        text = f"<b>{t('help-support-reply')}</b>\n\n{escape(str(payload['body']))}"
        button = InlineKeyboardButton(text=t("btn-help-reply"), callback_data=SUPPORT_REPLY)
    try:
        await bot.send_message(
            chat_id=user.telegram_id,
            text=text,
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[button]]),
            disable_web_page_preview=True,
        )
    except TelegramForbiddenError:
        return "blocked"
    except TelegramBadRequest as exception:
        logger.error(f"Telegram refused support answer {payload['message_id']}: {exception}")
        return "failed"
    return "sent"
