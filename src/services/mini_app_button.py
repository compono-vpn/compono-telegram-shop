from aiogram import Bot
from aiogram.types import MenuButtonWebApp, WebAppInfo
from loguru import logger

from src.core.config import AppConfig
from src.core.constants import API_V1
from src.core.enums import MiniAppAudience
from src.core.i18n.texts import t


async def set_mini_app_button(bot: Bot, config: AppConfig) -> None:
    """The button next to the message field: for everyone, or only in the owner's chat."""
    if config.mini_app_for == MiniAppAudience.NOBODY:
        return
    chat_id = config.bot.dev_id if config.mini_app_for == MiniAppAudience.ADMINS else None
    host = config.mini_app_host or config.domain.get_secret_value()
    url = f"https://{host}{API_V1}/app/"
    try:
        await bot.set_chat_menu_button(
            chat_id=chat_id,
            menu_button=MenuButtonWebApp(text=t("app-open"), web_app=WebAppInfo(url=url)),
        )
        logger.info(f"Mini app button is set for {config.mini_app_for}")
    except Exception:
        logger.opt(exception=True).warning("Could not set the mini app button")
