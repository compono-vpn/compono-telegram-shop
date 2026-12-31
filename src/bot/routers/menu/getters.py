from typing import Any

from aiogram_dialog import DialogManager
from dishka import FromDishka
from dishka.integrations.aiogram_dialog import inject
from fluentogram import TranslatorRunner
from loguru import logger

from src.bot.menu_card import offer_card, subscription_card, trial_card
from src.bot.plan_screen import period_phrase
from src.bot.proxy_view import (
    build_proxy_message,
    fallback_buttons,
    free_url,
    load_proxy_view,
    primary_desktop_url,
    primary_phone_url,
)
from src.bot.routers.subscription.month_offer import month_offer
from src.bot.screen_views import saw_screen
from src.core.config import AppConfig
from src.core.enums import ReferralLevel, SubscriptionStatus
from src.core.exceptions import MenuRenderingError
from src.core.utils.formatters import (
    format_username_to_url,
    i18n_format_device_limit,
)
from src.infrastructure.billing import BillingClient
from src.infrastructure.billing.converters import billing_settings_to_dto
from src.models.dto import UserDto
from src.services.channel_incentive import ChannelIncentiveService
from src.services.experiment import ExperimentService
from src.services.first_screen import cheapest_month_price
from src.services.referral import ReferralService
from src.services.remnawave import RemnawaveService
from src.services.subscription import SubscriptionService
from src.services.trial_activation import trial_works


@inject
async def menu_getter(
    dialog_manager: DialogManager,
    config: AppConfig,
    user: UserDto,
    i18n: FromDishka[TranslatorRunner],
    billing: FromDishka[BillingClient],
    referral_service: FromDishka[ReferralService],
    experiment_service: FromDishka[ExperimentService],
    channel_incentive_service: FromDishka[ChannelIncentiveService],
    remnawave_service: FromDishka[RemnawaveService],
    **kwargs: Any,
) -> dict[str, Any]:
    try:
        settings = billing_settings_to_dto(await billing.get_settings())
        support_username = config.bot.support_username.get_secret_value()
        ref_link = await referral_service.get_ref_link(user.referral_code)
        subscription = user.current_subscription
        active = bool(subscription and subscription.is_active)
        paid = bool(subscription and not subscription.is_trial)

        trial_plan = None
        if not subscription and not await billing.has_used_trial(user.telegram_id):
            if await experiment_service.is_trial_offer_enabled(user):
                trial_plan = await billing.get_trial_plan()

        disabled = bool(subscription and subscription.get_status == SubscriptionStatus.DISABLED)
        offer = None
        if not paid and not trial_plan and not disabled:
            offer = await month_offer(billing, experiment_service, channel_incentive_service, user)
        connect_first = bool(
            offer and active and not await trial_works(user, remnawave_service, billing)
        )

        price_from = await cheapest_month_price(billing, user.telegram_id) if trial_plan else None
        plans_label = i18n.get("btn-menu-plans", price_from=price_from or False)
        if active and paid:
            plans_label = i18n.get("btn-menu-change")

        if subscription:
            card = subscription_card(subscription, offer)
        elif trial_plan:
            card = trial_card(trial_plan)
        else:
            card = offer_card(offer)
        saw_screen(user, "menu")

        return {
            "card": card,
            "status": subscription.get_status if subscription else None,
            "reset_time": subscription.get_expire_time if subscription else False,
            "trial_available": bool(trial_plan),
            "offer_label": f"{offer.title} {period_phrase(offer.days)} · {offer.price}"
            if offer
            else "",
            "offer_first": bool(offer) and not connect_first,
            "offer_second": connect_first,
            "plans_label": plans_label,
            "connectable": active,
            "renewable": bool(
                paid and subscription and not subscription.is_unlimited and not disabled
            ),
            "has_device_limit": bool(active and subscription and subscription.has_devices_limit),
            "support": format_username_to_url(support_username, i18n.get("contact-support-help")),
            "help_menu": config.help_menu_enabled,
            "invite": i18n.get(
                "referral-invite-message",
                url=ref_link,
                invitee_discount=settings.referral.invitee_reward.amount,
                referrer_days=settings.referral.reward.config.get(ReferralLevel.FIRST, 14),
                long_referrer_days=settings.referral.reward.long_purchase_amount or 30,
            ),
            "is_referral_enable": settings.referral.enable,
        }
    except Exception as exception:
        raise MenuRenderingError(str(exception)) from exception


@inject
async def connect_getter(
    dialog_manager: DialogManager,
    config: AppConfig,
    user: UserDto,
    **kwargs: Any,
) -> dict[str, Any]:
    subscription = user.current_subscription
    url = ""
    if subscription and subscription.url:
        url = SubscriptionService.build_connect_url(subscription.url, config.website_url)
    return {"url": url}


@inject
async def devices_getter(
    dialog_manager: DialogManager,
    user: UserDto,
    remnawave_service: FromDishka[RemnawaveService],
    **kwargs: Any,
) -> dict[str, Any]:
    if not user.current_subscription:
        logger.warning(f"User '{user.telegram_id}' has no subscription, returning empty devices")
        return {
            "current_count": 0,
            "max_count": i18n_format_device_limit(0),
            "devices": [],
            "devices_empty": True,
        }

    try:
        devices = await remnawave_service.get_devices_user(user)
    except Exception:
        logger.opt(exception=True).warning(f"Failed to fetch devices for user '{user.telegram_id}'")
        devices = []

    formatted_devices = [
        {
            "short_hwid": device.hwid[:32],
            "hwid": device.hwid,
            "platform": device.platform or "",
            "device_model": device.device_model or "",
            "user_agent": device.user_agent or "",
        }
        for device in devices
    ]

    dialog_manager.dialog_data["hwid_map"] = formatted_devices

    return {
        "current_count": len(devices),
        "max_count": i18n_format_device_limit(user.current_subscription.device_limit),
        "devices": formatted_devices,
        "devices_empty": len(devices) == 0,
    }


@inject
async def invite_getter(
    dialog_manager: DialogManager,
    user: UserDto,
    config: AppConfig,
    i18n: FromDishka[TranslatorRunner],
    billing: FromDishka[BillingClient],
    referral_service: FromDishka[ReferralService],
    **kwargs: Any,
) -> dict[str, Any]:
    settings = billing_settings_to_dto(await billing.get_settings())
    referral_settings = settings.referral
    reward_type = referral_settings.reward.type.value
    is_points = referral_settings.reward.is_points

    referrals = await referral_service.get_referral_count(user.telegram_id)
    payments = await referral_service.get_reward_count(user.telegram_id)
    ref_link = await referral_service.get_ref_link(user.referral_code)
    support_username = config.bot.support_username.get_secret_value()
    support_link = format_username_to_url(
        support_username, i18n.get("contact-support-withdraw-points")
    )

    return {
        "reward_type": reward_type,
        "referrals": referrals,
        "payments": payments,
        "points": user.points,
        "is_points_reward": is_points,
        "has_points": True if user.points > 0 else False,
        "referral_link": ref_link,
        "invite": i18n.get(
            "referral-invite-message",
            url=ref_link,
            invitee_discount=referral_settings.invitee_reward.amount,
            referrer_days=referral_settings.reward.config.get(ReferralLevel.FIRST, 14),
            long_referrer_days=referral_settings.reward.long_purchase_amount or 30,
        ),
        "withdraw": support_link,
        "invitee_discount": referral_settings.invitee_reward.amount,
        "long_reward_amount": referral_settings.reward.long_purchase_amount or 30,
        "long_reward_min_days": referral_settings.reward.long_purchase_min_days,
    }


@inject
async def info_getter(
    app_config: FromDishka[AppConfig],
    user: UserDto,
    billing: FromDishka[BillingClient],
    remnawave_service: FromDishka[RemnawaveService],
    **kwargs: Any,
) -> dict[str, Any]:
    domain = app_config.hydra_primary_domain
    proxy_view = await load_proxy_view(billing, user)
    is_beta_tester = 0
    if user.current_subscription:
        try:
            is_beta_tester = int(await remnawave_service.is_beta_tester(user.current_subscription))
        except Exception:
            logger.opt(exception=True).warning(
                f"Failed to resolve beta tester status for user '{user.telegram_id}'"
            )
    return {
        "user_id": str(user.telegram_id),
        "user_name": user.name,
        "personal_discount": user.personal_discount,
        "loyalty_discount": user.loyalty_discount,
        "is_beta_tester": is_beta_tester,
        "tg_proxy_available": bool(proxy_view.proxies) or proxy_view.entitled,
        "ios_app_url": SubscriptionService.build_ios_app_url(app_config.website_url),
        "privacy_url": f"https://{domain}/ru/privacy/",
        "terms_url": f"https://{domain}/ru/terms/",
    }


@inject
async def tg_proxy_getter(
    dialog_manager: DialogManager,
    user: UserDto,
    billing: FromDishka[BillingClient],
    **kwargs: Any,
) -> dict[str, Any]:
    view = await load_proxy_view(billing, user)
    phone_url = primary_phone_url(view) if view.entitled else ""
    desktop_url = primary_desktop_url(view) if view.entitled else ""
    free = free_url(view) if view.personal_loaded else ""

    return {
        "proxies": view.proxies,
        "proxy_message": build_proxy_message(view),
        "has_proxies": len(view.proxies) > 0,
        "is_entitled": view.entitled,
        "is_fallback": not view.personal_loaded,
        "has_personal": view.has_personal,
        "phone_url": phone_url,
        "desktop_url": desktop_url,
        "free_url": free,
        "has_phone": bool(phone_url),
        "has_desktop": bool(desktop_url),
        "has_free": bool(free),
        "fallback_buttons": fallback_buttons(view) if not view.personal_loaded else [],
        "show_plans_offer": view.personal_loaded and not view.entitled,
        "can_buy_proxy": view.can_buy,
        "can_renew_proxy": view.can_renew,
        "proxy_price": view.price_text,
    }


@inject
async def invite_about_getter(
    dialog_manager: DialogManager,
    i18n: FromDishka[TranslatorRunner],
    billing: FromDishka[BillingClient],
    **kwargs: Any,
) -> dict[str, Any]:
    settings = billing_settings_to_dto(await billing.get_settings())
    referral_settings = settings.referral
    reward_strategy = referral_settings.reward.strategy.value
    reward_type = referral_settings.reward.type.value
    config_levels = referral_settings.reward.config
    accrual_strategy = referral_settings.accrual_strategy.value
    max_level = referral_settings.level.value

    # Check if all reward values are identical
    values = list(config_levels.values())
    identical_reward = len(values) <= 1 or all(v == values[0] for v in values)

    reward_levels: dict[str, str] = {}
    for level, val in config_levels.items():
        lvl_int = level.value
        if lvl_int <= max_level:
            reward_levels[f"reward_level_{lvl_int}"] = i18n.get(
                "msg-invite-reward",
                value=val,
                reward_strategy_type=reward_strategy,
                reward_type=reward_type,
            )

    return {
        **reward_levels,
        "reward_type": reward_type,
        "reward_strategy_type": reward_strategy,
        "accrual_strategy": accrual_strategy,
        "identical_reward": identical_reward,
        "max_level": max_level,
        "invitee_discount": referral_settings.invitee_reward.amount,
        "long_reward_amount": referral_settings.reward.long_purchase_amount or 30,
        "long_reward_min_days": referral_settings.reward.long_purchase_min_days,
    }
