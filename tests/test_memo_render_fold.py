"""The fold of a quote for the plain text (D88, ruling 2): each recorded character and each other
mark the ruling names, a tab and every line end, any other character as its code in uppercase
hexadecimal with at least four digits (a control character and one above U+FFFF built here, since
no recorded quote holds either), and every recorded quote of the nine sets folded to ASCII."""

from __future__ import annotations

from collections import Counter

import pytest

from listinglens.memo.render_fold import fold
from tests.render_v2_support import LABELS, facts_v2

LEFT_SINGLE, RIGHT_SINGLE = chr(0x2018), chr(0x2019)
LEFT_DOUBLE, RIGHT_DOUBLE = chr(0x201C), chr(0x201D)
EN_DASH, EM_DASH = chr(0x2013), chr(0x2014)
PRINTABLE = "".join(chr(code) for code in range(0x20, 0x7F))


@pytest.mark.parametrize(
    ("character", "plain"),
    [
        (LEFT_DOUBLE, '"'),
        (RIGHT_DOUBLE, '"'),
        (RIGHT_SINGLE, "'"),
        (EM_DASH, "--"),
        (LEFT_SINGLE, "'"),
        (EN_DASH, "-"),
        ("\t", " "),
        ("\n", " "),
        ("\r", " "),
    ],
)
def test_each_mark_the_ruling_names_folds_to_its_plain_form(character: str, plain: str) -> None:
    assert fold(f"a{character}b") == f"a{plain}b"


def test_a_line_end_of_two_characters_is_one_space() -> None:
    assert fold("one\r\ntwo") == "one two"
    assert fold("one\n\rtwo") == "one  two"


@pytest.mark.parametrize(
    ("character", "code"),
    [
        (chr(0xE9), "[U+00E9]"),
        (chr(0x1F600), "[U+1F600]"),
        (chr(0x07), "[U+0007]"),
        (chr(0x7F), "[U+007F]"),
        (chr(0xA0), "[U+00A0]"),
        (chr(0x2026), "[U+2026]"),
        (chr(0xFEFF), "[U+FEFF]"),
    ],
)
def test_any_other_character_is_its_code_in_uppercase_with_four_digits(
    character: str, code: str
) -> None:
    assert fold(f"x{character}y") == f"x{code}y"


def test_printable_ascii_is_kept_as_it_is() -> None:
    assert fold(PRINTABLE) == PRINTABLE


def test_every_recorded_quote_folds_to_ascii_and_changes_exactly_when_it_must() -> None:
    found: Counter[str] = Counter()
    quotes = 0
    changed = 0
    for label in LABELS:
        for quote in facts_v2(label).quotes.values():
            text = quote.anchor_text
            folded = fold(text)
            plain = all(" " <= character <= "~" for character in text)
            assert folded.isascii() and all(" " <= c <= "~" for c in folded)
            assert (folded == text) == plain
            found.update(f"U+{ord(c):04X}" for c in text if not " " <= c <= "~")
            quotes += 1
            changed += not plain
    assert (quotes, changed) == (45, 37)
    assert found == {"U+201C": 52, "U+201D": 52, "U+2019": 25, "U+2014": 2, "U+0009": 4}
