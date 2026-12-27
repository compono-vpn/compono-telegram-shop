import time

from dishka.integrations.taskiq import FromDishka, inject
from redis.asyncio import Redis
from remnapy import RemnawaveSDK

from src.infrastructure.taskiq.broker import broker
from src.services.dead_server import DeadServers, DeadServersConfig, read_metrics
from src.services.notification import NotificationService
from src.services.outage_notice import OutageNoticesConfig, read_page


@broker.task(schedule=[{"cron": "* * * * *"}], retry_on_error=False)
@inject
async def check_dead_servers_task(
    remnawave: FromDishka[RemnawaveSDK],
    notification_service: FromDishka[NotificationService],
    redis_client: FromDishka[Redis],
) -> None:
    config = DeadServersConfig()
    if not config.enabled:
        return
    page, routes = await read_page(OutageNoticesConfig())
    readings = None if routes is None else read_metrics(page, routes, time.time())
    await DeadServers(redis_client, remnawave, notification_service, config.act).tick(readings)
