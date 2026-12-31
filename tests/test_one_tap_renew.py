from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram_dialog import ShowMode, StartMode

from src.bot.keyboards import get_price_notice_keyboard, get_server_notice_keyboard
from src.bot.routers.extra.goto import on_goto
from src.bot.routers.subscription import handlers
from src.bot.routers.subscription.handlers import (
    CHOOSE_PERIOD_KEY,
    FROM_MENU_KEY,
    MONTH_OFFER_KEY,
    ONE_TAP_RENEW_KEY,
    SHOW_PLANS_KEY,
    on_subscription_start,
)
from src.bot.states import Subscription
from src.core.constants import GOTO_PREFIX, PURCHASE_PREFIX, USER_KEY
from src.core.enums import PurchaseType
from src.infrastructure.billing.models import BillingPlan, BillingPlanDuration
from src.models.dto import PlanDto
from tests.conftest import (
    make_dialog_manager,
    make_experiment_service,
    make_subscription,
    make_user,
    recorded_price,
    unwrap_inject,
)


def _billing_plan(plan_id: int = 2, days: list[int] | None = None) -> BillingPlan:
    return BillingPlan(
        ID=plan_id,
        Name="🚀 Про",
        Type="BOTH",
        TrafficLimit=300,
        DeviceLimit=6,
        TrafficLimitStrategy="MONTH",
        InternalSquads=[],
        Durations=[
            BillingPlanDuration(ID=i, PlanID=plan_id, Days=d)
            for i, d in enumerate(days or [30, 90], 1)
        ],
    )


def _goto_setup(purchase_type: PurchaseType):
    user = make_user()
    callback = MagicMock()
    callback.data = f"{GOTO_PREFIX}{PURCHASE_PREFIX}{purchase_type}"
    callback.answer = AsyncMock()
    bg = MagicMock()
    bg.start = AsyncMock()
    dm = MagicMock()
    dm.bg.return_value = bg
    return callback, dm, bg, user


class TestGotoRenew:
    async def test_renew_starts_subscription_dialog_with_one_tap_flag(self):
        callback, dm, bg, user = _goto_setup(PurchaseType.RENEW)

        await on_goto(callback, dm, user)

        bg.start.assert_awaited_once_with(
            state=Subscription.MAIN,
            data={ONE_TAP_RENEW_KEY: True},
            mode=StartMode.RESET_STACK,
            show_mode=ShowMode.DELETE_AND_SEND,
        )

    async def test_price_notice_button_asks_for_the_period(self):
        callback, dm, bg, user = _goto_setup(PurchaseType.RENEW)
        callback.data = get_price_notice_keyboard().inline_keyboard[0][0].callback_data

        await on_goto(callback, dm, user)

        assert bg.start.await_args.kwargs["data"] == {CHOOSE_PERIOD_KEY: True}

    async def test_server_notice_button_asks_for_the_plans(self):
        callback, dm, bg, user = _goto_setup(PurchaseType.RENEW)
        callback.data = get_server_notice_keyboard().inline_keyboard[0][0].callback_data

        await on_goto(callback, dm, user)

        assert bg.start.await_args.kwargs["data"] == {SHOW_PLANS_KEY: True}

    async def test_new_purchase_opens_subscription_menu_without_flag(self):
        callback, dm, bg, user = _goto_setup(PurchaseType.NEW)

        await on_goto(callback, dm, user)

        assert bg.start.await_args.kwargs.get("data") is None


def _start_setup(plans: list[BillingPlan], with_subscription: bool = True):
    user = make_user(subscription=make_subscription() if with_subscription else None)
    dm = make_dialog_manager()
    dm.middleware_data[USER_KEY] = user
    dm.switch_to = AsyncMock()
    billing = AsyncMock()
    billing.get_available_plans.return_value = plans
    ntf = AsyncMock()
    exp = make_experiment_service()
    channel = AsyncMock()
    redis_client = AsyncMock()
    return dm, billing, ntf, exp, channel, redis_client


class TestFromTheMenu:
    async def _start(self, key, subscription=None, plans=None, gateways=("SBP",)):
        dm, billing, ntf, exp, channel, redis_client = _start_setup(
            [_billing_plan(2)] if plans is None else plans
        )
        dm.middleware_data[USER_KEY] = make_user(subscription=subscription)
        self.ntf = ntf
        with (
            patch.object(handlers, "_select_duration", AsyncMock()) as select,
            patch.object(handlers, "bot_gateways", lambda _: list(gateways)),
        ):
            await unwrap_inject(on_subscription_start)(
                {FROM_MENU_KEY: True, key: True}, dm, billing, exp, channel, ntf, redis_client
            )
        return dm, select

    async def test_the_month_offer_goes_straight_to_the_payment_methods(self):
        dm, select = await self._start(MONTH_OFFER_KEY, make_subscription(is_trial=True))

        assert select.await_args.args[1] == 30
        assert dm.dialog_data["purchase_type"] == PurchaseType.NEW
        assert dm.dialog_data["plandto"]["id"] == 2

    async def test_an_old_offer_button_never_sells_a_second_plan_as_a_first_one(self):
        dm, select = await self._start(MONTH_OFFER_KEY, make_subscription())

        select.assert_not_awaited()
        assert dm.dialog_data["purchase_type"] == PurchaseType.CHANGE
        dm.switch_to.assert_awaited_once_with(state=Subscription.PLANS)

    @pytest.mark.parametrize("key", [MONTH_OFFER_KEY, SHOW_PLANS_KEY])
    async def test_without_plans_the_customer_is_told(self, key):
        dm, select = await self._start(key, plans=[])

        select.assert_not_awaited()
        dm.switch_to.assert_not_awaited()
        payload = self.ntf.notify_user.await_args.kwargs["payload"]
        assert payload.i18n_key == "ntf-subscription-plans-not-available"

    async def test_without_payment_methods_the_customer_is_told(self):
        dm, _ = await self._start(SHOW_PLANS_KEY, gateways=())

        dm.switch_to.assert_not_awaited()
        payload = self.ntf.notify_user.await_args.kwargs["payload"]
        assert payload.i18n_key == "ntf-subscription-gateways-not-available"

    async def test_plans_sell_a_first_purchase_or_a_change(self):
        for subscription, expected in (
            (None, PurchaseType.NEW),
            (make_subscription(is_trial=True), PurchaseType.NEW),
            (make_subscription(), PurchaseType.CHANGE),
        ):
            dm, _ = await self._start(SHOW_PLANS_KEY, subscription)

            assert dm.dialog_data["purchase_type"] == expected
            assert dm.dialog_data[FROM_MENU_KEY] is True
            dm.switch_to.assert_awaited_once_with(state=Subscription.PLANS)

    async def test_renew_asks_for_the_period_of_the_current_plan(self):
        dm, _ = await self._start(CHOOSE_PERIOD_KEY, make_subscription())

        assert dm.dialog_data["purchase_type"] == PurchaseType.RENEW
        dm.switch_to.assert_awaited_once_with(state=Subscription.DURATION)


class TestOnSubscriptionStart:
    async def test_renew_goes_straight_to_checkout_for_current_plan_and_duration(self):
        dm, billing, ntf, exp, channel, redis_client = _start_setup(
            [_billing_plan(1), _billing_plan(2)]
        )
        raw_fn = unwrap_inject(on_subscription_start)

        with patch.object(handlers, "_select_duration", new=AsyncMock()) as select:
            await raw_fn({ONE_TAP_RENEW_KEY: True}, dm, billing, exp, channel, ntf, redis_client)

        select.assert_awaited_once()
        assert select.await_args.args[1] == 30
        assert dm.dialog_data["purchase_type"] == PurchaseType.RENEW
        assert dm.dialog_data["only_single_plan"] is True
        assert handlers.DialogDataAdapter(dm).load(PlanDto).id == 2
        dm.switch_to.assert_not_awaited()

    async def test_renew_shows_durations_when_current_duration_is_gone(self):
        dm, billing, ntf, exp, channel, redis_client = _start_setup([_billing_plan(2, [90, 365])])
        raw_fn = unwrap_inject(on_subscription_start)

        with patch.object(handlers, "_select_duration", new=AsyncMock()) as select:
            await raw_fn({ONE_TAP_RENEW_KEY: True}, dm, billing, exp, channel, ntf, redis_client)

        select.assert_not_awaited()
        dm.switch_to.assert_awaited_once_with(state=Subscription.DURATION)

    async def test_choosing_a_period_shows_the_list_even_when_the_same_one_exists(self):
        dm, billing, ntf, exp, channel, redis_client = _start_setup([_billing_plan(2)])
        raw_fn = unwrap_inject(on_subscription_start)

        with patch.object(handlers, "_select_duration", new=AsyncMock()) as select:
            await raw_fn({CHOOSE_PERIOD_KEY: True}, dm, billing, exp, channel, ntf, redis_client)

        select.assert_not_awaited()
        dm.switch_to.assert_awaited_once_with(state=Subscription.DURATION)
        assert dm.dialog_data["purchase_type"] == PurchaseType.RENEW

    async def test_a_plan_changed_since_the_purchase_can_still_be_renewed(self):
        changed = _billing_plan(2)
        changed.InternalSquads = ["6f1c1f4e-3c1b-4b52-9a55-0f1f2c3d4e5f"]
        dm, billing, ntf, exp, channel, redis_client = _start_setup([changed])
        raw_fn = unwrap_inject(on_subscription_start)

        await raw_fn({CHOOSE_PERIOD_KEY: True}, dm, billing, exp, channel, ntf, redis_client)

        dm.switch_to.assert_awaited_once_with(state=Subscription.DURATION)
        ntf.notify_user.assert_not_awaited()

    async def test_renew_without_matching_plan_stays_on_menu_and_says_why(self):
        dm, billing, ntf, exp, channel, redis_client = _start_setup([_billing_plan(7)])
        raw_fn = unwrap_inject(on_subscription_start)

        await raw_fn({ONE_TAP_RENEW_KEY: True}, dm, billing, exp, channel, ntf, redis_client)

        dm.switch_to.assert_not_awaited()
        payload = ntf.notify_user.call_args.kwargs["payload"]
        assert payload.i18n_key == "ntf-subscription-renew-plan-unavailable"

    async def test_show_plans_opens_the_plans_as_a_change(self):
        dm, billing, ntf, exp, channel, redis_client = _start_setup([_billing_plan(2)])
        raw_fn = unwrap_inject(on_subscription_start)

        with patch.object(handlers, "bot_gateways", lambda _: ["SBP"]):
            await raw_fn({SHOW_PLANS_KEY: True}, dm, billing, exp, channel, ntf, redis_client)

        dm.switch_to.assert_awaited_once_with(state=Subscription.PLANS)
        assert dm.dialog_data["purchase_type"] == PurchaseType.CHANGE

    async def test_plain_start_leaves_menu_untouched(self):
        dm, billing, ntf, exp, channel, redis_client = _start_setup([_billing_plan(2)])
        raw_fn = unwrap_inject(on_subscription_start)

        await raw_fn(None, dm, billing, exp, channel, ntf, redis_client)

        billing.get_available_plans.assert_not_awaited()
        dm.switch_to.assert_not_awaited()

    async def test_renew_without_subscription_leaves_menu_untouched(self):
        dm, billing, ntf, exp, channel, redis_client = _start_setup(
            [_billing_plan(2)], with_subscription=False
        )
        raw_fn = unwrap_inject(on_subscription_start)

        await raw_fn({ONE_TAP_RENEW_KEY: True}, dm, billing, exp, channel, ntf, redis_client)

        billing.get_available_plans.assert_not_awaited()
        dm.switch_to.assert_not_awaited()

    async def test_renew_reaches_the_duration_step_through_the_real_container(self):
        dm, billing, ntf, exp, channel, redis_client = _start_setup([_billing_plan(2)])
        billing.list_active_gateways.return_value = []
        billing.calculate_price.return_value = recorded_price().Pricing
        deps = {
            "BillingClient": billing,
            "ExperimentService": exp,
            "ChannelIncentiveService": channel,
            "NotificationService": ntf,
            "Redis": redis_client,
        }
        container = MagicMock()
        container.get = AsyncMock(side_effect=lambda t, **kwargs: deps[t.__name__])
        dm.middleware_data["dishka_container"] = container

        with patch.object(handlers, "display_currency", new=AsyncMock(return_value="RUB")):
            await on_subscription_start({ONE_TAP_RENEW_KEY: True}, dm)

        payload = ntf.notify_user.call_args.kwargs["payload"]
        assert payload.i18n_key == "ntf-subscription-gateways-not-available"
