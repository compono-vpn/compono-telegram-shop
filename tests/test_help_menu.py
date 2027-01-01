from __future__ import annotations

import re
from datetime import timedelta
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from urllib.parse import parse_qs, urlparse

import pytest
from aiogram_dialog import ShowMode, StartMode
from aiogram_dialog.widgets.kbd import Url
from fluentogram import TranslatorHub
from fluentogram.storage import FileStorage

from src.bot.routers.extra.commands import on_help_command
from src.bot.routers.help import getters
from src.bot.routers.help.dialog import router
from src.bot.routers.help.getters import HelpTopic
from src.bot.routers.help.handlers import TOPIC_STATES, on_solved, on_topic, topic_button_id
from src.bot.routers.menu.dialog import menu
from src.bot.states import Help
from src.core.config import AppConfig
from src.core.constants import CONFIG_KEY, CONTAINER_KEY, USER_KEY
from src.core.enums import SubscriptionStatus
from src.core.metrics import HELP_TOPICS_TOTAL
from src.core.utils.time import datetime_now
from src.infrastructure.billing.models import BillingPlanSnapshot, BillingTransaction
from src.services.help_checks import (
    PaymentState,
    PlanState,
    ServersState,
    check_payment,
    check_servers,
    payment_state,
    plan_state,
)
from src.services.remnawave import RemnawaveService
from tests.conftest import (
    make_config,
    make_dialog_manager,
    make_subscription,
    make_user,
    unwrap_inject,
)
from tests.test_menu_getter import call_menu_getter

# One clock for the payments below and for the code under test. They are made when pytest reads this
# file, and on a slow build server the tests run more than five minutes later: a payment of this
# minute was then no longer fresh, and the tests failed.
NOW = datetime_now()

PAID = make_subscription()
TRIAL = make_subscription(plan_id=9, is_trial=True)
EXPIRED = make_subscription(active=False)
LIMITED = make_subscription().model_copy(update={"status": SubscriptionStatus.LIMITED})
ENDS_SOON = make_subscription().model_copy(update={"expire_at": NOW + timedelta(days=3)})
DISABLED = make_subscription().model_copy(update={"status": SubscriptionStatus.DISABLED})
FAKE_TOKEN = "abc123"

GETTERS = {
    HelpTopic.CONNECT: getters.connect_getter,
    HelpTopic.PAID: getters.paid_getter,
    HelpTopic.PAY: getters.pay_getter,
    HelpTopic.LINK: getters.link_getter,
    HelpTopic.WEBSITE: getters.website_getter,
    HelpTopic.DEDICATED_IP: getters.dedicated_ip_getter,
}


@pytest.fixture(autouse=True)
def _one_clock(monkeypatch):
    monkeypatch.setattr("src.services.help_checks.datetime_now", lambda: NOW)


def tx(
    status="COMPLETED", age_days=1, duration=30, plan_id=2, plan_type="BOTH", is_test=False, gateway="PLATEGA", updated_days=None
):
    return BillingTransaction(
        Status=status,
        IsTest=is_test,
        GatewayType=gateway,
        Plan=BillingPlanSnapshot(id=plan_id, type=plan_type, duration=duration),
        CreatedAt=NOW - timedelta(days=age_days),
        UpdatedAt=None if updated_days is None else NOW - timedelta(days=updated_days),
    )


@lru_cache
def translator():
    hub = TranslatorHub(
        {"ru": ("ru",)},
        root_locale="ru",
        storage=FileStorage(path=Path("assets/translations") / "{locale}"),
    )
    return hub.get_translator_by_locale("ru")


def manager(user=None, state=Help.MAIN):
    dm = make_dialog_manager()
    container = MagicMock()
    container.get = AsyncMock(return_value=translator())
    dm.middleware_data = {
        CONFIG_KEY: make_config(),
        CONTAINER_KEY: container,
        USER_KEY: user or make_user(),
    }
    dm.current_context = MagicMock(return_value=SimpleNamespace(state=state, widget_data={}))
    dm.switch_to = AsyncMock()
    dm.start = AsyncMock()
    return dm


def window(state):
    return router.windows[state]


async def topic_data(topic, user, transactions=(), countries=None):
    billing = AsyncMock()
    if transactions is None:
        billing.list_transactions.side_effect = RuntimeError("billing down")
    else:
        billing.list_transactions.return_value = list(transactions)
    remnawave = AsyncMock()
    remnawave.get_nodes_by_country.return_value = {"FI": [True], "SE": [True]} if countries is None else countries
    kwargs = {"dialog_manager": manager(user), "config": make_config(), "user": user, "i18n": translator()}
    if topic == HelpTopic.CONNECT:
        kwargs["remnawave_service"] = remnawave
    if topic in (HelpTopic.CONNECT, HelpTopic.PAID, HelpTopic.PAY, HelpTopic.LINK):
        kwargs["billing"] = billing
    data = await unwrap_inject(GETTERS[topic])(**kwargs)
    assert {c[0] for c in billing.method_calls} <= {"list_transactions"}
    assert {c[0] for c in remnawave.method_calls} <= {"get_nodes_by_country"}
    return data


async def render(topic, user, **kwargs):
    data = await topic_data(topic, user, **kwargs)
    win = window(TOPIC_STATES[topic])
    dm = manager(user, TOPIC_STATES[topic])
    text = await win.text.render_text(data, dm)
    shown = {}
    for row in win.keyboard.buttons:
        if not row.is_(data, dm):
            continue
        for widget in row.buttons:
            if widget.is_(data, dm):
                shown[widget.widget_id] = (
                    await widget.url.render_text(data, dm) if isinstance(widget, Url) else widget
                )
    return text, shown


def person_text(shown):
    url = urlparse(shown["person"])
    assert url.path == "/compono_support"
    return parse_qs(url.query)["text"][0]


@pytest.mark.parametrize(
    ("subscription", "expected"),
    [
        (None, PlanState.NONE),
        (PAID, PlanState.ACTIVE),
        (TRIAL, PlanState.TRIAL),
        (EXPIRED, PlanState.EXPIRED),
        (LIMITED, PlanState.LIMITED),
        (DISABLED, PlanState.DISABLED),
    ],
)
def test_plan_state(subscription, expected):
    assert plan_state(subscription) == expected


@pytest.mark.parametrize(
    ("transactions", "subscription", "expected"),
    [
        ([], PAID, PaymentState.NONE),
        ([tx()], PAID, PaymentState.APPLIED),
        ([tx()], LIMITED, PaymentState.APPLIED),
        ([tx()], TRIAL, PaymentState.NOT_APPLIED),
        ([tx()], None, PaymentState.NOT_APPLIED),
        ([tx()], EXPIRED, PaymentState.NOT_APPLIED),
        ([tx(duration=-1, age_days=400)], None, PaymentState.NOT_APPLIED),
        ([tx(age_days=40)], EXPIRED, PaymentState.ENDED),
        ([tx(age_days=0)], None, PaymentState.ACTIVATING),
        ([tx()], ENDS_SOON, PaymentState.NOT_APPLIED),
        ([tx(age_days=31), tx(age_days=50)], EXPIRED, PaymentState.NOT_APPLIED),
        ([tx(age_days=31), tx(age_days=90)], EXPIRED, PaymentState.ENDED),
        ([tx("PENDING", 0), tx()], TRIAL, PaymentState.NOT_APPLIED),
        ([tx(gateway="MANUAL_GRANT")], None, PaymentState.NONE),
        ([tx(plan_type="PROXY")], None, PaymentState.NONE),
        ([tx(is_test=True)], None, PaymentState.NONE),
        ([tx("PENDING", 0), tx()], PAID, PaymentState.PENDING),
        ([tx(age_days=5), tx("CANCELED")], PAID, PaymentState.FAILED),
        ([tx(age_days=5), tx("CANCELED")], TRIAL, PaymentState.NOT_APPLIED),
        ([tx("REFUNDED"), tx(age_days=40)], EXPIRED, PaymentState.REFUNDED),
        ([tx("REFUNDED"), tx(age_days=5)], EXPIRED, PaymentState.NOT_APPLIED),
        ([tx(), tx("REFUNDED", 26, updated_days=0)], ENDS_SOON, PaymentState.APPLIED),
        ([tx(age_days=10), tx("REFUNDED", 35, updated_days=20)], EXPIRED, PaymentState.NOT_APPLIED),
        ([tx(age_days=10), tx("REFUNDED", 35, updated_days=2)], EXPIRED, PaymentState.ENDED),
        ([tx("CANCELED"), tx("REFUNDED", 2)], EXPIRED, PaymentState.FAILED),
    ],
)
def test_payment_state(transactions, subscription, expected):
    assert payment_state(transactions, subscription) == expected


async def test_failed_checks_are_unknown_not_an_error():
    billing = AsyncMock()
    billing.list_transactions.side_effect = RuntimeError("billing down")
    remnawave = AsyncMock()
    remnawave.get_nodes_by_country.side_effect = RuntimeError("panel down")
    assert await check_payment(billing, 1, None) == PaymentState.UNKNOWN
    assert (await check_servers(remnawave)).state == ServersState.UNKNOWN


async def test_countries_up_skips_disabled_and_canary_nodes():
    def node(code, up=True, disabled=False, name="exit"):
        return SimpleNamespace(country_code=code, is_connected=up, is_disabled=disabled, name=name)

    service = MagicMock()
    service.redis_client = AsyncMock()
    service.redis_client.get.return_value = None
    service.remnawave.nodes.get_all_nodes = AsyncMock(
        return_value=SimpleNamespace(
            root=[
                node("FI"),
                node("LT"),
                node("LT", up=False),
                node("DE", up=False, disabled=True),
                node("NL", up=False, name="NL-Hysteria-Canary"),
            ]
        )
    )
    assert await RemnawaveService.get_nodes_by_country(service) == {"FI": [True], "LT": [True, False]}


@pytest.mark.parametrize("topic", list(HelpTopic))
@pytest.mark.parametrize("subscription", [None, PAID, TRIAL, EXPIRED, LIMITED, DISABLED])
@pytest.mark.parametrize(
    "transactions", [(), (tx(),), (tx("PENDING", 0),), (tx("CANCELED"),), (tx("REFUNDED"),)]
)
async def test_every_screen_renders_and_offers_a_person(topic, subscription, transactions):
    user = make_user(subscription=subscription)
    text, shown = await render(topic, user, transactions=transactions)
    asked = person_text(shown)
    for value in (text, asked):
        assert not re.search(r"\{|\}|\$|!empty!|None|help-|msg-", value)
    assert FAKE_TOKEN not in asked
    assert re.match(r"<b>[^<]+</b>\n\n\S", text)
    assert "back" in shown


async def test_main_and_solved_screens_offer_a_person():
    data = await unwrap_inject(getters.main_getter)(
        dialog_manager=manager(), config=make_config(), i18n=translator()
    )
    for state in (Help.MAIN, Help.SOLVED):
        ids = [w.widget_id for row in window(state).keyboard.buttons for w in row.buttons]
        assert "person" in ids
    assert data["person_url"].startswith("https://t.me/compono_support?text=")


async def test_connect_names_the_country_that_is_down():
    text, shown = await render(
        HelpTopic.CONNECT, make_user(subscription=PAID), countries={"FI": [False], "SE": [True]}
    )
    assert "Финляндия" in text and "Швеция" not in text
    assert "Попробуйте по порядку" in text
    assert "Финляндия" in person_text(shown)


async def test_connect_gives_no_steps_when_every_server_is_down():
    text, _ = await render(HelpTopic.CONNECT, make_user(subscription=PAID), countries={"FI": [False], "SE": [False]})
    assert "сбой на наших серверах" in text
    assert "Попробуйте по порядку" not in text


async def test_connect_offers_plans_only_when_a_plan_would_help():
    for subscription, plans in ((PAID, False), (None, True), (EXPIRED, True), (DISABLED, False)):
        _, shown = await render(HelpTopic.CONNECT, make_user(subscription=subscription))
        assert ("plans" in shown) is plans
        assert ("guide" in shown) is (subscription is PAID)
        assert "guide" not in shown or "/guide/" in shown["guide"]


@pytest.mark.parametrize("topic", [HelpTopic.CONNECT, HelpTopic.PAID, HelpTopic.PAY, HelpTopic.LINK])
@pytest.mark.parametrize("subscription", [None, EXPIRED])
@pytest.mark.parametrize(
    ("transactions", "to_person"),
    [
        ([tx()], True),
        ([tx(), tx("PENDING", 0)], True),
        ([tx(), tx("CANCELED", 0)], True),
        ([tx(age_days=0)], False),
        ([tx("PENDING", 0)], False),
        (None, True),
    ],
)
async def test_nobody_who_may_have_paid_is_asked_to_pay_again(
    topic, subscription, transactions, to_person
):
    text, shown = await render(topic, make_user(subscription=subscription), transactions=transactions)
    assert re.search("не платите второй раз|[Пп]латить ещё раз не нужно", text)
    assert not re.search("[Вв]ыберите тариф|[Пп]родлите", text)
    assert not {"plans", "guide"} & shown.keys()
    assert ("solved" in shown) is not to_person
    assert "Последняя оплата" in person_text(shown)


@pytest.mark.parametrize("transactions", [(), (tx("CANCELED"),), (tx("PENDING", 0),), (tx(),)])
async def test_paid_screen_always_tells_an_active_customer_the_plan_works(transactions):
    text, _ = await render(HelpTopic.PAID, make_user(subscription=PAID), transactions=transactions)
    assert "работает до" in text and "оплаты не видно" not in text


async def test_used_up_traffic_is_named_on_every_plan_screen():
    for topic in (HelpTopic.CONNECT, HelpTopic.PAID, HelpTopic.LINK):
        text, _ = await render(topic, make_user(subscription=LIMITED), transactions=[tx()])
        assert "трафик по тарифу закончился" in text


async def test_one_node_down_in_every_country_is_not_a_full_outage():
    remnawave = AsyncMock()
    remnawave.get_nodes_by_country.return_value = {"FI": [True, False], "SE": [True, False]}
    check = await check_servers(remnawave)
    assert (check.state, check.down) == (ServersState.DEGRADED, ())


@pytest.mark.parametrize("enabled", [False, True])
async def test_the_setting_reaches_the_main_menu(enabled):
    config = make_config()
    config.help_menu_enabled = enabled
    assert (await call_menu_getter(config=config))["help_menu"] is enabled


async def test_link_shows_the_customers_own_link_only_while_it_works():
    text, _ = await render(HelpTopic.LINK, make_user(subscription=PAID))
    assert PAID.url in text
    text, shown = await render(HelpTopic.LINK, make_user(subscription=EXPIRED))
    assert "http" not in text and "guide" not in shown


@pytest.mark.parametrize("topic", list(HelpTopic))
async def test_topics_are_counted(topic):
    def count(result):
        return HELP_TOPICS_TOTAL.labels(topic=topic.value, result=result)._value.get()

    opened, solved = count("opened"), count("solved")
    dm = manager()
    await on_topic(MagicMock(), SimpleNamespace(widget_id=topic_button_id(topic)), dm)
    dm.switch_to.assert_awaited_once_with(TOPIC_STATES[topic])

    dm = manager(state=TOPIC_STATES[topic])
    await on_solved(MagicMock(), MagicMock(), dm)
    dm.switch_to.assert_awaited_once_with(Help.SOLVED)
    assert (count("opened"), count("solved")) == (opened + 1, solved + 1)


def test_help_menu_is_off_by_default():
    assert AppConfig.model_fields["help_menu_enabled"].default is False


@pytest.mark.parametrize("enabled", [False, True])
def test_main_menu_has_one_help_button(enabled):
    widgets = {w.widget_id: w for row in menu.keyboard.buttons for w in getattr(row, "buttons", [])}
    data, dm = {"help_menu": enabled}, manager()
    assert widgets["help"].is_(data, dm) is enabled
    assert widgets["support"].is_(data, dm) is not enabled


@pytest.mark.parametrize("enabled", [False, True])
async def test_help_command(enabled):
    config = make_config()
    config.help_menu_enabled = enabled
    dm, notifications = manager(), AsyncMock()
    await unwrap_inject(on_help_command)(
        MagicMock(), make_user(), dm, config, translator(), notifications
    )
    if enabled:
        dm.start.assert_awaited_once_with(
            state=Help.MAIN, mode=StartMode.RESET_STACK, show_mode=ShowMode.DELETE_AND_SEND
        )
        notifications.notify_user.assert_not_awaited()
    else:
        dm.start.assert_not_awaited()
        notifications.notify_user.assert_awaited_once()


def test_help_texts_promise_no_refund_and_name_no_payment_method():
    texts = Path("assets/translations/ru/help.ftl").read_text(encoding="utf-8")
    texts = texts.replace("support@componovpn.com", "")
    assert not re.search(r"₽|СБП|[Кк]артой|крипт|componovpn\.com|верн[уё]м деньги", texts)


@pytest.mark.parametrize("topic", [HelpTopic.CONNECT, HelpTopic.LINK])
async def test_an_unpaid_invoice_does_not_hide_that_the_plan_ended(topic):
    text, _ = await render(
        topic, make_user(subscription=EXPIRED), transactions=[tx(age_days=60), tx("PENDING", 0)]
    )
    assert "Ваша подписка закончилась" in text and "не платите второй раз" in text
