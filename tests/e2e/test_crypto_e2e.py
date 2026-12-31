"""E2E with the crypto switch on, set up like the planned launch: USDC on Solana only (COM-232).

Real app against tgmock + the in-memory billing. Crypto stands last in the method list, is priced
in dollars, opens Plaidly's page and is made once however often the buyer goes back and forth.

    SHOP_E2E=1 SHOP_E2E_REDIS_SERVER=/opt/homebrew/bin/redis-server uv run pytest tests/e2e -v -s
"""

from __future__ import annotations

import os
import time
from typing import Any

import pytest
import pytest_asyncio

pytest.importorskip("tgmock")

from .harness import DEV_ID, ShopE2E, redis_server_binary  # noqa: E402
from .test_stale_callback_e2e import admin_alerts, buttons, show, tap  # noqa: E402
from .test_stars_only_e2e import PROD_ROWS, open_plans  # noqa: E402

if not os.environ.get("SHOP_E2E") or not redis_server_binary():
    pytest.skip("set SHOP_E2E=1 and provide a redis-server to run the e2e", allow_module_level=True)

pytestmark = pytest.mark.asyncio(loop_scope="module")

BUYER = 840000001
BACK_AND_FORTH = 840000002
CRYPTO = "Криптовалюта"
PLAIDLY_ROW = {
    "ID": 120, "OrderIndex": 9, "Type": "PLAIDLY", "Channel": "BOT", "Currency": "USD",
    "IsActive": True, "Settings": None,
}  # fmt: skip


@pytest_asyncio.fixture(scope="module", loop_scope="module", params=["on", "off"])
async def shop(request):
    env = {"APP_BOT_RUBLE_PAYMENTS": "true"}
    if request.param == "on":
        env["APP_BOT_CRYPTO_PAYMENTS"] = "true"
    e2e = ShopE2E(extra_env=env)
    e2e.crypto_on = request.param == "on"
    billing = e2e.billing
    stars = [g for g in billing.gateways if g["Type"] == "TELEGRAM_STARS"]
    billing.gateways[:] = [PLAIDLY_ROW, *PROD_ROWS, *stars]
    billing.add_user(DEV_ID, "Owner", role="DEV")
    for uid in (BUYER, BACK_AND_FORTH):
        billing.add_user(uid, f"u{uid}")
    try:
        await e2e.start()
        yield e2e
    finally:
        await e2e.stop()
        print(f"\n--- shop log: {e2e.log_path}")


def _labels(screen: dict[str, Any]) -> list[str]:
    return [b.get("text", "") for b in buttons(screen)]


def _pay_url(screen: dict[str, Any]) -> str:
    """Plaidly's page opens inside Telegram, so the button is a web app, not a link."""
    pay = next(b for b in buttons(screen) if b.get("text") == "Оплатить 1,49 $")
    return pay["web_app"]["url"]


async def _methods(shop: ShopE2E, uid: int) -> dict[str, Any]:
    durations = await tap(shop, await open_plans(shop, uid), "Старт")
    methods = await tap(shop, durations, "1 месяц")
    show("methods", methods)
    return methods


async def test_buying_with_crypto(shop: ShopE2E) -> None:
    started = time.time()
    methods = await _methods(shop, BUYER)
    paying = [t for t in _labels(methods) if any(n in t for n in ("СБП", "Stars", CRYPTO))]
    if not shop.crypto_on:
        assert not any(CRYPTO in t for t in paying), paying
        return
    assert CRYPTO in paying[-1] and "1,49 $" in paying[-1], paying

    confirm = await tap(shop, methods, CRYPTO)
    show("confirm crypto", confirm)
    created = shop.billing.created[-1]
    assert (created["gateway_type"], created["currency"], created["plan_id"]) == (
        "PLAIDLY",
        "USD",
        1,
    )
    assert created["gateway_metadata"] == {"chain": "solana", "token": "USDC"}
    assert "1,49 $" in confirm["text"] and "USDC · Solana" in confirm["text"], confirm["text"]
    assert "₽" not in confirm["text"], confirm["text"]
    assert _pay_url(confirm) == f"https://checkout.plaidly.io/{created['ID']}"
    assert not admin_alerts(shop, started), admin_alerts(shop, started)


async def test_going_back_does_not_make_a_second_payment(shop: ShopE2E) -> None:
    if not shop.crypto_on:
        pytest.skip("crypto is off")
    methods = await _methods(shop, BACK_AND_FORTH)
    before = len(shop.billing.created)
    confirm = await tap(shop, methods, CRYPTO)
    assert len(shop.billing.created) == before + 1
    first = _pay_url(confirm)

    back = await tap(shop, confirm, "Другой способ")
    show("back", back)
    again = await tap(shop, back, CRYPTO)
    assert len(shop.billing.created) == before + 1
    assert _pay_url(again) == first

    back = await tap(shop, again, "Другой способ")
    rubles = await tap(shop, back, "СБП")
    assert shop.billing.created[-1]["gateway_type"] == "PLATEGA"
    assert "119 ₽" in rubles["text"] and "USDC" not in rubles["text"], rubles["text"]
