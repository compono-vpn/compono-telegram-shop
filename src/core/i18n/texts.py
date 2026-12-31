"""Texts in the customer's language for code that has no translator at hand.

The user middleware and the mini app call `use_language` once per update; everything drawn after
that, banners included, reads `t`. Background jobs that write to a customer use `speaking`.
"""

from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from typing import Any, Iterator, Optional

from fluentogram import TranslatorHub
from fluentogram.storage import FileStorage

from src.core.constants import ASSETS_DIR
from src.core.enums import Locale

SOURCE = Locale.RU
# Telegram languages whose speakers mostly read Russian; everyone else unknown gets English.
READS_RUSSIAN = frozenset({"ab", "az", "ba", "be", "ce", "hy", "ky", "mn", "os", "tg", "tk", "tt"})

CHOSEN_ENGLISH = "EN-US"

_language: ContextVar[str] = ContextVar("language", default=SOURCE.value)


@lru_cache(maxsize=1)
def _hub() -> TranslatorHub:
    root = ASSETS_DIR / "translations"
    found = [folder.name for folder in root.iterdir() if (folder / "menu.ftl").is_file()]
    return TranslatorHub(
        {code: tuple(dict.fromkeys((code, SOURCE.value))) for code in found},
        root_locale=SOURCE.value,
        storage=FileStorage(path=root / "{locale}"),
    )


def load_texts() -> None:
    """Reading every language takes seconds: at startup, not on a customer's first tap."""
    _hub()


def use_language(locale: Optional[str]) -> None:
    _language.set(locale or SOURCE.value)


@contextmanager
def speaking(locale: Optional[str]) -> Iterator[None]:
    token = _language.set(locale or SOURCE.value)
    try:
        yield
    finally:
        _language.reset(token)


def current_language() -> str:
    return _language.get()


def t(key: str, **values: Any) -> str:
    return _hub().get_translator_by_locale(_language.get()).get(key, **values).strip()


def language_name(locale: str) -> str:
    with speaking(locale):
        return t("language-name")


def store_language(locale: Locale) -> str:
    """The database fills `EN` in by default, so a chosen English is written differently."""
    return CHOSEN_ENGLISH if locale == Locale.EN else locale.value


def stored_language(value: Optional[str]) -> Locale:
    code = (value or "").upper()
    if code == CHOSEN_ENGLISH:
        return Locale.EN
    if code == Locale.EN.value.upper():
        return SOURCE
    return Locale(code.lower()) if code.lower() in Locale else SOURCE


def choose_language(telegram_code: Optional[str], offered: list[Locale]) -> Locale:
    """The offered language closest to the one set in the customer's Telegram."""
    code = (telegram_code or SOURCE.value).lower().split("-")[0]
    for locale in offered:
        if locale.value == code:
            return locale
    if code not in READS_RUSSIAN and Locale.EN in offered:
        return Locale.EN
    return SOURCE if SOURCE in offered else offered[0]


def other_language(
    shown: Locale, telegram_code: Optional[str], offered: list[Locale]
) -> Optional[Locale]:
    """The language to offer on the first screen: back to Russian, or the customer's own one.

    English is not offered to those who read the bot in Russian: many Russians keep Telegram in
    English, and the button would stay there for good.
    """
    if shown != SOURCE:
        return SOURCE if SOURCE in offered else None
    own = choose_language(telegram_code, offered)
    return None if own in (SOURCE, Locale.EN) else own
