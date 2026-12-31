"""Every language has every text a customer can see, and each text renders."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

import pytest

from src.api.mini_app.words import WORDS, words
from src.bot.banner_card import banner, render_card
from src.bot.plan_screen import format_date, plan_for_period, price_text
from src.core.enums import Locale
from src.core.i18n.texts import (
    choose_language,
    language_name,
    other_language,
    speaking,
    store_language,
    stored_language,
    t,
)

ROOT = Path("assets/translations")
OFFERED = [Locale.RU, Locale.EN, Locale.UK, Locale.UZ, Locale.KK]
TRANSLATED = OFFERED[1:]
# Files where every text is shown to customers.
ALL_SHOWN = ("menu.ftl", "app.ftl", "proxy.ftl", "payments.ftl", "help.ftl")
VALUES = {
    "time": "23",
    "limits": "1 TB",
    "price": "1099 ₽",
    "percent": 30,
    "plan": "Ultra",
    "date": "24",
    "traffic": "100",
    "used": 1,
    "limit": 2,
    "title": "Ultra",
    "how": "SBP",
}


def _texts(locale: str) -> dict[str, tuple[str, str]]:
    found: dict[str, tuple[str, str]] = {}
    for path in sorted((ROOT / locale).glob("*.ftl")):
        for part in re.split(r"^(?=[a-z][a-z0-9-]* =)", path.read_text(), flags=re.M)[1:]:
            text = re.sub(r"^#.*$", "", part, flags=re.M)
            found[text.split(" =", 1)[0]] = (path.name, text)
    return found


SOURCE = _texts("ru")


@pytest.mark.parametrize("locale", TRANSLATED)
def test_every_text_a_customer_sees_is_translated(locale):
    texts = _texts(locale)
    everywhere = set().union(*(_texts(other) for other in TRANSLATED))
    shown = {key for key, (name, _) in SOURCE.items() if name in ALL_SHOWN}

    assert sorted((shown | everywhere) - set(texts)) == []
    assert sorted(set(texts) - set(SOURCE)) == []


@pytest.mark.parametrize("locale", TRANSLATED)
def test_translations_use_the_same_values_and_references(locale):
    texts = _texts(locale)
    for key, (_, text) in texts.items():
        source = SOURCE[key][1]
        assert set(re.findall(r"\$[a-z]\w*", text)) == set(re.findall(r"\$[a-z]\w*", source)), key
        for reference in re.findall(r"\{ ?([a-z][a-z0-9-]*) ?\}", text):
            assert reference in texts, f"{key} names {reference}, which has no {locale} text"


@pytest.mark.parametrize("locale", OFFERED)
def test_every_banner_can_be_drawn(locale, tmp_path, monkeypatch):
    monkeypatch.setattr("src.bot.banner_card.CACHE_DIR", tmp_path)
    with speaking(locale):
        for key in SOURCE:
            if key.startswith("card-"):
                assert render_card(banner(key.removeprefix("card-"), **VALUES)).exists(), key


@pytest.mark.parametrize(
    ("locale", "expected"),
    [
        ("ru", "«Старт» на 3 месяца, 24 января, 5 устройств, 1,49 $"),
        ("en", "Start plan for 3 months, 24 January, 5 devices, $1.49"),
        ("uk", "«Старт» на 3 місяці, 24 січня, 5 пристроїв, 1,49 $"),
    ],
)
def test_the_small_pieces_follow_the_language(locale, expected):
    with speaking(locale):
        text = ", ".join(
            [
                plan_for_period("⚡️ Старт", 90),
                format_date(datetime(2027, 1, 24, 12, tzinfo=timezone.utc)),
                t("count-devices", n=5),
                price_text("1.49", "USD"),
            ]
        )
    assert text == expected


@pytest.mark.parametrize(
    ("telegram", "language"),
    [
        ("ru", "ru"),
        ("uk", "uk"),
        ("uz", "uz"),
        ("kk", "kk"),
        ("en-US", "en"),
        ("de", "en"),
        ("be", "ru"),
        ("tg", "ru"),
        ("", "ru"),
        (None, "ru"),
    ],
)
def test_a_new_customer_gets_the_closest_language(telegram, language):
    assert choose_language(telegram, OFFERED) == language
    assert choose_language(telegram, [Locale.RU]) == "ru"


@pytest.mark.parametrize(
    ("shown", "telegram", "offered"),
    [
        (Locale.RU, "uz", "uz"),
        (Locale.RU, "en", None),
        (Locale.RU, "ru", None),
        (Locale.EN, "de", "ru"),
        (Locale.UK, "uk", "ru"),
    ],
)
def test_the_first_screen_offers_at_most_one_other_language(shown, telegram, offered):
    assert other_language(shown, telegram, OFFERED) == offered


def test_a_chosen_language_survives_the_database():
    assert [stored_language(store_language(locale).upper()) for locale in OFFERED] == OFFERED


def test_a_language_is_named_in_itself():
    assert [language_name(x) for x in OFFERED] == [
        "Русский",
        "English",
        "Українська",
        "Oʻzbekcha",
        "Қазақша",
    ]


@pytest.mark.parametrize(
    ("chosen", "telegram", "expected"),
    [("uz", None, "Oʻzbekcha"), (None, "uk", "Українська"), (None, "ru", "Русский")],
)
async def test_the_mini_app_gets_its_words_in_the_right_language(chosen, telegram, expected):
    with speaking(chosen or choose_language(telegram, OFFERED)):
        shown = words()
        assert language_name(chosen or choose_language(telegram, OFFERED)) == expected
    assert set(shown) == set(WORDS)
    assert all(shown.values())
