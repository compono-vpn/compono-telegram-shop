from typing import Any

from aiogram.enums import ButtonStyle
from aiogram.fsm.state import State
from aiogram_dialog import Dialog, StartMode, Window
from aiogram_dialog.widgets.kbd import Button, Row, Start, SwitchTo, Url
from aiogram_dialog.widgets.style import Style
from aiogram_dialog.widgets.text import Format
from magic_filter import F

from src.bot.states import Help, MainMenu, Subscription
from src.bot.widgets import Banner, I18nFormat, IgnoreUpdate
from src.bot.widgets.support import person_row
from src.core.enums import BannerName

from .getters import (
    HelpTopic,
    connect_getter,
    dedicated_ip_getter,
    link_getter,
    main_getter,
    paid_getter,
    pay_getter,
    website_getter,
)
from .handlers import TOPIC_STATES, on_solved, on_topic, topic_button_id


def _main_menu_row() -> Row:
    return Row(
        Start(
            text=I18nFormat("btn-main-menu"),
            id="main_menu",
            state=MainMenu.MAIN,
            mode=StartMode.RESET_STACK,
        ),
    )


def _topic_row(topic: HelpTopic) -> Row:
    return Row(
        Button(
            text=I18nFormat(f"btn-help-{topic}"),
            id=topic_button_id(topic),
            on_click=on_topic,
        ),
    )


def _topic_window(topic: HelpTopic, getter: Any) -> Window:
    state: State = TOPIC_STATES[topic]
    return Window(
        Banner(BannerName.MENU),
        I18nFormat(f"msg-help-{topic}"),
        Row(
            Url(
                text=I18nFormat("btn-help-guide"),
                id="guide",
                url=Format("{guide_url}"),
                style=Style(style=ButtonStyle.SUCCESS),
            ),
            when=F["show_guide"],
        ),
        Row(
            Start(text=I18nFormat("btn-help-plans"), id="plans", state=Subscription.MAIN),
            when=F["show_plans"],
        ),
        Row(
            Button(
                text=I18nFormat("btn-help-solved"),
                id="solved",
                on_click=on_solved,
                when=F["solvable"],
            ),
        ),
        person_row("person"),
        Row(SwitchTo(text=I18nFormat("btn-back"), id="back", state=Help.MAIN)),
        IgnoreUpdate(),
        state=state,
        getter=getter,
    )


main = Window(
    Banner(BannerName.MENU),
    I18nFormat("msg-help-main"),
    *(_topic_row(topic) for topic in HelpTopic),
    person_row("person"),
    _main_menu_row(),
    IgnoreUpdate(),
    state=Help.MAIN,
    getter=main_getter,
)

solved = Window(
    Banner(BannerName.MENU),
    I18nFormat("msg-help-solved"),
    person_row("person"),
    _main_menu_row(),
    IgnoreUpdate(),
    state=Help.SOLVED,
    getter=main_getter,
)

person = Window(
    Banner(BannerName.MENU),
    I18nFormat("msg-help-person"),
    Row(SwitchTo(text=I18nFormat("btn-back"), id="back", state=Help.MAIN)),
    _main_menu_row(),
    IgnoreUpdate(),
    state=Help.PERSON,
)

router = Dialog(
    main,
    _topic_window(HelpTopic.CONNECT, connect_getter),
    _topic_window(HelpTopic.PAID, paid_getter),
    _topic_window(HelpTopic.PAY, pay_getter),
    _topic_window(HelpTopic.LINK, link_getter),
    _topic_window(HelpTopic.WEBSITE, website_getter),
    _topic_window(HelpTopic.DEDICATED_IP, dedicated_ip_getter),
    solved,
    person,
)
