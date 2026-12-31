from aiogram.enums import ButtonStyle
from aiogram_dialog import Dialog, Window
from aiogram_dialog.widgets.input import MessageInput
from aiogram_dialog.widgets.kbd import (
    Button,
    CopyText,
    ListGroup,
    Row,
    Start,
    SwitchInlineQueryChosenChatButton,
    SwitchTo,
    Url,
)
from aiogram_dialog.widgets.style import Style
from aiogram_dialog.widgets.text import Format
from magic_filter import F

from src.bot.banner_card import Card
from src.bot.routers.dashboard.users.handlers import on_user_search
from src.bot.routers.subscription.handlers import on_buy_proxy
from src.bot.states import Help, MainMenu, Subscription
from src.bot.widgets import CardBanner, CardText, I18nFormat, IgnoreUpdate
from src.core.constants import MIDDLEWARE_DATA_KEY, PURCHASE_PREFIX, USER_KEY

from .getters import (
    connect_getter,
    devices_getter,
    info_getter,
    invite_about_getter,
    invite_getter,
    menu_getter,
    tg_proxy_getter,
)
from .handlers import (
    on_connect_give_link,
    on_connect_open,
    on_device_delete,
    on_get_trial,
    on_invite,
    on_menu_plans,
    on_menu_renew,
    on_month_offer,
    on_open_dashboard,
    on_show_qr,
    on_subscription_open,
    on_withdraw_points,
)

CONNECT_STYLE = Style(style=ButtonStyle.SUCCESS)
ACTION_STYLE = Style(style=ButtonStyle.PRIMARY)

menu = Window(
    CardBanner(),
    CardText(),
    I18nFormat("msg-main-menu"),
    Button(
        text=Format("{offer_label}"),
        id=f"{PURCHASE_PREFIX}offer",
        on_click=on_month_offer,
        style=ACTION_STYLE,
        when=F["offer_first"],
    ),
    Button(
        text=I18nFormat("btn-menu-trial"),
        id="trial",
        on_click=on_get_trial,
        style=ACTION_STYLE,
        when=F["trial_available"],
    ),
    Button(
        text=I18nFormat("btn-menu-connect"),
        id="connect",
        on_click=on_connect_open,
        style=ACTION_STYLE,
        when=F["connectable"] & ~F["offer_first"],
    ),
    Button(
        text=Format("{offer_label}"),
        id=f"{PURCHASE_PREFIX}offer_second",
        on_click=on_month_offer,
        when=F["offer_second"],
    ),
    Button(
        text=I18nFormat("btn-menu-renew"),
        id=f"{PURCHASE_PREFIX}menu_renew",
        on_click=on_menu_renew,
        style=ACTION_STYLE,
        when=F["renewable"] & ~F["connectable"],
    ),
    Row(
        Button(
            text=I18nFormat("btn-menu-renew"),
            id=f"{PURCHASE_PREFIX}menu_renew_active",
            on_click=on_menu_renew,
            when=F["renewable"] & F["connectable"],
        ),
        Button(
            text=Format("{plans_label}"),
            id=f"{PURCHASE_PREFIX}menu_plans",
            on_click=on_menu_plans,
        ),
        Button(
            text=I18nFormat("btn-menu-connect"),
            id="connect_second",
            on_click=on_connect_open,
            when=F["connectable"] & F["offer_first"],
        ),
    ),
    Row(
        SwitchTo(
            text=I18nFormat("btn-menu-devices"),
            id="devices",
            state=MainMenu.DEVICES,
            when=F["has_device_limit"],
        ),
        Url(
            text=I18nFormat("btn-menu-support"),
            id="support",
            url=Format("{support}"),
            when=~F["help_menu"],
        ),
        Start(
            text=I18nFormat("btn-menu-support"),
            id="help",
            state=Help.MAIN,
            when=F["help_menu"],
        ),
    ),
    Row(
        Button(
            text=I18nFormat("btn-menu-invite"),
            id="invite",
            on_click=on_invite,
            when=F["is_referral_enable"],
        ),
        SwitchInlineQueryChosenChatButton(
            text=I18nFormat("btn-menu-invite"),
            query=Format("{invite}"),
            allow_user_chats=True,
            allow_group_chats=True,
            allow_channel_chats=True,
            id="send",
            when=~F["is_referral_enable"],
        ),
        SwitchTo(
            text=I18nFormat("btn-menu-more"),
            id="info",
            state=MainMenu.INFO,
        ),
    ),
    Row(
        Button(
            text=I18nFormat("btn-menu-dashboard"),
            id="dashboard",
            on_click=on_open_dashboard,
            when=F[MIDDLEWARE_DATA_KEY][USER_KEY].is_privileged,
        ),
    ),
    MessageInput(func=on_user_search),
    IgnoreUpdate(),
    state=MainMenu.MAIN,
    getter=menu_getter,
)

devices = Window(
    CardBanner(Card("", "Устройства")),
    I18nFormat("msg-menu-devices"),
    Row(
        Button(
            text=I18nFormat("btn-menu-devices-empty"),
            id="devices_empty",
            when=F["devices_empty"],
        ),
    ),
    ListGroup(
        Row(
            CopyText(
                text=Format("{item[platform]} - {item[device_model]}"),
                copy_text=Format("{item[platform]} - {item[device_model]}"),
            ),
            Button(
                text=Format("❌"),
                id="delete",
                on_click=on_device_delete,
            ),
        ),
        id="devices_list",
        item_id_getter=lambda item: item["short_hwid"],
        items="devices",
    ),
    Row(
        SwitchTo(
            text=I18nFormat("btn-back"),
            id="back",
            state=MainMenu.MAIN,
        ),
    ),
    IgnoreUpdate(),
    state=MainMenu.DEVICES,
    getter=devices_getter,
)

invite = Window(
    CardBanner(Card("", "Друзьям")),
    I18nFormat("msg-menu-invite"),
    Row(
        SwitchTo(
            text=I18nFormat("btn-menu-invite-about"),
            id="about",
            state=MainMenu.INVITE_ABOUT,
        ),
    ),
    Row(
        CopyText(
            text=I18nFormat("btn-menu-invite-copy"),
            copy_text=Format("{referral_link}"),
        ),
    ),
    Row(
        Button(
            text=I18nFormat("btn-menu-invite-qr"),
            id="qr",
            on_click=on_show_qr,
        ),
        SwitchInlineQueryChosenChatButton(
            text=I18nFormat("btn-menu-invite-send"),
            query=Format("{invite}"),
            allow_user_chats=True,
            allow_group_chats=True,
            allow_channel_chats=True,
            id="send",
        ),
    ),
    Row(
        Button(
            text=I18nFormat("btn-menu-invite-withdraw-points"),
            id="withdraw_points",
            on_click=on_withdraw_points,
            when=~F["has_points"],
        ),
        Url(
            text=I18nFormat("btn-menu-invite-withdraw-points"),
            id="withdraw_points",
            url=Format("{withdraw}"),
            when=F["has_points"],
        ),
        when=F["is_points_reward"],
    ),
    Row(
        SwitchTo(
            text=I18nFormat("btn-back"),
            id="back",
            state=MainMenu.MAIN,
        ),
    ),
    IgnoreUpdate(),
    state=MainMenu.INVITE,
    getter=invite_getter,
)

invite_about = Window(
    CardBanner(Card("", "Друзьям")),
    I18nFormat("msg-menu-invite-about"),
    Row(
        SwitchTo(
            text=I18nFormat("btn-back"),
            id="back",
            state=MainMenu.INVITE,
        ),
    ),
    IgnoreUpdate(),
    state=MainMenu.INVITE_ABOUT,
    getter=invite_about_getter,
)

info = Window(
    CardBanner(Card("", "Ещё")),
    I18nFormat("msg-menu-info"),
    Row(
        Button(
            text=I18nFormat("btn-menu-subscription"),
            id=f"{PURCHASE_PREFIX}subscription",
            on_click=on_subscription_open,
        ),
    ),
    Row(
        SwitchTo(
            text=I18nFormat("btn-menu-tg-proxy"),
            id="tg_proxy",
            state=MainMenu.TG_PROXY,
            when=F["tg_proxy_available"],
        ),
    ),
    Row(
        Url(
            text=I18nFormat("btn-menu-ios-app"),
            id="ios_app",
            url=Format("{ios_app_url}"),
        ),
    ),
    Row(
        Url(
            text=I18nFormat("btn-menu-info-privacy"),
            id="privacy",
            url=Format("{privacy_url}"),
        ),
    ),
    Row(
        Url(
            text=I18nFormat("btn-menu-info-terms"),
            id="terms",
            url=Format("{terms_url}"),
        ),
    ),
    Row(
        SwitchTo(
            text=I18nFormat("btn-back"),
            id="back",
            state=MainMenu.MAIN,
        ),
    ),
    IgnoreUpdate(),
    state=MainMenu.INFO,
    getter=info_getter,
)

tg_proxy = Window(
    CardBanner(Card("Прокси для", "Telegram")),
    Format("{proxy_message}"),
    Url(
        text=I18nFormat("btn-proxy-free-connect"),
        url=Format("{free_url}"),
        id="proxy_free_connect",
        when=F["has_free"] & ~F["is_entitled"],
    ),
    Url(
        text=I18nFormat("btn-proxy-pro"),
        url=Format("{desktop_url}"),
        id="proxy_pro",
        style=CONNECT_STYLE,
        when=F["has_desktop"] & F["has_personal"],
    ),
    Url(
        text=I18nFormat("btn-proxy-stable"),
        url=Format("{desktop_url}"),
        id="proxy_stable",
        style=CONNECT_STYLE,
        when=F["has_desktop"] & ~F["has_personal"],
    ),
    Url(
        text=I18nFormat("btn-proxy-phone"),
        url=Format("{phone_url}"),
        id="proxy_phone",
        when=F["has_phone"],
    ),
    Url(
        text=I18nFormat("btn-proxy-free-backup"),
        url=Format("{free_url}"),
        id="proxy_free_backup",
        when=F["has_free"] & F["is_entitled"],
    ),
    Button(
        text=I18nFormat("btn-menu-proxy-buy"),
        id="proxy_buy",
        on_click=on_buy_proxy,
        style=ACTION_STYLE,
        when=F["can_buy_proxy"],
    ),
    Button(
        text=I18nFormat("btn-menu-proxy-renew"),
        id="proxy_renew",
        on_click=on_buy_proxy,
        style=ACTION_STYLE,
        when=F["can_renew_proxy"],
    ),
    ListGroup(
        Url(
            text=Format("{item[label]}"),
            url=Format("{item[url]}"),
            style=CONNECT_STYLE,
        ),
        id="proxy_fallback_list",
        item_id_getter=lambda item: item["id"],
        items="fallback_buttons",
        when=F["is_fallback"],
    ),
    Start(
        text=I18nFormat("btn-menu-proxy-plans"),
        id="proxy_plans",
        state=Subscription.MAIN,
        when=F["show_plans_offer"],
    ),
    SwitchTo(
        text=I18nFormat("btn-back"),
        id="back",
        state=MainMenu.INFO,
    ),
    IgnoreUpdate(),
    state=MainMenu.TG_PROXY,
    getter=tg_proxy_getter,
)

connect = Window(
    CardBanner(Card("", "Подключение")),
    I18nFormat("msg-menu-connect"),
    Row(
        Url(
            text=I18nFormat("btn-menu-connect-guide"),
            id="connect_guide",
            url=Format("{url}"),
        ),
    ),
    Row(
        Button(
            text=I18nFormat("btn-menu-connect-give-link"),
            id="connect_give_link",
            on_click=on_connect_give_link,
        ),
    ),
    Row(
        SwitchTo(
            text=I18nFormat("btn-back"),
            id="back",
            state=MainMenu.MAIN,
        ),
    ),
    IgnoreUpdate(),
    state=MainMenu.CONNECT,
    getter=connect_getter,
)

router = Dialog(
    menu,
    devices,
    invite,
    invite_about,
    info,
    tg_proxy,
    connect,
)
