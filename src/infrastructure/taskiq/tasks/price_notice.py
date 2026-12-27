from aiogram import Bot
from dishka.integrations.taskiq import FromDishka, inject
from redis.asyncio import Redis

from src.core.config import AppConfig
from src.core.utils.time import datetime_now
from src.infrastructure.billing import BillingClient
from src.infrastructure.taskiq.broker import broker
from src.services.notification import NotificationService
from src.services.price_notice import PriceNotices, PriceNoticesConfig


@broker.task(schedule=[{"cron": "*/5 * * * *"}], retry_on_error=False)
@inject
async def send_price_notices_task(
    billing: FromDishka[BillingClient],
    notification_service: FromDishka[NotificationService],
    redis_client: FromDishka[Redis],
    bot: FromDishka[Bot],
    app_config: FromDishka[AppConfig],
) -> None:
    config = PriceNoticesConfig()
    if not config.enabled:
        return
    notices = PriceNotices(
        redis_client,
        billing,
        notification_service,
        bot,
        channel=config.channel,
        owner_id=app_config.bot.dev_id,
    )
    await notices.tick(datetime_now())
