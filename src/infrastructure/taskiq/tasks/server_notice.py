from dishka.integrations.taskiq import FromDishka, inject
from redis.asyncio import Redis

from src.core.utils.time import datetime_now
from src.infrastructure.billing import BillingClient
from src.infrastructure.taskiq.broker import broker
from src.services.notification import NotificationService
from src.services.server_notice import ServerNotices, ServerNoticesConfig


@broker.task(schedule=[{"cron": "*/10 * * * *"}], retry_on_error=False)
@inject
async def send_server_notices_task(
    billing: FromDishka[BillingClient],
    notification_service: FromDishka[NotificationService],
    redis_client: FromDishka[Redis],
) -> None:
    if ServerNoticesConfig().enabled:
        await ServerNotices(redis_client, billing, notification_service).tick(datetime_now())
