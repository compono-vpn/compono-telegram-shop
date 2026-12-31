"""What the bot says about the paid days when the customer changes the plan."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from src.bot.menu_card import subscription_card
from src.bot.plan_terms import change_note, current_end, plan_queue, queue_note
from src.bot.routers.subscription import getters
from src.core.enums import PurchaseType
from src.core.i18n.texts import _hub, speaking
from src.infrastructure.billing.models import BillingPlanTerms
from tests.conftest import make_config, make_subscription, make_user, unwrap_inject

NOW = datetime(2026, 12, 31, 9, tzinfo=timezone.utc)
START = {"plan_id": 1, "plan_name": "⚡️ Старт", "ends_at": "2027-01-30T09:00:00Z"}
ULTRA = {"plan_id": 4, "plan_name": "🚀 Ультра", "ends_at": "2027-02-09T09:00:00Z"}
START_AFTER = {**START, "ends_at": "2027-03-11T09:00:00Z"}
UP = {"by_price": True, "now": [START], "after": [ULTRA]}
DOWN = {"by_price": True, "now": [ULTRA], "after": [ULTRA, START_AFTER]}


@pytest.fixture(autouse=True)
def _now(monkeypatch):
    monkeypatch.setattr("src.bot.plan_terms.datetime_now", lambda: NOW)


def _billing(answer) -> AsyncMock:
    billing = AsyncMock()
    if isinstance(answer, Exception):
        billing.get_plan_terms.side_effect = answer
    else:
        billing.get_plan_terms.return_value = BillingPlanTerms.model_validate(answer)
    return billing


def _customer(**subscription):
    return make_user(subscription=make_subscription(**subscription))


async def _note(answer, plan_id: int, user=None, purchase_type=PurchaseType.CHANGE) -> str:
    return await change_note(_billing(answer), user or _customer(), purchase_type, plan_id, 30)


async def test_a_dearer_plan_starts_at_once():
    assert await _note(UP, 4) == (
        "«Ультра» включится сразу после оплаты и будет работать до 9 февраля. "
        "Оставшиеся дни «Старт» пересчитаем по цене тарифов."
    )


async def test_a_cheaper_plan_waits_for_the_current_one():
    assert await _note(DOWN, 1) == (
        "«Ультра» работает до 9 февраля, как и оплачено. Потом включится «Старт», до 11 марта."
    )


async def test_a_date_far_away_has_its_year():
    far = {**ULTRA, "ends_at": "2028-01-24T09:00:00Z"}
    assert "до 24 января 2028 года." in await _note({**UP, "after": [far]}, 4)


async def test_with_the_rule_off_the_text_stays():
    note = await _note({"by_price": False, "now": [START], "after": [ULTRA]}, 4)
    assert note == "Новый тариф включится сразу после оплаты. Оставшиеся дни сохранятся."


@pytest.mark.parametrize("answer", [RuntimeError("down"), {"by_price": True, "now": None}])
async def test_without_an_answer_nothing_is_promised(answer):
    assert await _note(answer, 4) == ""


async def test_a_renewal_needs_no_note():
    billing = _billing(UP)
    assert await change_note(billing, _customer(), PurchaseType.RENEW, 1, 30) == ""
    billing.get_plan_terms.assert_not_awaited()


async def test_every_waiting_plan_is_named():
    pro = {"plan_id": 2, "plan_name": "Про", "ends_at": "2027-02-20T09:00:00Z"}
    note = await _note({**DOWN, "now": [ULTRA, pro], "after": [ULTRA, pro, START_AFTER]}, 1)
    assert note == (
        "«Ультра» работает до 9 февраля, как и оплачено. "
        "Потом включится «Про», до 20 февраля. Потом включится «Старт», до 11 марта."
    )


async def test_the_first_screen_shows_the_end_of_the_current_plan():
    user = _customer()
    queue = await plan_queue(_billing({**DOWN, "now": DOWN["after"]}), user)
    assert queue_note(queue).startswith("«Ультра» работает до 9 февраля")

    subscription = user.current_subscription
    subscription.expire_at = datetime.now(timezone.utc) + timedelta(days=70)
    card = subscription_card(subscription, None, True, current_end(queue))
    assert "9 февраля" in card.label


@pytest.mark.parametrize(
    "answer", [UP, RuntimeError("down"), {**DOWN, "now": DOWN["after"], "by_price": False}]
)
async def test_nothing_waits(answer):
    queue = await plan_queue(_billing(answer), _customer())
    assert (queue_note(queue), current_end(queue)) == ("", None)


async def test_no_answer_differs_from_nothing_waiting():
    assert await plan_queue(_billing(RuntimeError("down")), _customer()) is None


@pytest.mark.parametrize("language", ["en", "uk", "uz", "kk"])
async def test_every_language_names_both_plans_and_dates(language):
    with speaking(language):
        up, down = await _note(UP, 4), await _note(DOWN, 1)
    assert "9" in up and up.count("tart") + up.count("тарт") >= 1
    assert "9" in down and "11" in down


@pytest.mark.parametrize(
    ("answer", "text"),
    [
        ({**DOWN, "now": DOWN["after"]}, "«Ультра» работает до 9 февраля, как и оплачено. "),
        ({"by_price": True, "now": [ULTRA]}, "Готово, теперь у вас тариф «"),
        (RuntimeError("down"), "Оплачено"),
    ],
)
async def test_after_paying_only_a_running_plan_is_called_yours(monkeypatch, answer, text):
    user = _customer()
    subscription = user.current_subscription
    monkeypatch.setattr(getters, "_await_billing_subscription", AsyncMock(return_value=object()))
    monkeypatch.setattr(getters, "billing_subscription_to_dto", lambda _: subscription)

    result = await unwrap_inject(getters.success_payment_getter)(
        dialog_manager=SimpleNamespace(start_data={"purchase_type": PurchaseType.CHANGE}),
        config=make_config(),
        user=user,
        billing=_billing(answer),
    )

    shown = _hub().get_translator_by_locale("ru").get("msg-subscription-success", **result)
    assert shown.strip().startswith(text)
