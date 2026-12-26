from __future__ import annotations

import re
from typing import Optional

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from src.core.constants import WEB_LINK_CANCEL, WEB_LINK_CONFIRM_PREFIX, WEB_LINK_PREFIX

_TOKEN = r"[A-Za-z0-9_-]{43}"
_START_TEXT_RE = re.compile(
    rf"^/start(?:@\w+)?\s+{re.escape(WEB_LINK_PREFIX)}({_TOKEN})\s*$", re.ASCII
)
_CALLBACK_RE = re.compile(rf"^{re.escape(WEB_LINK_CONFIRM_PREFIX)}({_TOKEN})$", re.ASCII)


def token_from_start_text(text: Optional[str]) -> Optional[str]:
    match = _START_TEXT_RE.match(text or "")
    return match.group(1) if match else None


def token_from_callback(data: Optional[str]) -> Optional[str]:
    match = _CALLBACK_RE.match(data or "")
    return match.group(1) if match else None


def confirm_keyboard(token: str, confirm_text: str, cancel_text: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=confirm_text, callback_data=WEB_LINK_CONFIRM_PREFIX + token
                )
            ],
            [InlineKeyboardButton(text=cancel_text, callback_data=WEB_LINK_CANCEL)],
        ]
    )
