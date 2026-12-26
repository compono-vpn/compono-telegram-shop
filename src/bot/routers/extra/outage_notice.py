from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, Message
from dishka import FromDishka
from dishka.integrations.aiogram_dialog import inject
from fluentogram import TranslatorRunner
from loguru import logger
from redis.asyncio import Redis

from src.bot.filters import PrivilegedFilter
from src.core.constants import OUTAGE_NOTICE_PREFIX
from src.core.utils.formatters import format_user_log as log
from src.models.dto import UserDto
from src.services.outage_notice import record_decision

router = Router(name=__name__)
router.callback_query.filter(PrivilegedFilter())


@inject
@router.callback_query(F.data.startswith(OUTAGE_NOTICE_PREFIX))
async def on_outage_decision(
    callback: CallbackQuery,
    user: UserDto,
    redis_client: FromDishka[Redis],
    i18n: FromDishka[TranslatorRunner],
) -> None:
    parts = (callback.data or "").removeprefix(OUTAGE_NOTICE_PREFIX).split(":")
    if len(parts) != 3 or parts[0] not in ("send", "skip") or not parts[2].isdigit():
        logger.warning(f"{log(user)} Malformed outage callback '{callback.data}'")
        await callback.answer()
        return
    decision, kind, incident_id = parts
    recorded = await record_decision(redis_client, int(incident_id), kind, decision)
    logger.info(f"{log(user)} Outage notice '{kind}' {incident_id}: {decision}, {recorded=}")
    if recorded is None:
        answer = "ntf-outage-answer-late"
    elif recorded is False:
        answer = "ntf-outage-answer-decided"
    else:
        answer = f"ntf-outage-answer-{decision}"
    await callback.answer(i18n.get(answer), show_alert=True)
    if isinstance(callback.message, Message):
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
        except TelegramBadRequest as exception:
            # A double tap: the first one already removed the buttons.
            if "message is not modified" not in str(exception).lower():
                raise
