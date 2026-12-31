import asyncio
from typing import Any, Callable, Optional, Union

from aiogram.types import ContentType
from aiogram_dialog import DialogManager
from aiogram_dialog.api.entities import MediaAttachment
from aiogram_dialog.widgets.media import Media
from aiogram_dialog.widgets.text import Text
from loguru import logger

from src.bot.banner_card import AnyCard, banner, render_card
from src.core.constants import CONFIG_KEY

# The name of a banner text without values ("connect" reads "card-connect"), or a function.
CardSource = Union[str, Callable[[dict[str, Any]], AnyCard]]


def _from_getter(data: dict[str, Any]) -> AnyCard:
    return data["card"]


def _resolve(source: CardSource, data: dict[str, Any]) -> AnyCard:
    return banner(source) if isinstance(source, str) else source(data)


async def _picture(card: AnyCard, manager: DialogManager) -> Optional[str]:
    if not manager.middleware_data[CONFIG_KEY].bot.use_banners:
        return None
    try:
        return str(await asyncio.to_thread(render_card, card))
    except Exception:
        logger.opt(exception=True).warning("Could not draw the banner, sending its text")
        return None


class CardBanner(Media):
    def __init__(self, card: CardSource = _from_getter) -> None:
        super().__init__()
        self.card = card

    async def _render_media(self, data: dict, manager: DialogManager) -> Optional[MediaAttachment]:
        path = await _picture(_resolve(self.card, data), manager)
        return MediaAttachment(type=ContentType.PHOTO, path=path) if path else None


class CardText(Text):
    """The banner's words as text, only when the picture cannot be shown."""

    def __init__(self, card: CardSource = _from_getter) -> None:
        super().__init__()
        self.card = card

    async def _render_text(self, data: dict, manager: DialogManager) -> str:
        card = _resolve(self.card, data)
        return "" if await _picture(card, manager) else card.text()
