from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.types import Message
from fluentogram import TranslatorHub
from fluentogram.storage import FileStorage

from src.bot.routers.extra.web_link import (
    _RESULT_MESSAGES,
    _is_web_link_start,
    on_web_link_cancel,
    on_web_link_confirm,
    on_web_link_start,
)
from src.core.enums import WebLinkClaim
from src.core.utils.attribution import decode_start_param
from src.infrastructure.billing.client import BillingClient, BillingClientError
from src.services.web_link import confirm_keyboard, token_from_callback, token_from_start_text
from tests.conftest import make_i18n, make_user, unwrap_inject

TOKEN = "Ab_-" + "x" * 39
TG = 1750352084


def _callback(data: str) -> MagicMock:
    callback = MagicMock()
    callback.data = data
    callback.answer = AsyncMock()
    callback.message = MagicMock(spec=Message)
    callback.message.edit_text = AsyncMock()
    return callback


@pytest.mark.parametrize("text", [f"/start link-{TOKEN}", f"/start@compono_bot link-{TOKEN} "])
def test_link_opens_the_question(text):
    message = MagicMock(spec=Message)
    message.text = text
    assert token_from_start_text(text) == TOKEN
    assert _is_web_link_start(message)


@pytest.mark.parametrize(
    "text",
    [None, "", "/start", f"link-{TOKEN}", f"/start link-{TOKEN[:-1]}", f"/start link-{TOKEN} x"],
)
def test_other_messages_are_ignored(text):
    assert token_from_start_text(text) is None


def test_button_carries_the_token_within_telegram_limits():
    data = confirm_keyboard(TOKEN, "ok", "no").inline_keyboard[0][0].callback_data
    assert token_from_callback(data) == TOKEN
    assert len(data.encode()) <= 64
    assert len(f"link-{TOKEN}") <= 64
    assert token_from_callback(f"wlk:{TOKEN[:-1]}!") is None


def test_token_is_never_stored_as_a_source():
    assert decode_start_param(f"link-{TOKEN}") is None


async def test_start_asks_before_linking():
    message = MagicMock()
    message.text = f"/start link-{TOKEN}"
    message.answer = AsyncMock()
    await unwrap_inject(on_web_link_start)(message=message, user=make_user(), i18n=make_i18n())
    assert message.answer.await_args.args[0] == "[msg-web-link-confirm]"
    keyboard = message.answer.await_args.kwargs["reply_markup"].inline_keyboard
    assert keyboard[0][0].callback_data == f"wlk:{TOKEN}"


@pytest.mark.parametrize(
    "result,text",
    [
        (WebLinkClaim.LINKED, "[msg-web-link-done]"),
        (WebLinkClaim.NOT_FOUND, "[msg-web-link-not-found]"),
        (WebLinkClaim.ALREADY_CLAIMED, "[msg-web-link-used]"),
        (WebLinkClaim.ACTIVE_SUBSCRIPTION, "[msg-web-link-active-subscription]"),
        (WebLinkClaim.EMAIL_UNCONFIRMED, "[msg-web-link-email-unconfirmed]"),
    ],
)
async def test_confirm_reports_the_outcome(result, text):
    callback = _callback(f"wlk:{TOKEN}")
    billing = MagicMock(claim_web_order=AsyncMock(return_value=result))
    await unwrap_inject(on_web_link_confirm)(
        callback=callback, user=make_user(telegram_id=TG), i18n=make_i18n(), billing=billing
    )
    billing.claim_web_order.assert_awaited_once_with(TG, TOKEN)
    callback.message.edit_text.assert_awaited_once_with(text=text, reply_markup=None)


async def test_failure_keeps_the_button_for_another_try():
    callback = _callback(f"wlk:{TOKEN}")
    billing = MagicMock(claim_web_order=AsyncMock(return_value=WebLinkClaim.FAILED))
    await unwrap_inject(on_web_link_confirm)(
        callback=callback, user=make_user(), i18n=make_i18n(), billing=billing
    )
    callback.message.edit_text.assert_not_called()
    callback.answer.assert_awaited_once_with(text="[msg-web-link-failed]", show_alert=True)


async def test_cancel_links_nothing():
    callback = _callback("wlx")
    await unwrap_inject(on_web_link_cancel)(callback=callback, user=make_user(), i18n=make_i18n())
    callback.message.edit_text.assert_awaited_once_with(
        text="[msg-web-link-cancelled]", reply_markup=None
    )


@pytest.mark.parametrize(
    "status,body,expected",
    [
        (404, '{"error":"claim_not_found"}', WebLinkClaim.NOT_FOUND),
        (404, "404 page not found", WebLinkClaim.FAILED),
        (409, '{"error":"already_claimed"}', WebLinkClaim.ALREADY_CLAIMED),
        (409, '{"error":"active_subscription"}', WebLinkClaim.ACTIVE_SUBSCRIPTION),
        (409, '{"error":"email_unconfirmed"}', WebLinkClaim.EMAIL_UNCONFIRMED),
        (500, "boom", WebLinkClaim.FAILED),
        (0, "network", WebLinkClaim.FAILED),
    ],
)
async def test_client_maps_billing_answers(status, body, expected):
    client = BillingClient.__new__(BillingClient)
    client._direct_request = AsyncMock(side_effect=BillingClientError(status, body))
    assert await client.claim_web_order(TG, TOKEN) is expected


async def test_client_sends_the_token_to_billing():
    client = BillingClient.__new__(BillingClient)
    client._direct_request = AsyncMock(return_value={"plan_name": "Ultra"})
    assert await client.claim_web_order(TG, TOKEN) is WebLinkClaim.LINKED
    client._direct_request.assert_awaited_once_with(
        "POST", "/web-order/claim", json={"telegram_id": TG, "claim_token": TOKEN}
    )


def test_russian_texts_exist():
    root = Path(__file__).resolve().parents[1] / "assets/translations"
    hub = TranslatorHub(
        {"ru": ("ru",)}, storage=FileStorage(path=str(root / "{locale}")), root_locale="ru"
    )
    i18n = hub.get_translator_by_locale("ru")
    for key in ("msg-web-link-confirm", "msg-web-link-failed", *_RESULT_MESSAGES.values()):
        assert i18n.get(key)
