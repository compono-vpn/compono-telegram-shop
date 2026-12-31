"""Banners are drawn with the customer's own numbers; a failure falls back to text."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from PIL import Image

from src.bot import banner_card
from src.bot.banner_card import Card, TableCard, render_card
from src.bot.widgets import CardBanner, CardText, card_banner
from src.core.constants import CONFIG_KEY

CARD = Card("Старт на месяц", "119 ₽", "100 ГБ, 2 устройства")
TABLE = TableCard((("Старт", "100 ГБ", "2 устр.", "119 ₽"), ("Ультра", "1 ТБ", "свой IP", "")))


@pytest.fixture(autouse=True)
def _own_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(banner_card, "CACHE_DIR", tmp_path / "banners")
    banner_card._path.cache_clear()
    yield
    banner_card._path.cache_clear()


def _manager(use_banners=True):
    config = MagicMock()
    config.bot.use_banners = use_banners
    return MagicMock(middleware_data={CONFIG_KEY: config})


@pytest.mark.parametrize("card", [CARD, TABLE])
def test_a_card_is_drawn_once(card):
    path = render_card(card)
    drawn = path.stat().st_mtime_ns

    assert Image.open(path).size == (1280, 800)
    assert render_card(card) == path and path.stat().st_mtime_ns == drawn


def test_another_price_is_another_picture():
    assert render_card(CARD) != render_card(Card(CARD.label, "83 ₽", CARD.sub))


def test_long_words_stay_clear_of_the_globe():
    long = Card("Пробный период закончился", "Без срока и 1000 дней", "Ультра на 3 месяца, скидка 30%")
    empty = Image.open(banner_card.ART_DIR / "globe.png").convert("RGB")
    box = (banner_card.GLOBE_EDGE + 8, 0, 1280, 800)

    before = empty.crop(box).convert("L").getdata()
    after = Image.open(render_card(long)).convert("L").crop(box).getdata()

    assert not any(old > 150 and new < 60 for old, new in zip(before, after))


@pytest.mark.parametrize("big", ["119 ₽", "1,49 $", "Про", "Старт", "649 ★"])
def test_the_three_lines_never_touch(big):
    image = Image.open(render_card(Card("Оплата криптовалютой", big, "300 ГБ, 6 устройств")))
    lines = image.convert("L").crop((0, 250, banner_card.GLOBE_EDGE, 800))
    inked = [min(lines.crop((0, y, lines.width, y + 1)).getdata()) < 60 for y in range(550)]

    assert sum(now and not before for before, now in zip([False, *inked], inked)) == 3


def test_a_very_long_name_is_cut_before_the_next_column():
    row = ("Очень длинное название тарифа " * 3, "", "", "")
    drawn = Image.open(render_card(TableCard((row,)))).convert("L")

    assert min(drawn.crop((380, 250, 1280, 800)).getdata()) > 150


def test_a_character_the_font_lacks_is_never_dropped_silently():
    with pytest.raises(ValueError):
        render_card(Card("Family Café 🎉", "119 ₽"))


async def test_the_picture_replaces_the_text():
    manager = _manager()

    media = await CardBanner()._render_media({"card": CARD}, manager)

    assert media.path and await CardText()._render_text({"card": CARD}, manager) == ""


@pytest.mark.parametrize("broken", [True, False])
async def test_without_a_picture_the_words_are_sent(monkeypatch, broken):
    if broken:
        monkeypatch.setattr(card_banner, "render_card", MagicMock(side_effect=OSError("disk full")))
    manager = _manager(use_banners=broken)

    assert await CardBanner()._render_media({"card": CARD}, manager) is None
    text = await CardText()._render_text({"card": CARD}, manager)
    assert text == "Старт на месяц\n<b>119 ₽</b>\n100 ГБ, 2 устройства"
    assert "<b>Ультра</b> 1 ТБ · свой IP" in await CardText(lambda _: TABLE)._render_text({}, manager)


def test_a_kerned_letter_keeps_its_distance_to_the_next_one():
    font = banner_card._font(banner_card.BIG_FONT, 200)
    starts = banner_card._advances("Yana", font, 0)
    assert starts[2] - starts[1] == pytest.approx(font.getlength("an") - font.getlength("n"), abs=1)
