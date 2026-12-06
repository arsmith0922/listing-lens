from __future__ import annotations

from typing import Final

from listinglens.core.errors import InputValidationError

# The reading window (D86): the start of a filing's main document, the only part the settling
# phrases are read in, and the part the settling recorder keeps. Bytes in, bytes out. The window is
# the whole body when it fits the budget. Otherwise it is the bytes up to and including the last cut
# point at or before the budget: a ">" in an HTML document, so no tag is cut, or a line end in a
# text document. Either is one byte that UTF-8 never uses inside a character, so no character is
# cut. With no cut point within the budget the window is empty, and nothing is read. The window of
# a window is the window of the body at the smaller budget, so a recording cut at its budget holds
# exactly what the reader's window takes from the whole document at any budget up to it.
HTML_SUFFIXES: Final = (".htm", ".html")


def is_html(name: str) -> bool:
    """Whether a main document is read as HTML: its name ends in .htm or .html, case ignored."""
    return name.casefold().endswith(HTML_SUFFIXES)


def window(body: bytes, budget: int, *, html: bool) -> bytes:
    """The body's start, at most budget bytes, cut after the last ">" (HTML) or line end."""
    if budget < 0:  # rfind would read a negative end as counted from the body's end
        raise InputValidationError(field="budget", value=str(budget))
    if len(body) <= budget:
        return body
    cut = body.rfind(b">" if html else b"\n", 0, budget)
    return b"" if cut < 0 else body[: cut + 1]
