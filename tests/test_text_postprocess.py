import pytest

from src.core.utils.formatters import i18n_postprocess_text


@pytest.mark.parametrize(
    "text, expected",
    [
        ("• Имя: Anton\n!empty!\n• Скидка: 5%", "• Имя: Anton\n• Скидка: 5%"),
        ("• Имя: Anton\n!empty!\n!empty!\n• Тест: Да", "• Имя: Anton\n• Тест: Да"),
        ("• Скидка: 5%\n!empty!\n</blockquote>", "• Скидка: 5%</blockquote>"),
        ("Имя !empty!, id", "Имя, id"),
    ],
)
def test_empty_markers_keep_bullets_on_their_own_line(text, expected):
    assert i18n_postprocess_text(text) == expected
