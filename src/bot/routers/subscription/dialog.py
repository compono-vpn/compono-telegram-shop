from aiogram.enums import ButtonStyle
from aiogram_dialog import Dialog, StartMode, Window
from aiogram_dialog.widgets.input import MessageInput
from aiogram_dialog.widgets.kbd import (
    Button,
    Cancel,
    Column,
    Group,
    Row,
    Select,
    Start,
    SwitchTo,
    Url,
    WebApp,
)
from aiogram_dialog.widgets.style import Style, StyleCase
from aiogram_dialog.widgets.text import Format
from magic_filter import F

from src.bot.keyboards import back_main_menu_button, connect_buttons
from src.bot.states import MainMenu, Subscription
from src.bot.widgets import Banner, I18nFormat, IgnoreUpdate
from src.core.constants import PURCHASE_PREFIX
from src.core.enums import BannerName, PaymentGatewayType, PurchaseType
from src.services.bot_payments import RUBLE_SUPPORT_URL

from .getters import (
    confirm_getter,
    crypto_asset_getter,
    duration_getter,
    getter_connect,
    payment_method_getter,
    plans_getter,
    promocode_success_getter,
    proxy_confirm_getter,
    proxy_success_getter,
    subscription_getter,
    success_payment_getter,
)
from .handlers import (
    on_crypto_asset_select,
    on_dedicated_ip,
    on_duration_select,
    on_get_subscription,
    on_payment_method_select,
    on_plan_select,
    on_promocode_input,
    on_subscription_plans,
    on_subscription_start,
    on_trial_monthly_upgrade,
)

subscription = Window(
    Banner(BannerName.SUBSCRIPTION),
    I18nFormat("msg-subscription-main"),
    I18nFormat("msg-trial-monthly-offer", F["monthly_trial_offer"]),
    Row(
        Button(
            text=I18nFormat("btn-trial-monthly-upgrade"),
            id="trial_monthly_upgrade",
            on_click=on_trial_monthly_upgrade,
            when=F["monthly_trial_offer"],
        ),
    ),
    Row(
        Button(
            text=I18nFormat("btn-subscription-new"),
            id=f"{PURCHASE_PREFIX}{PurchaseType.NEW}",
            on_click=on_subscription_plans,
            when=~F["has_active_subscription"],
        ),
        Button(
            text=I18nFormat("btn-subscription-renew"),
            id=f"{PURCHASE_PREFIX}{PurchaseType.RENEW}",
            on_click=on_subscription_plans,
            when=F["has_active_subscription"] & F["is_not_unlimited"],
        ),
        Button(
            text=I18nFormat("btn-subscription-change"),
            id=f"{PURCHASE_PREFIX}{PurchaseType.CHANGE}",
            on_click=on_subscription_plans,
            when=F["has_active_subscription"],
        ),
    ),
    Row(
        Button(
            text=I18nFormat("btn-subscription-dedicated-ip"),
            id="dedicated_ip",
            on_click=on_dedicated_ip,
            when=F["is_ultra"],
        ),
    ),
    Row(
        SwitchTo(
            text=I18nFormat("btn-subscription-promocode"),
            id=f"{PURCHASE_PREFIX}promocode",
            state=Subscription.PROMOCODE,
        ),
    ),
    *back_main_menu_button,
    IgnoreUpdate(),
    state=Subscription.MAIN,
    getter=subscription_getter,
)

# Colour per plan comes from the getter (src/bot/plan_screen.py plan_style): every plan button is
# coloured, only the navigation row («Назад», «Главное меню») keeps the default style.
PLAN_BUTTON_STYLES = StyleCase(
    styles={
        ButtonStyle.SUCCESS.value: Style(style=ButtonStyle.SUCCESS),
        ButtonStyle.PRIMARY.value: Style(style=ButtonStyle.PRIMARY),
        ButtonStyle.DANGER.value: Style(style=ButtonStyle.DANGER),
        ...: Style(style=ButtonStyle.SUCCESS),
    },
    selector=F["item"]["style"],
)
DURATION_BUTTON_STYLES = StyleCase(
    styles={
        ButtonStyle.SUCCESS.value: Style(style=ButtonStyle.SUCCESS),
        ButtonStyle.PRIMARY.value: Style(style=ButtonStyle.PRIMARY),
        ButtonStyle.DANGER.value: Style(style=ButtonStyle.DANGER),
        ...: Style(style=ButtonStyle.SUCCESS),
    },
    selector=F["data"]["style"],
)


def _nav_row(back_state: Subscription, back_id: str, back_when=None) -> Row:
    return Row(
        SwitchTo(
            text=I18nFormat("btn-back"),
            id=back_id,
            state=back_state,
            when=back_when,
        ),
        Start(
            text=I18nFormat("btn-main-menu"),
            id="back_main_menu",
            state=MainMenu.MAIN,
            mode=StartMode.RESET_STACK,
        ),
    )


plans = Window(
    Banner(BannerName.SUBSCRIPTION),
    Format("{plans_text}"),
    Column(
        Select(
            text=Format("{item[label]}"),
            id=f"{PURCHASE_PREFIX}select_plan",
            item_id_getter=lambda item: item["id"],
            items="plans",
            type_factory=int,
            on_click=on_plan_select,
            style=PLAN_BUTTON_STYLES,
        ),
    ),
    _nav_row(Subscription.MAIN, f"{PURCHASE_PREFIX}back"),
    IgnoreUpdate(),
    state=Subscription.PLANS,
    getter=plans_getter,
)

duration = Window(
    Banner(BannerName.SUBSCRIPTION),
    Format("{duration_text}"),
    Column(
        Select(
            text=Format("{item[label]}"),
            id=f"{PURCHASE_PREFIX}select_duration",
            item_id_getter=lambda item: item["days"],
            items="durations",
            type_factory=int,
            on_click=on_duration_select,
            style=DURATION_BUTTON_STYLES,
        ),
    ),
    _nav_row(Subscription.PLANS, f"{PURCHASE_PREFIX}back_plans", ~F["only_single_plan"]),
    IgnoreUpdate(),
    state=Subscription.DURATION,
    getter=duration_getter,
)

payment_method = Window(
    Banner(BannerName.SUBSCRIPTION),
    I18nFormat("msg-subscription-payment-method"),
    Column(
        Select(
            text=I18nFormat(
                "btn-subscription-payment-method",
                gateway_type=F["item"]["gateway_type"],
                price=F["item"]["price"],
                currency=F["item"]["currency"],
                has_discount=F["item"]["has_discount"],
            ),
            id=f"{PURCHASE_PREFIX}select_payment_method",
            item_id_getter=lambda item: item["gateway_type"],
            items="payment_methods",
            type_factory=PaymentGatewayType,
            on_click=on_payment_method_select,
        ),
    ),
    Row(
        Url(
            text=I18nFormat("btn-ruble-support"),
            url=Format(RUBLE_SUPPORT_URL),
            id=f"{PURCHASE_PREFIX}ruble_support_method",
            when=F["stars_only"],
        ),
    ),
    Row(
        SwitchTo(
            text=I18nFormat("btn-subscription-back-duration"),
            id=f"{PURCHASE_PREFIX}back",
            state=Subscription.DURATION,
            when=~F["only_single_duration"],
        ),
    ),
    *back_main_menu_button,
    IgnoreUpdate(),
    state=Subscription.PAYMENT_METHOD,
    getter=payment_method_getter,
)

crypto_asset = Window(
    Banner(BannerName.SUBSCRIPTION),
    I18nFormat("msg-subscription-crypto-asset"),
    Group(
        Select(
            text=Format("{item[label]}"),
            id=f"{PURCHASE_PREFIX}select_crypto_asset",
            item_id_getter=lambda item: item["id"],
            items="crypto_assets",
            type_factory=str,
            on_click=on_crypto_asset_select,
        ),
        width=2,
    ),
    Row(
        SwitchTo(
            text=I18nFormat("btn-subscription-back-payment-method"),
            id=f"{PURCHASE_PREFIX}back_crypto",
            state=Subscription.PAYMENT_METHOD,
        ),
    ),
    *back_main_menu_button,
    IgnoreUpdate(),
    state=Subscription.CRYPTO_ASSET,
    getter=crypto_asset_getter,
)

confirm = Window(
    Banner(BannerName.SUBSCRIPTION),
    I18nFormat("msg-subscription-confirm"),
    Row(
        WebApp(
            text=I18nFormat("btn-subscription-pay"),
            url=Format("{url}"),
            id=f"{PURCHASE_PREFIX}pay_webapp",
            when=F["url"] & F["is_webapp"],
        ),
        Url(
            text=I18nFormat("btn-subscription-pay"),
            url=Format("{url}"),
            when=F["url"] & ~F["is_webapp"],
        ),
        Button(
            text=I18nFormat("btn-subscription-get"),
            id=f"{PURCHASE_PREFIX}get",
            on_click=on_get_subscription,
            when=F["is_free"],
        ),
    ),
    Row(
        Url(
            text=I18nFormat("btn-ruble-support"),
            url=Format(RUBLE_SUPPORT_URL),
            id=f"{PURCHASE_PREFIX}ruble_support_confirm",
            when=F["show_ruble_note"],
        ),
    ),
    Row(
        SwitchTo(
            text=I18nFormat("btn-subscription-back-crypto-asset"),
            id=f"{PURCHASE_PREFIX}back_crypto_asset",
            state=Subscription.CRYPTO_ASSET,
            when=F["can_change_crypto_asset"] & ~F["is_free"],
        ),
        SwitchTo(
            text=I18nFormat("btn-subscription-back-payment-method"),
            id=f"{PURCHASE_PREFIX}back_payment_method",
            state=Subscription.PAYMENT_METHOD,
            when=~F["only_single_gateway"] & ~F["is_free"] & ~F["can_change_crypto_asset"],
        ),
        SwitchTo(
            text=I18nFormat("btn-subscription-back-duration"),
            id=f"{PURCHASE_PREFIX}back_duration",
            state=Subscription.DURATION,
            when=F["only_single_gateway"] & ~F["only_single_duration"] | F["is_free"],
        ),
    ),
    *back_main_menu_button,
    IgnoreUpdate(),
    state=Subscription.CONFIRM,
    getter=confirm_getter,
)

success_payment = Window(
    Banner(BannerName.SUBSCRIPTION),
    I18nFormat("msg-subscription-success"),
    Row(
        *connect_buttons,
    ),
    *back_main_menu_button,
    IgnoreUpdate(),
    state=Subscription.SUCCESS,
    getter=success_payment_getter,
)

success_trial = Window(
    Banner(BannerName.SUBSCRIPTION),
    I18nFormat("msg-subscription-trial"),
    Row(
        *connect_buttons,
    ),
    Row(
        Button(
            text=I18nFormat("btn-trial-buy"),
            id=f"{PURCHASE_PREFIX}{PurchaseType.NEW}",
            on_click=on_subscription_plans,
        ),
    ),
    *back_main_menu_button,
    IgnoreUpdate(),
    state=Subscription.TRIAL,
    getter=getter_connect,
)

failed = Window(
    Banner(BannerName.SUBSCRIPTION),
    I18nFormat("msg-subscription-failed"),
    *back_main_menu_button,
    IgnoreUpdate(),
    state=Subscription.FAILED,
)

PROXY_CONNECT_STYLE = Style(style=ButtonStyle.SUCCESS)
PROXY_PAY_STYLE = Style(style=ButtonStyle.PRIMARY)

proxy_confirm = Window(
    Banner(BannerName.SUBSCRIPTION),
    I18nFormat("msg-proxy-confirm"),
    Url(
        text=I18nFormat("btn-proxy-pay"),
        url=Format("{url}"),
        id=f"{PURCHASE_PREFIX}proxy_pay",
        style=PROXY_PAY_STYLE,
    ),
    Url(
        text=I18nFormat("btn-ruble-support"),
        url=Format(RUBLE_SUPPORT_URL),
        id=f"{PURCHASE_PREFIX}ruble_support_proxy",
        when=F["stars_only"],
    ),
    Cancel(
        text=I18nFormat("btn-back"),
        id=f"{PURCHASE_PREFIX}proxy_back",
    ),
    IgnoreUpdate(),
    state=Subscription.PROXY_CONFIRM,
    getter=proxy_confirm_getter,
)

proxy_success = Window(
    Banner(BannerName.SUBSCRIPTION),
    Format("{proxy_message}"),
    Url(
        text=I18nFormat("btn-proxy-pro"),
        url=Format("{desktop_url}"),
        id="proxy_success_pro",
        style=PROXY_CONNECT_STYLE,
        when=F["has_desktop"] & F["has_personal"],
    ),
    Url(
        text=I18nFormat("btn-proxy-stable"),
        url=Format("{desktop_url}"),
        id="proxy_success_stable",
        style=PROXY_CONNECT_STYLE,
        when=F["has_desktop"] & ~F["has_personal"],
    ),
    Url(
        text=I18nFormat("btn-proxy-phone"),
        url=Format("{phone_url}"),
        id="proxy_success_phone",
        when=F["has_phone"],
    ),
    Start(
        text=I18nFormat("btn-proxy-to-menu"),
        id="proxy_success_menu",
        state=MainMenu.MAIN,
        mode=StartMode.RESET_STACK,
    ),
    IgnoreUpdate(),
    state=Subscription.PROXY_SUCCESS,
    getter=proxy_success_getter,
)

promocode = Window(
    Banner(BannerName.PROMOCODE),
    I18nFormat("msg-subscription-promocode"),
    MessageInput(func=on_promocode_input),
    Row(
        SwitchTo(
            text=I18nFormat("btn-back"),
            id=f"{PURCHASE_PREFIX}back_promocode",
            state=Subscription.MAIN,
        ),
    ),
    *back_main_menu_button,
    IgnoreUpdate(),
    state=Subscription.PROMOCODE,
)

promocode_success = Window(
    Banner(BannerName.SUBSCRIPTION),
    I18nFormat("msg-subscription-promocode-success"),
    Row(
        *connect_buttons,
        when=F["has_subscription"],
    ),
    *back_main_menu_button,
    IgnoreUpdate(),
    state=Subscription.PROMOCODE_SUCCESS,
    getter=promocode_success_getter,
)

router = Dialog(
    subscription,
    promocode,
    promocode_success,
    plans,
    duration,
    payment_method,
    crypto_asset,
    confirm,
    success_payment,
    success_trial,
    failed,
    proxy_confirm,
    proxy_success,
    on_start=on_subscription_start,
)
