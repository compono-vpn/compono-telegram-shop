from typing import Any, Callable, Optional

from aiogram.types import CallbackQuery
from aiogram_dialog import DialogManager, StartMode
from aiogram_dialog.widgets.kbd import Button, Row, Url
from aiogram_dialog.widgets.text import Format
from loguru import logger
from redis.asyncio import Redis

from src.bot.states import Help
from src.core.constants import CONFIG_KEY, CONTAINER_KEY, USER_KEY
from src.core.enums import SupportTopic
from src.core.utils.formatters import format_user_log as log
from src.models.dto import UserDto
from src.services.support_desk import open_chat

from .i18n_format import I18nFormat

SUPPORT_DATA_KEY = "support"


def support_context(topic: str, check: str = "") -> dict[str, str]:
    return {"topic": topic, "check": check}


def desk_is_on(data: Any, widget: Any, manager: DialogManager) -> bool:
    return bool(manager.middleware_data[CONFIG_KEY].support_desk_enabled)


def desk_is_off(data: Any, widget: Any, manager: DialogManager) -> bool:
    return not desk_is_on(data, widget, manager)


def _on_person(topic: Optional[SupportTopic]) -> Callable[..., Any]:
    async def on_person(callback: CallbackQuery, widget: Button, manager: DialogManager) -> None:
        user: UserDto = manager.middleware_data[USER_KEY]
        stored = manager.dialog_data.get(SUPPORT_DATA_KEY) or {}
        chosen = topic or SupportTopic(stored.get("topic", SupportTopic.GENERAL))
        check = "" if topic else stored.get("check", "")
        redis_client = await manager.middleware_data[CONTAINER_KEY].get(Redis)
        await open_chat(redis_client, user, chosen, check)
        logger.info(f"{log(user)} Opened support, topic '{chosen}'")
        await manager.start(Help.PERSON, mode=StartMode.RESET_STACK)

    return on_person


def person_row(
    widget_id: str,
    url: str = "{person_url}",
    *,
    text: str = "btn-help-person",
    topic: Optional[SupportTopic] = None,
    when: Any = None,
) -> Row:
    """The desk inside the bot when it is on, otherwise the support account."""
    return Row(
        Url(text=I18nFormat(text), id=widget_id, url=Format(url), when=desk_is_off),
        Button(
            text=I18nFormat(text),
            id=f"{widget_id}_desk",
            on_click=_on_person(topic),
            when=desk_is_on,
        ),
        when=when,
    )
