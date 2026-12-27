"""The July gift must not be given twice: the record of who got it is lost."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from src.bot.routers.extra.commands import (
    LOYALTY_GIFT_CLOSED,
    on_grant_loyalty_reward_command,
)
from src.core.enums import UserRole
from tests.conftest import make_user


def _user(role: UserRole):
    user = make_user()
    user.role = role
    return user


def _message(text: str) -> MagicMock:
    message = MagicMock(text=text)
    message.answer = AsyncMock()
    return message


@pytest.mark.parametrize("args", ["", " confirm", " confirm include-trials"])
async def test_the_command_only_says_why_it_refuses(args):
    message = _message(f"/grant_loyalty_reward{args}")

    await on_grant_loyalty_reward_command(message, _user(UserRole.DEV))

    message.answer.assert_awaited_once_with(LOYALTY_GIFT_CLOSED)


async def test_customers_get_no_answer():
    message = _message("/grant_loyalty_reward confirm")

    await on_grant_loyalty_reward_command(message, _user(UserRole.USER))

    message.answer.assert_not_awaited()
