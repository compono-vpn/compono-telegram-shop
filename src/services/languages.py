"""Which languages customers use: a count only, never who."""

from datetime import timedelta
from typing import Optional

from dishka import AsyncContainer
from loguru import logger
from redis.asyncio import Redis

from src.core.enums import Locale
from src.core.metrics import USER_LANGUAGES_TOTAL
from src.models.dto import UserDto

COUNT_EVERY = timedelta(days=7)


async def count_language(
    container: AsyncContainer, user: UserDto, telegram_code: Optional[str]
) -> None:
    """Each customer counts once a week, by the language set in Telegram and the one shown."""
    try:
        redis_client = await container.get(Redis)
        if not await redis_client.set(
            f"language_counted:{user.telegram_id}", 1, ex=COUNT_EVERY, nx=True
        ):
            return
    except Exception:
        logger.warning("Could not count the language of a customer")
        return
    code = (telegram_code or "").lower().split("-")[0]
    USER_LANGUAGES_TOTAL.labels(
        telegram=code if code in Locale else "other" if code else "none",
        shown=user.language.value,
    ).inc()
