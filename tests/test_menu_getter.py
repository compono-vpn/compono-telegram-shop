"""First screen: which banner, which main button and which plan each customer sees."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fluentogram import TranslatorHub
from fluentogram.storage import FileStorage

from src.bot.banner_card import Card
from src.bot.plan_screen import format_date
from src.bot.routers.menu.getters import connect_getter as _connect_getter
from src.bot.routers.menu.getters import info_getter as _info_getter
from src.bot.routers.menu.getters import menu_getter as _menu_getter
from src.core.enums import SubscriptionStatus
from src.core.exceptions import MenuRenderingError
from src.core.utils.time import datetime_now
from src.infrastructure.billing.models import (
    BillingPlan,
    BillingPlanDuration,
    BillingPlanPrice,
    BillingPlanTerms,
    BillingPriceDetails,
)
from tests.conftest import (
    make_billing_client,
    make_config,
    make_dialog_manager,
    make_experiment_service,
    make_referral_service,
    make_subscription,
    make_user,
    unwrap_inject,
)

menu_getter = unwrap_inject(_menu_getter)
connect_getter = unwrap_inject(_connect_getter)
info_getter = unwrap_inject(_info_getter)


def _i18n():
    hub = TranslatorHub(
        {"ru": ("ru",)},
        root_locale="ru",
        storage=FileStorage(path=Path("assets/translations") / "{locale}"),
    )
    return hub.get_translator_by_locale("ru")


def _remnawave(used_bytes=0):
    remnawave = AsyncMock()
    remnawave.is_beta_tester.return_value = False
    remnawave.get_user.return_value = SimpleNamespace(
        user_traffic=SimpleNamespace(
            used_traffic_bytes=used_bytes, lifetime_used_traffic_bytes=used_bytes
        )
    )
    return remnawave


def _no_channel():
    channel = AsyncMock()
    channel.discount_context.return_value = None
    return channel


def _start_plan():
    return BillingPlan(
        ID=1,
        Name="⚡️ Старт",
        Type="BOTH",
        Availability="ALL",
        IsActive=True,
        TrafficLimit=100,
        DeviceLimit=2,
        Durations=[
            BillingPlanDuration(
                ID=10,
                Days=30,
                Prices=[
                    BillingPlanPrice(Currency="RUB", Price="119"),
                    BillingPlanPrice(Currency="XTR", Price="119"),
                ],
            )
        ],
    )


def _trial_plan():
    return BillingPlan(
        ID=4,
        Name="Пробный",
        Type="BOTH",
        Availability="TRIAL",
        IsActive=True,
        TrafficLimit=5,
        DeviceLimit=1,
        Durations=[BillingPlanDuration(ID=40, Days=2)],
    )


def _billing(price="119", discount=0, **kwargs):
    billing = make_billing_client(**kwargs)
    billing.get_available_plans.return_value = [_start_plan()]
    billing.get_default_currency.return_value = "RUB"
    billing.list_user_reminders.return_value = []
    billing.calculate_price.return_value = BillingPriceDetails(
        original_amount="119", discount_percent=discount, final_amount=price
    )
    return billing


async def call_menu_getter(user=None, billing=None, remnawave=None, config=None):
    return await menu_getter(
        dialog_manager=make_dialog_manager(),
        config=config or make_config(),
        user=user or make_user(),
        i18n=_i18n(),
        billing=billing or _billing(),
        referral_service=make_referral_service(),
        experiment_service=make_experiment_service(),
        channel_incentive_service=_no_channel(),
        remnawave_service=remnawave or _remnawave(),
    )


async def call_info_getter(user=None, billing=None, config=None, remnawave=None):
    return await info_getter(
        app_config=config or make_config(),
        user=user or make_user(),
        billing=billing or make_billing_client(),
        remnawave_service=remnawave or _remnawave(),
    )


def _sub(status=SubscriptionStatus.ACTIVE, left=timedelta(days=24, hours=3), **kwargs):
    kwargs = {"plan_name": "⚡️ Старт", "traffic_limit": 100, "device_limit": 2, **kwargs}
    subscription = make_subscription(plan_id=1, **kwargs)
    subscription.status = status
    subscription.expire_at = datetime_now() + left
    return make_user(subscription=subscription)


pytestmark = pytest.mark.rubles


class TestNewUser:
    async def test_sees_the_trial_terms_and_the_cheapest_price(self):
        data = await call_menu_getter(billing=_billing(trial_plan=_trial_plan(), has_used_trial=False))

        assert data["card"] == Card("Попробуйте VPN", "2 дня", "бесплатно, 5 ГБ, 1 устройство")
        assert data["plans_label"] == "Тарифы от 119 ₽"
        assert data["main"] == "trial"

    async def test_without_a_trial_sees_the_month_offer(self):
        data = await call_menu_getter()

        assert data["card"] == Card("VPN на месяц", "119 ₽", "100 ГБ, 2 устройства")
        assert data["offer_label"] == "Купить за 119 ₽"
        assert data["plans_label"] == "Другие тарифы"
        assert data["main"] == "offer"

    async def test_a_personal_discount_is_named(self):
        data = await call_menu_getter(billing=_billing(price="83", discount=30))

        assert data["card"] == Card(
            "VPN на месяц, скидка 30%", "83 ₽", "100 ГБ, 2 устройства"
        )
        assert data["offer_label"] == "Купить за 83 ₽"

    async def test_no_price_still_opens_the_plans(self):
        billing = _billing()
        billing.calculate_price.side_effect = RuntimeError("billing down")

        data = await call_menu_getter(billing=billing)

        assert data["card"].big == "Тарифы"
        assert data["main"] == ""


class TestTrial:
    async def test_a_working_trial_sees_the_price_first(self):
        user = _sub(is_trial=True, left=timedelta(days=1, hours=5))

        data = await call_menu_getter(user, remnawave=_remnawave(used_bytes=4096))

        assert data["card"] == Card("Пробный период", "Ещё 1 день", "Понравилось? Месяц за 119 ₽")
        assert data["main"] == "offer"
        assert data["offer_label"] == "Купить месяц за 119 ₽"
        assert data["guide"] and not data["connect_more"]

    async def test_a_trial_not_connected_yet_connects_first_and_still_sees_the_price(self):
        data = await call_menu_getter(_sub(is_trial=True, left=timedelta(days=1, hours=5)))

        assert data["main"] == "connect"
        assert data["offer_label"] == "Купить месяц за 119 ₽"
        assert data["card"].sub == "Нажмите «Подключить VPN»"
        assert not data["guide"]

    async def test_the_last_hours_are_counted_in_hours(self):
        data = await call_menu_getter(_sub(is_trial=True, left=timedelta(hours=5, minutes=30)))

        assert data["card"].big == "Ещё 5 часов"

    @pytest.mark.parametrize(
        ("status", "left", "label"),
        [
            (SubscriptionStatus.EXPIRED, timedelta(days=-1), "Пробный период закончился"),
            (SubscriptionStatus.LIMITED, timedelta(days=1), "Пробный трафик закончился"),
        ],
    )
    async def test_an_ended_trial_sees_only_the_offer(self, status, left, label):
        data = await call_menu_getter(_sub(status, left, is_trial=True))

        assert data["card"] == Card(label, "119 ₽", "за месяц, 100 ГБ, 2 устройства")
        assert data["main"] == "offer"
        assert not data["guide"] and not data["renewable"]


class TestPaid:
    async def test_active_sees_the_days_left(self):
        billing = _billing()

        data = await call_menu_getter(_sub(), billing, _remnawave(used_bytes=4096))

        until = format_date(datetime_now() + timedelta(days=24, hours=3))
        assert data["card"] == Card(
            f"«Старт» оплачен до {until}", "Ещё 24 дня", "100 ГБ в месяц, 2 устройства"
        )
        assert data["main"] == ""
        assert data["renewable"] and data["plans_label"] == "Сменить тариф"
        billing.calculate_price.assert_not_awaited()

    async def test_paid_but_never_connected_connects_first(self):
        data = await call_menu_getter(_sub())

        assert data["main"] == "connect"
        assert data["card"].sub == "Нажмите «Подключить VPN»"

    async def test_the_last_days_put_renewing_first(self):
        data = await call_menu_getter(
            _sub(left=timedelta(days=2, hours=3)), remnawave=_remnawave(used_bytes=4096)
        )

        assert data["main"] == "renew"
        assert data["card"] == Card("Подписка закончится через", "2 дня", "Продлите, дни не сгорят")

    async def test_expired_renews(self):
        data = await call_menu_getter(_sub(SubscriptionStatus.EXPIRED, timedelta(days=-1)))

        assert data["card"].big == "Закончилась"
        assert data["main"] == "renew"

    async def test_out_of_traffic_says_when_it_returns(self):
        data = await call_menu_getter(_sub(SubscriptionStatus.LIMITED))

        assert data["card"] == Card("Трафик закончился", "0 ГБ", "осталось из 100 ГБ в месяц")
        assert data["reset_time"]
        assert data["main"] == "change" and not data["renewable"]

    @pytest.mark.parametrize("is_trial", [True, False])
    async def test_disabled_is_sent_to_support_not_to_checkout(self, is_trial):
        data = await call_menu_getter(_sub(SubscriptionStatus.DISABLED, is_trial=is_trial))

        assert data["card"].sub == "Напишите в поддержку"
        assert data["main"] == ""

    async def test_without_an_end_date_there_is_nothing_to_renew(self):
        user = _sub()
        user.current_subscription.expire_at = datetime_now().replace(year=2099)

        data = await call_menu_getter(user)

        assert data["card"].big == "Бессрочный"
        assert not data["renewable"]


async def test_a_billing_failure_is_reported_as_a_menu_error():
    billing = _billing()
    billing.get_settings.side_effect = RuntimeError("down")

    with pytest.raises(MenuRenderingError):
        await call_menu_getter(billing=billing)


async def test_connect_getter_builds_the_link_only_with_a_subscription():
    manager = make_dialog_manager()

    assert await connect_getter(manager, make_config(), make_user()) == {"url": ""}
    data = await connect_getter(manager, make_config(), _sub())
    assert data["url"] == "https://componovpn.com/connect/abc123"


async def test_the_guide_lives_on_the_website_never_on_the_mirror_host():
    user = _sub()
    user.current_subscription.url = "https://getfastlink.online/connect/FakeSubToken0001"

    data = await connect_getter(make_dialog_manager(), make_config(), user)

    assert data["url"] == "https://componovpn.com/connect/FakeSubToken0001"


async def test_a_proxy_lookup_failure_only_hides_the_proxy_button():
    billing = make_billing_client(tg_proxies_error=TimeoutError("billing timeout"))

    data = await call_info_getter(user=_sub(), billing=billing)

    assert data["tg_proxy_available"] is False
    assert data["user_name"] == "Anton"


async def test_more_screen_names_a_beta_tester():
    remnawave = _remnawave()
    remnawave.is_beta_tester.return_value = True

    assert (await call_info_getter(user=_sub(), remnawave=remnawave))["is_beta_tester"] == 1


async def test_more_screen_has_the_profile_and_the_app_link():
    config = make_config()
    config.website_url = "https://stage.componovpn.com/"

    data = await call_info_getter(config=config)

    assert data["ios_app_url"] == "https://stage.componovpn.com/ios?utm_source=bot&utm_medium=menu"
    text = _i18n().get("msg-menu-info", **data)
    assert data["user_id"] in text and "Anton" in text


async def test_the_banner_ends_with_the_current_plan_when_another_one_waits():
    billing = _billing()
    billing.get_plan_terms.return_value = BillingPlanTerms.model_validate(
        {
            "by_price": True,
            "now": [
                {"plan_id": 4, "plan_name": "Ультра", "ends_at": "2030-02-09T09:00:00Z"},
                {"plan_id": 1, "plan_name": "Старт", "ends_at": "2030-03-11T09:00:00Z"},
            ],
        }
    )

    result = await call_menu_getter(user=make_user(subscription=make_subscription()), billing=billing)

    assert "9 февраля" in result["card"].label
