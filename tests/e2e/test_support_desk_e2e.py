"""A customer writes to support inside the bot: help topic, text, album, link."""

from __future__ import annotations

import asyncio
import base64
import os
import time
from typing import Any

import pytest

pytest.importorskip("tgmock")

from .harness import DEV_ID, ShopE2E, redis_server_binary  # noqa: E402

if not os.environ.get("SHOP_E2E") or not redis_server_binary():
    pytest.skip("set SHOP_E2E=1 and provide a redis-server to run the e2e", allow_module_level=True)

from .test_languages_e2e import send, tap  # noqa: E402
from .test_stars_only_e2e import _text_update  # noqa: E402

UID, OTHER, THIRD = 900000401, 900000402, 900000403


def picture(uid: int, file_id: str) -> dict[str, Any]:
    update = _text_update(uid, "")
    message = update["message"]
    message.pop("text")
    message.pop("entities", None)
    size = {"file_id": file_id, "file_unique_id": file_id, "width": 9, "height": 9, "file_size": 3}
    message.update(photo=[size], media_group_id="1", caption="вот")
    return update


async def test_support_in_the_bot():
    shop = ShopE2E(extra_env={"APP_SUPPORT_DESK_ENABLED": "true", "APP_HELP_MENU_ENABLED": "true"})
    shop.tg.files = {"one": b"111", "two": b"222"}
    shop.billing.add_user(DEV_ID, "Owner", role="DEV")
    for uid in (UID, OTHER, THIRD):
        shop.billing.add_user(uid, "Анна")
        shop.billing.add_active_subscription(uid, days_left=24)
    got = shop.billing.support_messages

    async def received(count: int) -> None:
        assert await shop.wait_for(lambda: len(got) >= count), shop.log()[-3000:]

    try:
        await shop.start()

        await send(shop, UID, _text_update(UID, "/start"), "ru", "Поддержка")
        await send(shop, THIRD, _text_update(THIRD, "📄 Дай конфиг"), "ru", "Взять только ссылку")
        assert not got
        await asyncio.sleep(0.7)

        await shop.send_update(_text_update(THIRD, "просто текст"))
        await received(1)
        assert got[0]["body"] == "просто текст" and got[0]["topic"] == ""
        assert got[0]["plan"].startswith("active, ")
        got.clear()

        menu = await send(shop, UID, _text_update(UID, "/help"), "ru", "Оплата прошла")
        topic = await tap(shop, UID, menu, "Оплата прошла", "ru", "Написать человеку")
        await tap(shop, UID, topic, "Написать человеку", "ru", "Назад")
        deleted = len(shop.tg.calls_of("deleteMessage"))
        since = time.time()
        await shop.send_update(_text_update(UID, "не работает"))
        await received(1)
        assert got[0]["body"] == "не работает" and got[0]["topic"] == "paid"
        assert got[0]["check"].startswith("payment: ") and got[0]["plan"].startswith("active, ")
        assert "http" not in str(got[0])
        assert await shop.wait_for(
            lambda: any(
                "Сообщение получено" in str(c["data"].get("text"))
                for c in shop.tg.calls_of("sendMessage", since)
            )
        )

        await shop.send_update(_text_update(UID, "📄 Дай конфиг"))
        await received(2)
        assert got.pop()["body"] == "📄 Дай конфиг"

        await asyncio.gather(*(shop.send_update(picture(UID, name)) for name in ("one", "two")))
        await received(3)
        files = sorted(base64.b64decode(m["file"]["content"]) for m in got[1:3])
        assert files == [b"111", b"222"]
        assert got[1]["topic"] == ""
        assert await shop.wait_for(lambda: len(shop.tg.calls_of("setMessageReaction")) == 3)
        assert len(shop.tg.calls_of("deleteMessage")) == deleted

        await send(shop, OTHER, _text_update(OTHER, "/start support-refund"), "ru", "Назад")
        await asyncio.sleep(0.7)
        await shop.send_update(_text_update(OTHER, "верните деньги"))
        await received(4)
        assert got[3]["topic"] == "refund" and got[3]["telegram_id"] == OTHER
        assert not [u for u in shop.billing.unknown if "/support" in u[1]]
    finally:
        await shop.stop()
