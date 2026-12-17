from __future__ import annotations

import re
from typing import Final

from listinglens.core.errors import LinkRefused
from listinglens.memo.quotes import PassageQuote, TextQuote
from listinglens.memo.render_sources import check_link, filing_index

# The link from a quoted flag to the document its quote is from (D88, commit 5c): the SEC archive
# address of the quote's own document, built only from the quote's validated fields, and a text
# fragment that asks the browser to scroll to the quote and highlight it. A browser that cannot
# match the fragment opens the document at its top. The quote is untrusted text and this is the
# only place it enters an address, so every character but an ASCII letter or digit is written as
# its UTF-8 bytes in uppercase hex, and the whole link is checked again. The fragment is built from
# the quote as the tool gave it, never from the text's fold, since the documents hold the curly
# marks the fold straightens. Its words never cross a tab or a line end, where the reader joined
# two parts of a document (AGM Group's "(i)" in its own table cell, before "On ...").
WORDS: Final = 5  # the opening words and the closing words of a fragment
DIRECTIVE: Final = ":~:text="
_BREAKS: Final = re.compile(r"[\t\n\r]")
_TERM: Final = r"(?:[A-Za-z0-9]|%[0-9A-F]{2})+"
_FRAGMENT: Final = re.compile(f":~:text={_TERM}(?:,{_TERM})?")


def document_link(quote: TextQuote | PassageQuote) -> str:
    """The quote's own document on the SEC archive: its filing's index, then the document's name.
    The quote's DocumentName (memo/quotes.py) owns the name's form, and check_link checks the whole
    address."""
    index = filing_index("quote", quote.cik, quote.accession_no)
    return check_link("quote", index + quote.document_name)


def encode(text: str) -> str:
    """Each character but an ASCII letter or digit as its UTF-8 bytes, each a % and two uppercase
    hex digits, so a space, a comma, a hyphen and an ampersand are always encoded."""
    try:
        return "".join(
            char
            if char.isascii() and char.isalnum()
            else "".join(f"%{byte:02X}" for byte in char.encode("utf-8"))
            for char in text
        )
    except UnicodeEncodeError:
        raise LinkRefused("quote", "a quote with a character UTF-8 cannot write") from None


def _pieces(text: str) -> list[list[str]]:
    """The quote's parts between tabs and line ends, each as its words, the empty ones dropped."""
    split = ([word for word in piece.split(" ") if word] for piece in _BREAKS.split(text))
    return [words for words in split if words]


def text_fragment(text: str) -> str:
    """The first WORDS words of the first part that has that many, a comma, and the last WORDS
    words of the last such part. One such part of at most twice WORDS words stands alone, and so
    does the longest part (the first of equals) when no part has WORDS words."""
    pieces = _pieces(text)
    if not pieces:
        raise LinkRefused("quote", "a quote with no word")
    long = [words for words in pieces if len(words) >= WORDS]
    if not long:
        terms = [max(pieces, key=len)]
    elif len(long) == 1 and len(long[0]) <= 2 * WORDS:
        terms = [long[0]]
    else:
        terms = [long[0][:WORDS], long[-1][-WORDS:]]
    return DIRECTIVE + ",".join(encode(" ".join(words)) for words in terms)


def check_quote_link(kind: str, url: str) -> str:
    """The link itself if its address passes check_link and its fragment is exactly a text
    fragment of one or two terms of ASCII letters, digits and uppercase escapes, nothing more."""
    address, mark, fragment = url.partition("#")
    if not mark or _FRAGMENT.fullmatch(fragment) is None:
        raise LinkRefused(kind, "a quote link whose fragment is not a checked text fragment")
    check_link(kind, address)
    return url


def quote_link(document: str, quote: str) -> str:
    """A quoted flag's link: its document, then the fragment that highlights its quote, checked."""
    return check_quote_link("quote", f"{document}#{text_fragment(quote)}")
