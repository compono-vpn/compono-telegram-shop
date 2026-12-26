from aiogram.fsm.state import State
from aiogram.types import CallbackQuery
from aiogram_dialog import DialogManager
from aiogram_dialog.widgets.kbd import Button
from loguru import logger

from src.bot.states import Help
from src.core.constants import USER_KEY
from src.core.metrics import HELP_TOPICS_TOTAL
from src.core.utils.formatters import format_user_log as log
from src.models.dto import UserDto

from .getters import HelpTopic

TOPIC_STATES: dict[HelpTopic, State] = {
    HelpTopic.CONNECT: Help.CONNECT,
    HelpTopic.PAID: Help.PAID,
    HelpTopic.PAY: Help.PAY,
    HelpTopic.LINK: Help.LINK,
    HelpTopic.WEBSITE: Help.WEBSITE,
    HelpTopic.DEDICATED_IP: Help.DEDICATED_IP,
}


def topic_button_id(topic: HelpTopic) -> str:
    return topic.name.lower()


async def on_topic(callback: CallbackQuery, widget: Button, dialog_manager: DialogManager) -> None:
    topic = HelpTopic[str(widget.widget_id).upper()]
    user: UserDto = dialog_manager.middleware_data[USER_KEY]
    HELP_TOPICS_TOTAL.labels(topic=topic.value, result="opened").inc()
    logger.info(f"{log(user)} Opened help topic '{topic}'")
    await dialog_manager.switch_to(TOPIC_STATES[topic])


async def on_solved(callback: CallbackQuery, widget: Button, dialog_manager: DialogManager) -> None:
    state = dialog_manager.current_context().state
    topic = next((t for t, s in TOPIC_STATES.items() if s == state), None)
    user: UserDto = dialog_manager.middleware_data[USER_KEY]
    if topic:
        HELP_TOPICS_TOTAL.labels(topic=topic.value, result="solved").inc()
        logger.info(f"{log(user)} Help topic '{topic}' solved")
    await dialog_manager.switch_to(Help.SOLVED)
