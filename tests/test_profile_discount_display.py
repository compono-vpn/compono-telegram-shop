from __future__ import annotations

import glob
import re
from pathlib import Path

from fluent_compiler.bundle import FluentBundle

from src.infrastructure.billing.converters import billing_user_to_dto
from src.infrastructure.billing.models import BillingUser
from tests.test_menu_getter import call_info_getter


def _bundle() -> FluentBundle:
    text = "\n".join(
        Path(f).read_text(encoding="utf-8") for f in glob.glob("assets/translations/ru/*.ftl")
    )
    return FluentBundle.from_string("ru", text, use_isolating=False)


def _frg_user_externals() -> set[str]:
    text = Path("assets/translations/ru/utils.ftl").read_text(encoding="utf-8")
    match = re.search(r"^frg-user\s*=(.*?)(?=^[A-Za-z0-9#])", text, flags=re.MULTILINE | re.DOTALL)
    assert match, "frg-user missing from utils.ftl"
    return set(re.findall(r"\{\s*\$([A-Za-z_][A-Za-z0-9_]*)\s*\}", match.group(1)))


def test_billing_user_loyalty_discount_maps_to_dto() -> None:
    dto = billing_user_to_dto(BillingUser(TelegramID=1, LoyaltyDiscount=30))
    assert dto.loyalty_discount == 30


async def test_frg_user_externals_supplied_by_the_more_screen() -> None:
    missing = _frg_user_externals() - set(await call_info_getter())
    assert not missing, f"frg-user references externals the getter does not give: {missing}"


def test_frg_user_shows_loyalty_discount_when_set() -> None:
    value, errors = _bundle().format(
        "frg-user",
        {
            "user_id": "1",
            "user_name": "Anton",
            "personal_discount": 0,
            "loyalty_discount": 30,
            "is_beta_tester": 0,
        },
    )
    assert not errors
    assert "постоянного клиента" in value and "30" in value


def test_frg_user_hides_loyalty_discount_when_zero() -> None:
    value, errors = _bundle().format(
        "frg-user",
        {
            "user_id": "1",
            "user_name": "Anton",
            "personal_discount": 0,
            "loyalty_discount": 0,
            "is_beta_tester": 0,
        },
    )
    assert not errors
    assert "постоянного клиента" not in value


def test_frg_user_shows_beta_tester_status() -> None:
    value, errors = _bundle().format(
        "frg-user",
        {
            "user_id": "1",
            "user_name": "Anton",
            "personal_discount": 0,
            "loyalty_discount": 0,
            "is_beta_tester": 1,
        },
    )
    assert not errors
    assert "Бета-тестер" in value and "Да" in value
