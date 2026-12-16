from __future__ import annotations

from typing import Final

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
