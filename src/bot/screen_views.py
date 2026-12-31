from loguru import logger

from src.core.metrics import SCREEN_VIEWS_TOTAL
from src.core.utils.formatters import format_user_log as log
from src.models.dto import UserDto


def audience(user: UserDto) -> str:
    subscription = user.current_subscription
    if not subscription:
        return "none"
    kind = "trial" if subscription.is_trial else "paid"
    return kind if subscription.is_active else f"{kind}_ended"


def saw_screen(user: UserDto, screen: str) -> None:
    who = audience(user)
    SCREEN_VIEWS_TOTAL.labels(screen=screen, audience=who).inc()
    logger.info(f"{log(user)} Saw screen '{screen}' as '{who}'")
