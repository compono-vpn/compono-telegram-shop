"""Menu buttons send the widget cards only when widgets are enabled, and fall back to the old screens."""

from unittest.mock import AsyncMock, MagicMock

from src.bot.routers.menu.handlers import on_connect_open, on_subscription_open
from src.bot.states import MainMenu, Subscription
from src.core.constants import USER_KEY
from tests.conftest import make_dialog_manager, make_subscription, make_user, unwrap_inject


def _dm(user):
    dm = make_dialog_manager()
    dm.middleware_data[USER_KEY] = user
    dm.switch_to = AsyncMock()
    dm.start = AsyncMock()
    return dm


def _widgets(enabled, fail=False):
    svc = MagicMock()
    svc.enabled = enabled
    svc.send_connect = AsyncMock(side_effect=RuntimeError("telegram") if fail else None)
    svc.send_subscription = AsyncMock(return_value=object())
    return svc


async def test_connect_sends_the_card_when_widgets_are_on():
    dm, svc = _dm(make_user(subscription=make_subscription())), _widgets(True)
    await unwrap_inject(on_connect_open)(MagicMock(), MagicMock(), dm, svc)
    svc.send_connect.assert_awaited_once()
    dm.switch_to.assert_not_awaited()


async def test_connect_opens_the_submenu_when_widgets_are_off_or_fail():
    for svc in (_widgets(False), _widgets(True, fail=True)):
        dm = _dm(make_user(subscription=make_subscription()))
        await unwrap_inject(on_connect_open)(MagicMock(), MagicMock(), dm, svc)
        dm.switch_to.assert_awaited_once_with(MainMenu.CONNECT)


async def test_only_the_another_device_button_opens_the_screen_for_another_device():
    for widget_id in ("connect", "connect_guide", "connect_more"):
        dm = _dm(make_user(subscription=make_subscription()))
        button = MagicMock(widget_id=widget_id)
        await unwrap_inject(on_connect_open)(MagicMock(), button, dm, _widgets(False))
        assert dm.dialog_data["other_device"] is (widget_id == "connect_more")
        assert dm.dialog_data["guide"] is (widget_id == "connect_guide")


async def test_another_device_and_the_guide_never_get_the_card_that_opens_here():
    for widget_id in ("connect_more", "connect_guide", "connect_second"):
        dm, svc = _dm(make_user(subscription=make_subscription())), _widgets(True)
        await unwrap_inject(on_connect_open)(
            MagicMock(), MagicMock(widget_id=widget_id), dm, svc
        )
        svc.send_connect.assert_not_awaited()
        dm.switch_to.assert_awaited_once_with(MainMenu.CONNECT)


async def test_subscription_sends_a_card_or_opens_the_dialog():
    dm, svc = _dm(make_user()), _widgets(True)
    await unwrap_inject(on_subscription_open)(MagicMock(), MagicMock(), dm, svc)
    svc.send_subscription.assert_awaited_once()
    dm.start.assert_not_awaited()

    dm, svc = _dm(make_user()), _widgets(False)
    await unwrap_inject(on_subscription_open)(MagicMock(), MagicMock(), dm, svc)
    dm.start.assert_awaited_once_with(Subscription.MAIN)
    svc.send_subscription.assert_not_awaited()
