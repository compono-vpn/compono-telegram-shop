"""A customer gets the bot in their language, and can change it."""

from __future__ import annotations

import asyncio
import os
import time
from typing import Any

import pytest

pytest.importorskip("tgmock")

from src.core.i18n.texts import speaking, t  # noqa: E402

from .harness import DEV_ID, ShopE2E, redis_server_binary  # noqa: E402

if not os.environ.get("SHOP_E2E") or not redis_server_binary():
    pytest.skip("set SHOP_E2E=1 and provide a redis-server to run the e2e", allow_module_level=True)

from .test_stale_callback_e2e import _bot_message, buttons, callback_update  # noqa: E402
from .test_stars_only_e2e import _text_update  # noqa: E402

NEW, OLD = 900000301, 900000302
SCREENS = ("sendMessage", "editMessageText", "sendPhoto", "editMessageMedia", "editMessageCaption")


def say(language: str, key: str, **values: Any) -> str:
    with speaking(language):
        return t(key, **values)


async def send(shop: ShopE2E, uid: int, update: dict[str, Any], code: str, label: str) -> Any:
    await asyncio.sleep(0.7)  # the bot drops faster taps
    since = time.time()
    for part in ("message", "callback_query"):
        if part in update:
            update[part]["from"]["language_code"] = code

    def shown() -> Any:
        for call in reversed(shop.tg._responses.get(uid, [])):
            if call["method"] in SCREENS and call["_at"] >= since:
                if any(label in button["text"] for button in buttons(call)):
                    return call
        return None

    await shop.send_update(update)
    await shop.wait_for(shown, timeout=15)
    call = shown()
    assert call, f"no screen with '{label}': {shop.log()[-3000:]}"
    return call


async def tap(shop: ShopE2E, uid: int, screen: Any, text: str, code: str, label: str) -> Any:
    button = next(b for b in buttons(screen) if text in b["text"])
    message = _bot_message(screen["message_id"], "", screen["reply_markup"], uid)
    return await send(shop, uid, callback_update(button["callback_data"], message), code, label)


async def test_languages():
    shop = ShopE2E(extra_env={"APP_LOCALES": "ru,en,uk,uz,kk"})
    shop.billing.add_user(DEV_ID, "Owner", role="DEV")
    shop.billing.add_user(OLD, "Анна")
    shop.billing.add_active_subscription(OLD, days_left=24)
    try:
        await shop.start()
        more = {code: say(code, "btn-menu-more") for code in ("ru", "en", "uk", "uz")}

        await send(shop, NEW, _text_update(NEW, "/start"), "uz", more["uz"])
        assert shop.billing.users[NEW]["Language"].upper() == "UZ"

        start = await send(shop, OLD, _text_update(OLD, "/start"), "uk", more["ru"])
        await tap(shop, OLD, start, "Українська", "uk", more["uk"])
        assert shop.billing.users[OLD]["Language"].upper() == "UK"

        start = await send(shop, OLD, _text_update(OLD, "/start"), "uk", more["uk"])
        info = await tap(shop, OLD, start, more["uk"], "uk", "Language")
        choice = await tap(shop, OLD, info, "Language", "uk", "Қазақша")
        await tap(shop, OLD, choice, "English", "uk", more["en"])
        assert shop.billing.users[OLD]["Language"].upper() == "EN-US"
        await send(shop, OLD, _text_update(OLD, "/start"), "uk", more["en"])
    finally:
        await shop.stop()
