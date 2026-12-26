from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, Message
from dishka import FromDishka
from dishka.integrations.aiogram_dialog import inject
from fluentogram import TranslatorRunner
from loguru import logger

from src.bot.routers.extra.tv_pair import _answer, _edit
from src.core.constants import WEB_LINK_CANCEL, WEB_LINK_CONFIRM_PREFIX
from src.core.enums import WebLinkClaim
from src.core.metrics import WEB_LINK_TOTAL
from src.core.utils.formatters import format_user_log as log
from src.infrastructure.billing import BillingClient
from src.models.dto import UserDto
from src.services.web_link import confirm_keyboard, token_from_callback, token_from_start_text

router = Router(name=__name__)

_RESULT_MESSAGES = {
    WebLinkClaim.LINKED: "msg-web-link-done",
    WebLinkClaim.NOT_FOUND: "msg-web-link-not-found",
    WebLinkClaim.ALREADY_CLAIMED: "msg-web-link-used",
    WebLinkClaim.ACTIVE_SUBSCRIPTION: "msg-web-link-active-subscription",
    WebLinkClaim.EMAIL_UNCONFIRMED: "msg-web-link-email-unconfirmed",
}


def _is_web_link_start(message: Message) -> bool:
    return token_from_start_text(message.text) is not None


@inject
@router.message(CommandStart(ignore_case=True), _is_web_link_start)
async def on_web_link_start(
    message: Message,
    user: UserDto,
    i18n: FromDishka[TranslatorRunner],
) -> None:
    token = token_from_start_text(message.text)
    if token is None:
        return
    WEB_LINK_TOTAL.labels(result="offered").inc()
    logger.info(f"{log(user)} Opened a website purchase link")
    await message.answer(
        i18n.get("msg-web-link-confirm"),
        reply_markup=confirm_keyboard(
            token, i18n.get("btn-web-link-confirm"), i18n.get("btn-web-link-cancel")
        ),
    )


@inject
@router.callback_query(F.data.startswith(WEB_LINK_CONFIRM_PREFIX))
async def on_web_link_confirm(
    callback: CallbackQuery,
    user: UserDto,
    i18n: FromDishka[TranslatorRunner],
    billing: FromDishka[BillingClient],
) -> None:
    token = token_from_callback(callback.data)
    if token is None:
        logger.warning(f"{log(user)} Malformed website purchase button")
        await _answer(callback, user)
        return

    result = await billing.claim_web_order(user.telegram_id, token)
    WEB_LINK_TOTAL.labels(result=result.value).inc()
    logger.info(f"{log(user)} Website purchase link result={result.value}")

    message_key = _RESULT_MESSAGES.get(result)
    if message_key is None:
        await _answer(callback, user, i18n.get("msg-web-link-failed"))
        return
    await _edit(callback, i18n.get(message_key))
    await _answer(callback, user)


@inject
@router.callback_query(F.data == WEB_LINK_CANCEL)
async def on_web_link_cancel(
    callback: CallbackQuery,
    user: UserDto,
    i18n: FromDishka[TranslatorRunner],
) -> None:
    WEB_LINK_TOTAL.labels(result="cancelled").inc()
    await _edit(callback, i18n.get("msg-web-link-cancelled"))
    await _answer(callback, user)
