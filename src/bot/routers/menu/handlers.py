from typing import Any

from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, Message
from aiogram_dialog import DialogManager, ShowMode, StartMode, SubManager
from aiogram_dialog.widgets.kbd import Button
from dishka import FromDishka
from dishka.integrations.aiogram_dialog import inject
from fluentogram import TranslatorRunner
from loguru import logger

from src.bot.keyboards import CALLBACK_CHANNEL_CONFIRM, CALLBACK_RULES_ACCEPT, get_channel_keyboard
from src.bot.routers.subscription.handlers import (
    CHOOSE_PERIOD_KEY,
    FROM_MENU_KEY,
    MONTH_OFFER_KEY,
    SHOW_PLANS_KEY,
)
from src.bot.states import Dashboard, MainMenu, Subscription
from src.core.config import AppConfig
from src.core.constants import USER_KEY
from src.core.enums import Locale, MediaType
from src.core.i18n.texts import other_language, t
from src.core.metrics import TV_PAIR_TOTAL
from src.core.utils.formatters import format_user_log as log
from src.core.utils.message_payload import MessagePayload
from src.core.utils.qr import qr_picture
from src.infrastructure.billing import BillingClient
from src.infrastructure.billing.client import BillingClientError
from src.models.dto import UserDto
from src.services.channel_incentive import ChannelIncentiveService
from src.services.experiment import TRIAL_EXPERIMENT_KEY, ExperimentService
from src.services.notification import NotificationService
from src.services.referral import ReferralService
from src.services.remnawave import BetaTesterEnrollmentResult, RemnawaveService
from src.services.subscription import SubscriptionService
from src.services.tv_pair import code_from_start_text, confirm_keyboard, display_code
from src.services.tv_pair import log_code as log_tv_code
from src.services.user import UserService
from src.services.widgets import WidgetService

router = Router(name=__name__)

BETA_TESTERS_DEEP_LINK = "beta_testers"


def _record_trial_activation(experiment_service: ExperimentService, user: UserDto) -> None:
    try:
        experiment_service.record_conversion(
            TRIAL_EXPERIMENT_KEY,
            user.telegram_id,
            "trial_activated",
            created_at=user.created_at,
        )
        return
    except TypeError:
        experiment_service.record_conversion(
            TRIAL_EXPERIMENT_KEY,
            user.telegram_id,
            "trial_activated",
        )


async def on_open_dashboard(
    callback: CallbackQuery, widget: Button, dialog_manager: DialogManager
) -> None:
    # aiogram-dialog runs a button's handler even when `when` hides it, so check the role here.
    user: UserDto = dialog_manager.middleware_data[USER_KEY]
    if not user.is_privileged:
        logger.warning(f"{log(user)} Refused the dashboard: not an admin")
        return
    await dialog_manager.start(state=Dashboard.MAIN, mode=StartMode.RESET_STACK)


async def on_start_dialog(
    user: UserDto,
    dialog_manager: DialogManager,
) -> None:
    logger.info(f"{log(user)} Started dialog")
    await dialog_manager.start(
        state=MainMenu.MAIN,
        mode=StartMode.RESET_STACK,
        show_mode=ShowMode.DELETE_AND_SEND,
    )


async def _maybe_prompt_channel_incentive(
    user: UserDto,
    channel_incentive_service: ChannelIncentiveService,
    notification_service: NotificationService,
) -> None:
    channel_url = channel_incentive_service.channel_url
    if not channel_url:
        return
    if not await channel_incentive_service.should_prompt(user):
        return
    await notification_service.notify_user(
        user=user,
        payload=MessagePayload(
            i18n_key="ntf-channel-incentive",
            i18n_kwargs={"percent": channel_incentive_service.discount_percent},
            reply_markup=get_channel_keyboard(channel_url),
            auto_delete_after=None,
            add_close_button=False,
        ),
    )


@inject
@router.message(CommandStart(ignore_case=True), F.text.endswith(f" {BETA_TESTERS_DEEP_LINK}"))
async def on_beta_testers_start_command(
    message: Message,
    user: UserDto,
    dialog_manager: DialogManager,
    i18n: FromDishka[TranslatorRunner],
    remnawave_service: FromDishka[RemnawaveService],
) -> None:
    result = await remnawave_service.enroll_beta_tester(user)
    message_key = {
        BetaTesterEnrollmentResult.ENROLLED: "msg-beta-tester-enrolled",
        BetaTesterEnrollmentResult.ALREADY_ENROLLED: "msg-beta-tester-already-enrolled",
        BetaTesterEnrollmentResult.INELIGIBLE: "msg-beta-tester-ineligible",
    }[result]
    await message.answer(i18n.get(message_key))
    await on_start_dialog(user, dialog_manager)


def _is_tv_pair_start(message: Message) -> bool:
    return code_from_start_text(message.text) is not None


@inject
@router.message(CommandStart(ignore_case=True), _is_tv_pair_start)
async def on_tv_pair_start_command(
    message: Message,
    user: UserDto,
    i18n: FromDishka[TranslatorRunner],
) -> None:
    """/start tv-<CODE> from the TV's QR code: ask before claiming (anti-phishing)."""
    code = code_from_start_text(message.text)
    if code is None:  # the filter already matched; keeps type checkers happy
        return
    TV_PAIR_TOTAL.labels(result="offered").inc()
    logger.info(f"{log(user)} Opened a TV pairing link code={log_tv_code(code)}")
    await message.answer(
        i18n.get("msg-tv-pair-confirm", code=display_code(code)),
        reply_markup=confirm_keyboard(
            code, i18n.get("btn-tv-pair-confirm"), i18n.get("btn-tv-pair-cancel")
        ),
    )


@inject
@router.message(CommandStart(ignore_case=True))
async def on_start_command(
    message: Message,
    user: UserDto,
    dialog_manager: DialogManager,
    i18n: FromDishka[TranslatorRunner],
    channel_incentive_service: FromDishka[ChannelIncentiveService],
    notification_service: FromDishka[NotificationService],
) -> None:
    # A legacy /start web_<token> deep link just opens the main menu.
    if message.text and len(message.text.split()) > 1:
        param = message.text.split()[1]
        if param in {"proxy", "source-channel_proxy"}:
            await dialog_manager.start(
                MainMenu.TG_PROXY,
                mode=StartMode.RESET_STACK,
                show_mode=ShowMode.DELETE_AND_SEND,
            )
            return
        if param.startswith("web_"):
            logger.info(f"{log(user)} Received legacy web deep link '{param}', opening the menu")

    await on_start_dialog(user, dialog_manager)
    await _maybe_prompt_channel_incentive(
        user=user,
        channel_incentive_service=channel_incentive_service,
        notification_service=notification_service,
    )


@router.callback_query(F.data == CALLBACK_RULES_ACCEPT)
async def on_rules_accept(
    callback: CallbackQuery,
    user: UserDto,
    dialog_manager: DialogManager,
) -> None:
    logger.info(f"{log(user)} Accepted rules")
    await on_start_dialog(user, dialog_manager)


@router.callback_query(F.data == CALLBACK_CHANNEL_CONFIRM)
async def on_channel_confirm(
    callback: CallbackQuery,
    user: UserDto,
    dialog_manager: DialogManager,
) -> None:
    logger.info(f"{log(user)} Cofirmed join channel")
    await on_start_dialog(user, dialog_manager)


@inject
async def on_get_trial(
    callback: CallbackQuery,
    widget: Button,
    dialog_manager: DialogManager,
    billing: FromDishka[BillingClient],
    notification_service: FromDishka[NotificationService],
    experiment_service: FromDishka[ExperimentService],
) -> None:
    user: UserDto = dialog_manager.middleware_data[USER_KEY]

    if not await experiment_service.is_trial_offer_enabled(user):
        logger.info(f"{log(user)} Trial suppressed by experiment variant")
        await notification_service.notify_user(
            user=user,
            payload=MessagePayload(i18n_key="ntf-trial-unavailable"),
        )
        return

    billing_plan = await billing.get_trial_plan()

    if not billing_plan:
        await notification_service.notify_user(
            user=user,
            payload=MessagePayload(i18n_key="ntf-trial-unavailable"),
        )
        raise ValueError("Trial plan not exist")

    try:
        await billing.create_trial_subscription(user.telegram_id, billing_plan.ID)
        _record_trial_activation(experiment_service, user)
        await callback.answer(t("trial-activated"))
        await dialog_manager.start(
            state=Subscription.TRIAL,
            mode=StartMode.RESET_STACK,
            show_mode=ShowMode.EDIT,
        )
    except BillingClientError as e:
        if e.status_code == 409 or "already used trial" in e.message:
            logger.warning(f"{log(user)} Trial already used: {e}")
            await notification_service.notify_user(
                user=user,
                payload=MessagePayload(i18n_key="ntf-trial-already-used"),
            )
            return
        raise


@inject
async def on_device_delete(
    callback: CallbackQuery,
    widget: Button,
    sub_manager: SubManager,
    remnawave_service: FromDishka[RemnawaveService],
) -> None:
    await sub_manager.load_data()
    selected_short_hwid = sub_manager.item_id
    user: UserDto = sub_manager.middleware_data[USER_KEY]
    hwid_map = sub_manager.dialog_data.get("hwid_map")

    if not hwid_map:
        raise ValueError(f"Selected '{selected_short_hwid}' HWID, but 'hwid_map' is missing")

    full_hwid = next((d["hwid"] for d in hwid_map if d["short_hwid"] == selected_short_hwid), None)

    if not full_hwid:
        raise ValueError(f"Full HWID not found for '{selected_short_hwid}'")

    if not (user.current_subscription and user.current_subscription.device_limit):
        raise ValueError("User has no active subscription or device limit unlimited")

    devices = await remnawave_service.delete_device(user=user, hwid=full_hwid)
    logger.info(f"{log(user)} Deleted device '{full_hwid}'")

    if devices:
        return

    await sub_manager.switch_to(state=MainMenu.MAIN)


@inject
async def on_show_qr(
    callback: CallbackQuery,
    widget: Button,
    dialog_manager: DialogManager,
    referral_service: FromDishka[ReferralService],
    notification_service: FromDishka[NotificationService],
) -> None:
    user: UserDto = dialog_manager.middleware_data[USER_KEY]

    ref_link = await referral_service.get_ref_link(user.referral_code)
    ref_qr = qr_picture(ref_link)

    await notification_service.notify_user(
        user=user,
        payload=MessagePayload.not_deleted(
            i18n_key="",
            media=ref_qr,
            media_type=MediaType.PHOTO,
        ),
    )


@inject
async def on_connect_qr(
    callback: CallbackQuery,
    widget: Button,
    dialog_manager: DialogManager,
    config: FromDishka[AppConfig],
    notification_service: FromDishka[NotificationService],
) -> None:
    user: UserDto = dialog_manager.middleware_data[USER_KEY]
    subscription = user.current_subscription

    if not subscription or not subscription.url:
        return

    url = SubscriptionService.build_connect_url(subscription.url, config.website_url)
    await notification_service.notify_user(
        user=user,
        payload=MessagePayload.not_deleted(
            i18n_key="msg-menu-connect-qr",
            media=qr_picture(url),
            media_type=MediaType.PHOTO,
        ),
    )
    logger.info(f"{log(user)} Sent the connect QR code")


@inject
async def on_connect_give_link(
    callback: CallbackQuery,
    widget: Button,
    dialog_manager: DialogManager,
    notification_service: FromDishka[NotificationService],
) -> None:
    user: UserDto = dialog_manager.middleware_data[USER_KEY]
    subscription = user.current_subscription

    if not subscription or not subscription.url:
        return

    await notification_service.notify_user(
        user=user,
        payload=MessagePayload.not_deleted(
            i18n_key="msg-menu-connect-link",
            i18n_kwargs={"url": subscription.url},
        ),
    )
    logger.info(f"{log(user)} Sent subscription link")


@inject
async def on_withdraw_points(
    callback: CallbackQuery,
    widget: Button,
    dialog_manager: DialogManager,
    i18n: FromDishka[TranslatorRunner],
) -> None:
    await callback.answer(
        text=i18n.get("ntf-invite-withdraw-points-error"),
        show_alert=True,
    )


@inject
async def on_invite(
    callback: CallbackQuery,
    widget: Button,
    dialog_manager: DialogManager,
    billing: FromDishka[BillingClient],
) -> None:
    settings = await billing.get_settings()
    referral_settings = settings.Referral or {}
    is_referral_enable = bool(referral_settings.get("enable", False))
    if is_referral_enable:
        await dialog_manager.switch_to(state=MainMenu.INVITE)
    else:
        return


@inject
async def on_connect_open(
    callback: CallbackQuery,
    widget: Button,
    dialog_manager: DialogManager,
    widget_service: FromDishka[WidgetService],
) -> None:
    user: UserDto = dialog_manager.middleware_data[USER_KEY]
    subscription = user.current_subscription
    other_device = widget.widget_id == "connect_more"
    guide = widget.widget_id in ("connect_guide", "connect_second")
    opens_here = not other_device and not guide
    if widget_service.enabled and subscription and subscription.url and opens_here:
        try:
            await widget_service.send_connect(user, subscription)
            dialog_manager.show_mode = ShowMode.NO_UPDATE
            return
        except Exception:
            logger.opt(exception=True).warning(f"{log(user)} Connect card failed, opening the menu")
    dialog_manager.dialog_data["other_device"] = other_device
    dialog_manager.dialog_data["guide"] = guide
    await dialog_manager.switch_to(MainMenu.CONNECT)


@inject
async def on_subscription_open(
    callback: CallbackQuery,
    widget: Button,
    dialog_manager: DialogManager,
    widget_service: FromDishka[WidgetService],
) -> None:
    user: UserDto = dialog_manager.middleware_data[USER_KEY]
    if widget_service.enabled:
        try:
            if await widget_service.send_subscription(user):
                dialog_manager.show_mode = ShowMode.NO_UPDATE
                return
        except Exception:
            logger.opt(exception=True).warning(
                f"{log(user)} Subscription card failed, opening the menu"
            )
    await dialog_manager.start(Subscription.MAIN)


async def on_month_offer(
    callback: CallbackQuery, widget: Button, dialog_manager: DialogManager
) -> None:
    await dialog_manager.start(Subscription.MAIN, data={FROM_MENU_KEY: True, MONTH_OFFER_KEY: True})


async def on_menu_plans(
    callback: CallbackQuery, widget: Button, dialog_manager: DialogManager
) -> None:
    await dialog_manager.start(Subscription.MAIN, data={FROM_MENU_KEY: True, SHOW_PLANS_KEY: True})


async def on_menu_renew(
    callback: CallbackQuery, widget: Button, dialog_manager: DialogManager
) -> None:
    await dialog_manager.start(
        Subscription.MAIN, data={FROM_MENU_KEY: True, CHOOSE_PERIOD_KEY: True}
    )


async def _speak(dialog_manager: DialogManager, user_service: UserService, locale: Locale) -> None:
    user: UserDto = dialog_manager.middleware_data[USER_KEY]
    await user_service.set_language(user.telegram_id, locale)
    # A fresh update: the texts of this one are bound to the old language.
    await dialog_manager.bg().start(MainMenu.MAIN, mode=StartMode.RESET_STACK)


@inject
async def on_language(
    callback: CallbackQuery,
    widget: Any,
    dialog_manager: DialogManager,
    code: str,
    config: FromDishka[AppConfig],
    user_service: FromDishka[UserService],
) -> None:
    if code in config.locales:
        await _speak(dialog_manager, user_service, Locale(code))


@inject
async def on_other_language(
    callback: CallbackQuery,
    widget: Button,
    dialog_manager: DialogManager,
    config: FromDishka[AppConfig],
    user_service: FromDishka[UserService],
) -> None:
    user: UserDto = dialog_manager.middleware_data[USER_KEY]
    locale = other_language(user.language, callback.from_user.language_code, config.locales)
    if locale:
        await _speak(dialog_manager, user_service, locale)
