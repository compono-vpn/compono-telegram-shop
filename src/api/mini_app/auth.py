from datetime import timedelta
from typing import Annotated

from aiogram import Bot
from aiogram.utils.web_app import safe_parse_webapp_init_data
from dishka.integrations.fastapi import FromDishka, inject
from fastapi import Header, HTTPException
from loguru import logger

from src.core.config import AppConfig
from src.core.enums import AccessMode, MiniAppAudience
from src.core.i18n.texts import use_language
from src.core.utils.time import datetime_now
from src.infrastructure.billing import BillingClient
from src.infrastructure.billing.converters import billing_subscription_to_dto
from src.models.dto import UserDto
from src.services.settings import SettingsService
from src.services.user import UserService

SCHEME = "tma "
MAX_AGE = timedelta(hours=24)


def telegram_id(authorization: str, bot_token: str) -> int:
    """The Telegram user who opened the app, proven by Telegram's signature."""
    if not authorization.startswith(SCHEME):
        raise HTTPException(401, "unauthorized")
    try:
        data = safe_parse_webapp_init_data(bot_token, authorization.removeprefix(SCHEME))
    except ValueError:
        raise HTTPException(401, "unauthorized") from None
    if data.user is None or datetime_now() - data.auth_date > MAX_AGE:
        raise HTTPException(401, "expired")
    return data.user.id


@inject
async def current_user(
    config: FromDishka[AppConfig],
    bot: FromDishka[Bot],
    billing: FromDishka[BillingClient],
    user_service: FromDishka[UserService],
    settings_service: FromDishka[SettingsService],
    authorization: Annotated[str, Header()] = "",
) -> UserDto:
    user = await user_service.get(telegram_id(authorization, bot.token))
    if user is None:
        raise HTTPException(403, "start_the_bot")
    use_language(user.language)
    if user.is_blocked:
        raise HTTPException(403, "closed")
    if not user.is_privileged:
        settings = await settings_service.get()
        restricted = settings.access_mode == AccessMode.RESTRICTED
        channel_gate = config.bot.channel_address or settings.channel_required
        if config.mini_app_for != MiniAppAudience.EVERYONE or restricted or channel_gate:
            raise HTTPException(403, "closed")
        if settings.rules_required and not user.is_rules_accepted:
            raise HTTPException(403, "start_the_bot")
    try:
        subscription = await billing.get_current_subscription(user.telegram_id)
        user.current_subscription = (
            billing_subscription_to_dto(subscription) if subscription else None
        )
    except Exception:
        logger.opt(exception=True).warning("Mini app could not read the subscription")
        raise HTTPException(503, "try_again") from None
    return user
