from dishka.integrations.taskiq import FromDishka, inject
from redis.asyncio import Redis

from src.infrastructure.billing import BillingClient
from src.infrastructure.taskiq.broker import broker
from src.services.notification import NotificationService
from src.services.outage_notice import OutageNotices, OutageNoticesConfig, read_servers


@broker.task(schedule=[{"cron": "* * * * *"}], retry_on_error=False)
@inject
async def check_outage_notices_task(
    billing: FromDishka[BillingClient],
    notification_service: FromDishka[NotificationService],
    redis_client: FromDishka[Redis],
) -> None:
    config = OutageNoticesConfig()
    if not config.enabled:
        return
    notices = OutageNotices(redis_client, billing, notification_service)
    await notices.tick(await read_servers(config))
