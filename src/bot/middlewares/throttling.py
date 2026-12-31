from typing import Any, Awaitable, Callable

from aiogram.types import Message, TelegramObject
from cachetools import TTLCache
from dishka import AsyncContainer
from loguru import logger

from src.bot.routers.extra.support import SupportChat
from src.core.constants import CONTAINER_KEY, USER_KEY
from src.core.enums import MiddlewareEventType
from src.core.metrics import THROTTLED_REQUESTS_TOTAL
from src.core.utils.message_payload import MessagePayload
from src.models.dto import UserDto
from src.services.notification import NotificationService

from .base import EventTypedMiddleware


class ThrottlingMiddleware(EventTypedMiddleware):
    __event_types__ = [MiddlewareEventType.MESSAGE, MiddlewareEventType.CALLBACK_QUERY]
    __lets_payments_through__ = True

    def __init__(self, ttl: float = 0.5) -> None:
        self.cache: TTLCache[int, Any] = TTLCache(maxsize=10_000, ttl=ttl)

    async def middleware_logic(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        container: AsyncContainer = data[CONTAINER_KEY]
        user: UserDto = data[USER_KEY]

        notification_service: NotificationService = await container.get(NotificationService)

        if user.telegram_id in self.cache and not await self._writes_to_support(event, data):
            THROTTLED_REQUESTS_TOTAL.inc()
            await notification_service.notify_user(
                user=user,
                payload=MessagePayload(i18n_key="ntf-throttling-many-requests"),
            )
            logger.warning(f"User '{user.telegram_id}' throttled")
            return

        self.cache[user.telegram_id] = None
        return await handler(event, data)

    async def _writes_to_support(self, event: TelegramObject, data: dict[str, Any]) -> bool:
        return isinstance(event, Message) and bool(await SupportChat()(event, **data))
