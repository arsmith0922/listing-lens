from __future__ import annotations

import html
import unicodedata
from typing import Final

from listinglens.core.errors import RenderRefused

# The fold of a quote for the plain text (D88, ruling 2): the curly quotation marks and the two
# dashes become their plain forms, a tab or a line end (LF, CR, or CR LF as one) a space, and any
# other character outside printable ASCII its code, [U+XXXX] in uppercase hexadecimal with at least
# four digits. The text is ASCII, so a quote's characters survive as plain marks or as their codes.
FOLDS: Final = {
    chr(0x2018): "'",
    chr(0x2019): "'",
    chr(0x201C): '"',
    chr(0x201D): '"',
    chr(0x2013): "-",
    chr(0x2014): "--",
    "\t": " ",
    "\n": " ",
    "\r": " ",
}


def fold(text: str) -> str:
    """The quote as plain ASCII, by the fold."""
    pieces = []
    for character in text.replace("\r\n", "\n"):
        if character in FOLDS:
            pieces.append(FOLDS[character])
        elif " " <= character <= "~":
            pieces.append(character)
        else:
            pieces.append(f"[U+{ord(character):04X}]")
    return "".join(pieces)


def page_escape(text: str) -> str:
    """A quote for the page (D88, ruling 2 and the commit 5 ruling 6): a tab or a line end as a
    space, any other control character refused, then html.escape with quotes, then each character
    above U+007F as a numeric character reference in uppercase hexadecimal."""
    spaced = text.replace("\r\n", " ").replace("\t", " ").replace("\n", " ").replace("\r", " ")
    if any(unicodedata.category(character) == "Cc" for character in spaced):
        raise RenderRefused("quote", "a control character in a quote")
    return "".join(c if ord(c) < 0x80 else f"&#x{ord(c):X}\x3b" for c in html.escape(spaced))
