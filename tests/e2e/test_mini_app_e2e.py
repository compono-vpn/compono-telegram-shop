"""The mini app's API against the fake Telegram and the fake billing."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from typing import Any, AsyncIterator
from urllib.parse import urlencode

import pytest
import pytest_asyncio
from aiohttp import ClientSession

pytest.importorskip("tgmock")

from .harness import BOT_TOKEN, DEV_ID, ShopE2E, redis_server_binary  # noqa: E402
from .test_crypto_e2e import PLAIDLY_ROW  # noqa: E402
from .test_stars_only_e2e import PROD_ROWS, _pre_checkout  # noqa: E402

if not os.environ.get("SHOP_E2E") or not redis_server_binary():
    pytest.skip("set SHOP_E2E=1 (needs redis-server)", allow_module_level=True)

NEW, TRIAL, PAID, STRANGER, LATER = (840000001 + i for i in range(5))

pytestmark = pytest.mark.asyncio(loop_scope="module")


def init_data(uid: int, age: int = 0, token: str = BOT_TOKEN) -> str:
    fields = {
        "auth_date": str(int(time.time()) - age),
        "query_id": "e2e",
        "user": json.dumps({"id": uid, "first_name": "Анна"}, separators=(",", ":")),
    }
    check = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    fields["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(fields)


def mini_app_shop(audience: str = "EVERYONE") -> ShopE2E:
    shop = ShopE2E(
        extra_env={
            "APP_BOT_RUBLE_PAYMENTS": "true",
            "APP_BOT_CRYPTO_PAYMENTS": "true",
            "APP_MINI_APP_FOR": audience,
        }
    )
    billing = shop.billing
    stars = [g for g in billing.gateways if g["Type"] == "TELEGRAM_STARS"]
    billing.gateways[:] = [*PROD_ROWS, *stars, PLAIDLY_ROW]
    billing.add_user(DEV_ID, "Owner", role="DEV")
    for uid in (NEW, TRIAL, PAID, LATER):
        billing.add_user(uid, "Анна")
    billing.add_active_subscription(TRIAL, days_left=2, is_trial=True)
    billing.add_active_subscription(PAID, days_left=24)
    return shop


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def shop() -> AsyncIterator[ShopE2E]:
    e2e = mini_app_shop()
    try:
        await e2e.start()
        yield e2e
    finally:
        await e2e.stop()


async def call(
    shop: ShopE2E, uid: int, method: str, path: str, body: Any = None, auth: str | None = None
) -> tuple[int, Any]:
    async with ClientSession() as session:
        async with session.request(
            method,
            f"http://127.0.0.1:{shop.shop_port}/api/v1/app/{path}",
            json=body,
            headers={"Authorization": f"tma {init_data(uid) if auth is None else auth}"},
        ) as response:
            return response.status, await response.json(content_type=None)


@pytest.mark.parametrize(
    "auth",
    ["", "hash=1", init_data(NEW, token="1:other"), init_data(NEW, age=90_000)],
)
async def test_only_telegram_signed_visitors_get_in(shop: ShopE2E, auth: str) -> None:
    status, _ = await call(shop, NEW, "GET", "me", auth=auth)
    assert status == 401


async def test_a_stranger_is_sent_to_the_bot(shop: ShopE2E) -> None:
    assert await call(shop, STRANGER, "GET", "me") == (403, {"detail": "start_the_bot"})


async def test_home_shows_the_same_card_as_the_bot(shop: ShopE2E) -> None:
    _, trial = await call(shop, TRIAL, "GET", "me")
    _, paid = await call(shop, PAID, "GET", "me")

    assert trial["card"]["label"] == "Пробный период" and trial["buy"] == "Купить от 119 ₽"
    assert paid["card"]["label"].startswith("«Старт» оплачен до ") and paid["buy"] == "Продлить"
    assert "/connect/" in paid["connect_url"]


async def test_without_traffic_the_app_offers_another_plan(shop: ShopE2E) -> None:
    subscription = shop.billing.subscriptions[PAID]
    subscription["Status"] = "LIMITED"
    try:
        _, me = await call(shop, PAID, "GET", "me")
    finally:
        subscription["Status"] = "ACTIVE"

    assert me["card"]["big"] == "0 ГБ"
    assert me["buy"] == "Сменить тариф" and me["out_of_traffic"] and not me["connect_first"]


async def test_plans_show_the_price_of_each_period(shop: ShopE2E) -> None:
    _, new = await call(shop, NEW, "GET", "plans")

    assert [d["price"] for d in new["plans"][0]["durations"]] == ["119 ₽", "319 ₽", "579 ₽", "999 ₽"]
    assert new["plans"][0]["durations"][3]["monthly"] == "83 ₽ в месяц"


async def test_payment_says_what_a_change_does_to_the_paid_days(shop: ShopE2E) -> None:
    async def note(uid: int, plan_id: int) -> str:
        _, data = await call(shop, uid, "POST", "methods", {"plan_id": plan_id, "days": 30})
        return data["change_note"]

    assert await note(NEW, 2) == "" and await note(PAID, 1) == ""
    assert "дни сохранятся" in await note(PAID, 2)

    start = {"plan_id": 1, "plan_name": "⚡️ Старт", "ends_at": "2027-01-30T09:00:00Z"}
    after = {"plan_id": 2, "plan_name": "🚀 Про", "ends_at": "2027-02-09T09:00:00Z"}
    rule_off = shop.billing.plan_terms
    shop.billing.plan_terms = {"by_price": True, "now": [start], "after": [after]}
    try:
        assert (await note(PAID, 2)).startswith("«Про» включится сразу после оплаты")
    finally:
        shop.billing.plan_terms = rule_off


async def test_methods_keep_the_bot_order_with_crypto_last(shop: ShopE2E) -> None:
    _, data = await call(shop, NEW, "POST", "methods", {"plan_id": 1, "days": 30})

    assert data["title"] == "«Старт» на месяц"
    assert [m["price"] for m in data["methods"]] == ["119 ₽", "119 ★", "1,49 $"]


async def test_stars_payment_charges_the_shown_price_once(shop: ShopE2E) -> None:
    choice = {"plan_id": 1, "days": 30, "method": "TELEGRAM_STARS", "price": "119 ★"}
    before = len(shop.tg.invoices)

    status, first = await call(shop, NEW, "POST", "pay", choice)
    _, again = await call(shop, NEW, "POST", "pay", choice)

    assert status == 200 and first["invoice"] is True and again == first
    invoice = shop.tg.invoices[-1]
    assert len(shop.tg.invoices) == before + 1 and invoice["prices"][0]["amount"] == 119
    created = shop.billing.created[-1]
    assert (created["purchase_type"], created["telegram_id"]) == ("NEW", NEW)
    assert await call(shop, NEW, "GET", f"payments/{first['id']}") == (200, {"status": "PENDING"})
    assert (await call(shop, PAID, "GET", f"payments/{first['id']}"))[0] == 404
    assert str((await _pre_checkout(shop, NEW, invoice)).get("ok")).lower() in ("true", "1")


@pytest.mark.parametrize("plan_id, expected", [(1, "RENEW"), (2, "CHANGE")])
async def test_the_server_decides_the_purchase_type(
    shop: ShopE2E, plan_id: int, expected: str
) -> None:
    price = {1: "119 ₽", 2: "239 ₽"}[plan_id]
    choice = {"plan_id": plan_id, "days": 30, "method": "PLATEGA", "price": price}

    status, payment = await call(shop, PAID, "POST", "pay", choice)

    assert status == 200 and payment["invoice"] is False and payment["url"].startswith("https://")
    assert shop.billing.created[-1]["purchase_type"] == expected


@pytest.mark.parametrize(
    "choice, detail",
    [
        ({"plan_id": 999, "days": 30}, "plan_not_offered"),
        ({"plan_id": 1, "days": 31}, "plan_not_offered"),
        ({"plan_id": 1, "days": 30, "method": "YOOKASSA"}, "method_not_offered"),
    ],
)
async def test_nothing_outside_the_offer_can_be_bought(
    shop: ShopE2E, choice: dict[str, Any], detail: str
) -> None:
    before = len(shop.billing.created)

    result = await call(shop, NEW, "POST", "pay", {"method": "TELEGRAM_STARS", "price": "1 ★", **choice})

    assert result == (404, {"detail": detail}) and len(shop.billing.created) == before


async def test_a_payment_older_than_a_new_trial_is_not_reused(shop: ShopE2E) -> None:
    choice = {"plan_id": 1, "days": 30, "method": "PLATEGA", "price": "119 ₽"}
    _, before = await call(shop, LATER, "POST", "pay", choice)
    shop.billing.add_active_subscription(LATER, is_trial=True)

    _, after = await call(shop, LATER, "POST", "pay", choice)
    _, again = await call(shop, LATER, "POST", "pay", choice)

    assert after["id"] != before["id"] and again == after


async def test_a_changed_price_is_shown_before_it_is_charged(shop: ShopE2E) -> None:
    before = len(shop.billing.created)
    choice = {"plan_id": 1, "days": 30, "method": "PLATEGA", "price": "99 ₽"}

    result = await call(shop, NEW, "POST", "pay", choice)

    assert result == (409, {"detail": "price_changed"}) and len(shop.billing.created) == before


async def test_a_missing_file_is_not_cached(shop: ShopE2E) -> None:
    async with ClientSession() as session:
        url = f"http://127.0.0.1:{shop.shop_port}/api/v1/app/assets/old.js"
        async with session.get(url) as response:
            assert response.status == 404 and "no-store" in response.headers["Cache-Control"]


async def test_admins_only_mode_keeps_customers_out() -> None:
    shop = mini_app_shop("ADMINS")
    try:
        await shop.start()
        assert await call(shop, NEW, "GET", "me") == (403, {"detail": "closed"})
        assert (await call(shop, DEV_ID, "GET", "me"))[0] == 200
        buttons = shop.tg.calls_of("setChatMenuButton")
        assert [int(b["data"]["chat_id"]) for b in buttons] == [DEV_ID]
    finally:
        await shop.stop()


async def test_a_start_does_not_message_the_owner(shop: ShopE2E) -> None:
    texts = [
        str(sent["data"].get("text"))
        for sent in shop.tg.calls_of("sendMessage")
        if int(sent["data"]["chat_id"]) == DEV_ID
    ]
    assert not [text for text in texts if "#EventBot" in text]
