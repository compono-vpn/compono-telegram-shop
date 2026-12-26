from aiogram import Bot
from dishka.integrations.taskiq import FromDishka, inject
from redis.asyncio import Redis

from src.infrastructure.billing import BillingClient
from src.infrastructure.taskiq.broker import broker
from src.services.notification import NotificationService
from src.services.stars_reconciler import StarsReconciler
from src.services.user import UserService


@broker.task(schedule=[{"cron": "*/10 * * * *"}], retry_on_error=False)
@inject
async def reconcile_stars_payments_task(
    bot: FromDishka[Bot],
    billing: FromDishka[BillingClient],
    user_service: FromDishka[UserService],
    notification_service: FromDishka[NotificationService],
    redis_client: FromDishka[Redis],
) -> None:
    await StarsReconciler(
        bot=bot,
        billing=billing,
        user_service=user_service,
        notification_service=notification_service,
        redis_client=redis_client,
    ).run()
