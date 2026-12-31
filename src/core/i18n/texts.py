"""Texts in the customer's language for code that has no translator at hand.

`use_language` sets the language for the rest of an update, `speaking` for one block. Until a second
language is offered nobody calls them, and everything is Russian.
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


def choose_language(telegram_code: Optional[str], offered: list[Locale]) -> Locale:
    """The offered language closest to the one set in the customer's Telegram."""
    code = (telegram_code or SOURCE.value).lower().split("-")[0]
    for locale in offered:
        if locale.value == code:
            return locale
    if code not in READS_RUSSIAN and Locale.EN in offered:
        return Locale.EN
    return SOURCE if SOURCE in offered else offered[0]
