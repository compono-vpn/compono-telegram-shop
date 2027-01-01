"""Buttons of the first screen and of «Ещё»."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.types import BufferedInputFile
from aiogram_dialog.widgets.kbd import Button, SwitchTo, Url

from src.bot.routers.menu.dialog import connect, info, menu
from src.bot.routers.menu.handlers import (
    on_connect_open,
    on_connect_qr,
    on_menu_plans,
    on_menu_renew,
    on_month_offer,
)
from src.bot.routers.subscription.handlers import (
    CHOOSE_PERIOD_KEY,
    FROM_MENU_KEY,
    MONTH_OFFER_KEY,
    SHOW_PLANS_KEY,
)
from src.bot.states import MainMenu, Subscription
from src.core.constants import PURCHASE_PREFIX, USER_KEY
from tests.conftest import (
    make_config,
    make_dialog_manager,
    make_subscription,
    make_user,
    unwrap_inject,
)


def _widgets(window):
    found = {}
    for widget in window.keyboard.buttons:
        for button in getattr(widget, "buttons", (widget,)):
            found[getattr(button, "widget_id", None)] = button
    return found


def test_every_way_to_buy_is_closed_together_with_purchases():
    buying = {on_month_offer, on_menu_plans, on_menu_renew}
    ids = [
        widget_id
        for widget_id, widget in _widgets(menu).items()
        if isinstance(widget, Button) and widget.on_click.callback in buying
    ]

    assert len(ids) == 6
    assert all(widget_id.startswith(PURCHASE_PREFIX) for widget_id in ids)


@pytest.mark.parametrize("widget_id", ["connect", "connect_more", "connect_guide", "connect_second"])
def test_connect_opens_the_card_or_the_submenu(widget_id):
    assert _widgets(menu)[widget_id].on_click.callback is on_connect_open


@pytest.mark.parametrize(
    ("handler", "key"),
    [
        (on_month_offer, MONTH_OFFER_KEY),
        (on_menu_plans, SHOW_PLANS_KEY),
        (on_menu_renew, CHOOSE_PERIOD_KEY),
    ],
)
async def test_buying_starts_the_checkout_from_the_menu(handler, key):
    manager = MagicMock(start=AsyncMock())

    await handler(MagicMock(), MagicMock(), manager)

    manager.start.assert_awaited_once_with(
        Subscription.MAIN, data={FROM_MENU_KEY: True, key: True}
    )


def test_more_keeps_what_left_the_first_screen():
    widgets = _widgets(info)

    assert {f"{PURCHASE_PREFIX}subscription", "tg_proxy", "ios_app", "privacy", "terms"} <= set(
        widgets
    )
    assert isinstance(widgets["ios_app"], Url)
    assert _widgets(menu)["info"].state == MainMenu.INFO


def test_connect_submenu_offers_a_guide_a_link_and_the_way_back():
    widgets = _widgets(connect)

    assert isinstance(widgets["connect_guide"], Url)
    assert isinstance(widgets["connect_give_link"], Button)
    assert isinstance(widgets["back"], SwitchTo) and widgets["back"].state == MainMenu.MAIN


@pytest.mark.parametrize(
    ("data", "shown"),
    [
        ({"guide": True, "renewable": True, "main": ""}, ["connect_guide"]),
        ({"guide": True, "renewable": True, "main": "renew"}, ["connect_second"]),
        ({"guide": True, "renewable": False, "main": "offer"}, ["connect_second"]),
        ({"guide": False, "renewable": True, "main": ""}, []),
    ],
)
def test_the_guide_never_makes_a_third_button_in_a_row(data, shown):
    widgets = _widgets(menu)

    assert [
        name
        for name in ("connect_guide", "connect_second")
        if widgets[name].is_(data, MagicMock())
    ] == shown


@pytest.mark.parametrize(
    ("other_device", "shown"),
    [
        (False, {"connect_guide", "connect_give_link", "back"}),
        (True, {"connect_qr", "connect_give_link", "connect_this_device", "back"}),
    ],
)
def test_another_device_gets_a_qr_code_not_a_link_to_open_here(other_device, shown):
    data = {"url": "https://componovpn.com/connect/FakeSubToken0001", "other_device": other_device}

    visible = {
        widget_id
        for widget_id, widget in _widgets(connect).items()
        if widget.is_(data, MagicMock())
    }

    assert visible == shown


async def test_the_qr_code_carries_the_connect_link():
    user = make_user(subscription=make_subscription())
    user.current_subscription.url = "https://getfastlink.online/connect/FakeSubToken0001"
    manager = make_dialog_manager()
    manager.middleware_data[USER_KEY] = user
    notifications = MagicMock(notify_user=AsyncMock())

    with patch("src.bot.routers.menu.handlers.qr_picture") as picture:
        picture.return_value = BufferedInputFile(b"", "qr.png")
        await unwrap_inject(on_connect_qr)(
            MagicMock(), MagicMock(), manager, make_config(), notifications
        )

    picture.assert_called_once_with("https://componovpn.com/connect/FakeSubToken0001")
    notifications.notify_user.assert_awaited_once()
