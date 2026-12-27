from aiogram import F, Router
from aiogram.fsm.state import State
from aiogram.types import CallbackQuery
from aiogram_dialog import DialogManager, ShowMode, StartMode
from loguru import logger

from src.bot.routers.subscription.handlers import (
    CHOOSE_PERIOD_KEY,
    ONE_TAP_RENEW_KEY,
    SHOW_PLANS_KEY,
)
from src.bot.states import DashboardUser, Subscription, state_from_string
from src.core.constants import GOTO_PREFIX, PURCHASE_PERIODS, PURCHASE_PLANS, PURCHASE_PREFIX
from src.core.enums import PurchaseType
from src.core.utils.formatters import format_user_log as log
from src.models.dto import UserDto

router = Router(name=__name__)


def is_admin_state(state: State) -> bool:
    return (state.group.__name__ if state.group else "").startswith("Dashboard")


@router.callback_query(F.data.startswith(GOTO_PREFIX))
async def on_goto(callback: CallbackQuery, dialog_manager: DialogManager, user: UserDto) -> None:
    logger.info(f"{log(user)} Go to '{callback.data}'")
    data = callback.data.removeprefix(GOTO_PREFIX)  # type: ignore[union-attr]

    if data.startswith(PURCHASE_PREFIX):
        start_data = {
            f"{PURCHASE_PREFIX}{PurchaseType.RENEW}": {ONE_TAP_RENEW_KEY: True},
            f"{PURCHASE_PREFIX}{PURCHASE_PERIODS}": {CHOOSE_PERIOD_KEY: True},
            f"{PURCHASE_PREFIX}{PURCHASE_PLANS}": {SHOW_PLANS_KEY: True},
        }.get(data)
        await dialog_manager.bg(
            user_id=user.telegram_id,
            chat_id=user.telegram_id,
        ).start(
            state=Subscription.MAIN,
            data=start_data,
            mode=StartMode.RESET_STACK,
            show_mode=ShowMode.DELETE_AND_SEND,
        )
        await callback.answer()
        return

    state = state_from_string(data)

    if not state:
        logger.warning(f"{log(user)} Trying go to not exist state '{data}'")
        await callback.answer()
        return

    if is_admin_state(state) and not user.is_privileged:
        # The button is sent only in admin alerts; anyone else sending this data is refused.
        logger.warning(f"{log(user)} Refused go to admin state '{data}'")
        await callback.answer()
        return

    if state == DashboardUser.MAIN:
        parts = data.split(":")

        try:
            target_telegram_id = int(parts[2])
        except ValueError:
            logger.warning(f"{log(user)} Invalid target_telegram_id in callback: {parts[2]}")

        await dialog_manager.bg(
            user_id=user.telegram_id,
            chat_id=user.telegram_id,
        ).start(
            state=DashboardUser.MAIN,
            data={"target_telegram_id": target_telegram_id},
            mode=StartMode.RESET_STACK,
            show_mode=ShowMode.DELETE_AND_SEND,
        )
        logger.debug(f"{log(user)} Redirected to user '{target_telegram_id}'")
        await callback.answer()
        return

    logger.debug(f"{log(user)} Redirected to '{state}'")
    await dialog_manager.bg(
        user_id=user.telegram_id,
        chat_id=user.telegram_id,
    ).start(
        state=state,
        mode=StartMode.RESET_STACK,
        show_mode=ShowMode.DELETE_AND_SEND,
    )
    await callback.answer()
