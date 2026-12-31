from __future__ import annotations

import hashlib
import tempfile
from dataclasses import astuple, dataclass
from functools import lru_cache
from html import escape
from pathlib import Path
from typing import Any, Union

from PIL import Image, ImageDraw, ImageFont

from src.core.i18n.texts import t

ART_DIR = Path(__file__).parent / "banner_art"
CACHE_DIR = Path(tempfile.gettempdir()) / "compono-banners"
INK = "#181818"
LEFT = 66
RIGHT = 1214
GLOBE_EDGE = 960
LABEL_Y = 432
BIG_Y = 646
SUB_Y = 738
SUB_TOP = 672
LABEL_GAP = 42
BIG_FONT = "InterDisplay-ExtraBold"
LABEL_FONT = "Inter-SemiBold"
SUB_FONT = "Inter-Medium"


@dataclass(frozen=True)
class Card:
    label: str
    big: str
    sub: str = ""

    def text(self) -> str:
        lines = [escape(self.label), f"<b>{escape(self.big)}</b>", escape(self.sub)]
        return "\n".join(line for line in lines if line)


@dataclass(frozen=True)
class TableCard:
    rows: tuple[tuple[str, ...], ...]
    note: str = ""

    def text(self) -> str:
        lines = [escape(self.note)] if self.note else []
        for name, *cells in self.rows:
            lines.append(f"<b>{escape(name)}</b> " + " · ".join(escape(c) for c in cells if c))
        return "\n".join(lines)


AnyCard = Union[Card, TableCard]


def banner(key: str, **values: Any) -> Card:
    """A `card-` text: small line | big word | line below."""
    label, big, below = (part.strip() for part in t(f"card-{key}", **values).split("|"))
    return Card(label, big, below)


@lru_cache(maxsize=64)
def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(ART_DIR / f"{name}.otf"), size)


def _advances(text: str, font: ImageFont.FreeTypeFont, tracking: float) -> list[float]:
    """Where each character starts, moved by its own kerning, and where the text ends."""
    starts = [
        font.getlength(text[: i + 1]) - font.getlength(char) + tracking * i
        for i, char in enumerate(text)
    ]
    return [*starts, font.getlength(text) + tracking * len(text)]


def _fit(text: str, name: str, size: int, width: int, tracking: float) -> ImageFont.FreeTypeFont:
    while size > 24:
        font = _font(name, size)
        if _advances(text, font, tracking * size)[-1] <= width:
            return font
        size -= 2
    return _font(name, size)


def _write(  # noqa: PLR0913
    draw: ImageDraw.ImageDraw,
    text: str,
    *,
    x: float,
    y: int,
    name: str,
    size: int,
    width: int,
    tracking: float = 0.0,
    right: bool = False,
) -> None:
    font = _fit(text, name, size, width, tracking)
    if any(not char.isspace() and font.getmask(char).getbbox() is None for char in text):
        raise ValueError(f"The banner font cannot write '{text}'")
    while len(text) > 2 and _advances(text, font, tracking * font.size)[-1] > width:
        text = f"{text[:-2].rstrip()}…"
    advances = _advances(text, font, tracking * font.size)
    start = x - advances[-1] if right else x
    for char, advance in zip(text, advances):
        draw.text((start + advance, y), char, font=font, fill=INK, anchor="ls")


def _draw_card(card: Card) -> Image.Image:
    image = Image.open(ART_DIR / "globe.png").convert("RGB")
    draw = ImageDraw.Draw(image)
    width = GLOBE_EDGE - LEFT
    big_font = _fit(card.big, BIG_FONT, 236, width, -0.035)
    _, top, _, bottom = big_font.getbbox(card.big, anchor="ls")
    big_y = min(BIG_Y, SUB_TOP - round(bottom))
    label_y = min(LABEL_Y, big_y + round(top) - LABEL_GAP)
    _write(draw, card.label, x=LEFT, y=label_y, name=LABEL_FONT, size=62, width=width)
    _write(
        draw, card.big, x=LEFT - 6, y=big_y, name=BIG_FONT, size=236, width=width, tracking=-0.035
    )
    if card.sub:
        _write(draw, card.sub, x=LEFT, y=SUB_Y, name=SUB_FONT, size=58, width=width)
    return image


def _draw_table(card: TableCard) -> Image.Image:
    image = Image.open(ART_DIR / "plain.png").convert("RGB")
    draw = ImageDraw.Draw(image)
    step = min(125, 440 // max(len(card.rows), 1))
    top = SUB_Y - step * (len(card.rows) - 1)
    if card.note:
        _write(draw, card.note, x=LEFT, y=218, name=LABEL_FONT, size=54, width=RIGHT - LEFT)
    for index, row in enumerate(card.rows):
        y = top + step * index
        name, *middle, price = row
        _write(draw, name, x=LEFT, y=y, name=BIG_FONT, size=72, width=300, tracking=-0.02)
        for x, cell in zip((400, 660), middle):
            _write(draw, cell, x=x, y=y, name=SUB_FONT, size=56, width=250)
        _write(
            draw, price, x=RIGHT, y=y, name=BIG_FONT, size=72, width=300, tracking=-0.02, right=True
        )
    return image


@lru_cache(maxsize=1024)
def _path(card: AnyCard) -> Path:
    digest = hashlib.sha256(repr((type(card).__name__, astuple(card))).encode()).hexdigest()
    return CACHE_DIR / f"{digest[:24]}.png"


def render_card(card: AnyCard) -> Path:
    path = _path(card)
    if path.exists():
        return path
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    image = _draw_card(card) if isinstance(card, Card) else _draw_table(card)
    with tempfile.NamedTemporaryFile(dir=CACHE_DIR, suffix=".tmp", delete=False) as file:
        image.quantize(128).save(file, format="PNG")
    Path(file.name).replace(path)
    return path
