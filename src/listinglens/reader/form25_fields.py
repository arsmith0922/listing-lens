from __future__ import annotations

from typing import Final

from listinglens.domain.removal import Provision
from listinglens.reader.normalize import Normalized, Span, element_span

# Where a Form 25 holds its class and its rule box (D81), as the recorded forms show them.
#
# An exchange's 25-NSE is an XML form, notificationOfRemoval: its descriptionClassSecurity and its
# ruleProvision, each found exactly once under the root, by the lowercased names html.parser
# gives them. Its ruleProvision is one value, read only when it is exactly one of the six.
#
# An issuer's Form 25 is an HTML cover: the class is the lines between the line of the address
# label and the line of "(Description of class of securities)", each label found exactly once and
# in that order. The address label is matched up to, never including, the apostrophe of
# "Issuer's", which Lucid's form sets as a curly quote. Its boxes are six lines, each beginning
# with a mark and a space and then its opening; the marks are set in Wingdings, where U+00A8
# draws an empty box and x a boxed x. A box is read only when all six carry one of those marks
# and exactly one is marked. Every other mark (another Wingdings letter or a Unicode box) is not
# read, and then the provision is null: a known limit.
ROOT: Final = "notificationofremoval"
XML_CLASS: Final = (ROOT, "descriptionclasssecurity")
XML_BOX: Final = (ROOT, "ruleprovision")
ADDRESS_LABEL: Final = (
    "(Address, including zip code, and telephone number, including area code, of Issuer"
)
CLASS_LABEL: Final = "(Description of class of securities)"
PROVISIONS: Final[tuple[Provision, ...]] = (
    "12d2-2(a)(1)",
    "12d2-2(a)(2)",
    "12d2-2(a)(3)",
    "12d2-2(a)(4)",
    "12d2-2(b)",
    "12d2-2(c)",
)
CITED: Final[dict[Provision, str]] = {p: f"17 CFR 240.{p}" for p in PROVISIONS}
OPENINGS: Final[dict[Provision, str]] = {
    p: f"Pursuant to {CITED[p]}" if p in ("12d2-2(b)", "12d2-2(c)") else CITED[p]
    for p in PROVISIONS
}
EMPTY_MARK: Final = chr(0xA8)  # a diaeresis, which Wingdings draws as an empty box
MARKED: Final = frozenset({"x", "X"})  # Wingdings draws x as a boxed x
SECTION: Final = "Rule provision relied upon"


def xml_class(normalized: Normalized) -> Span | None:
    """The XML form's class description, under its one root."""
    if sum(1 for path in normalized.paths if path == (ROOT,)) != 1:
        return None
    return element_span(normalized, XML_CLASS)


def xml_box(normalized: Normalized) -> tuple[Provision, Span] | None:
    """The XML form's rule provision, when its value is exactly one of the six."""
    if sum(1 for path in normalized.paths if path == (ROOT,)) != 1:
        return None
    span = element_span(normalized, XML_BOX)
    if span is None:
        return None
    value = normalized.text[span[0] : span[1]]
    return next(((p, span) for p in PROVISIONS if CITED[p] == value), None)


def html_class(normalized: Normalized) -> Span | None:
    """The lines between the address label's line and the class label's line."""
    text = normalized.text
    if text.count(ADDRESS_LABEL) != 1 or text.count(CLASS_LABEL) != 1:
        return None
    after = text.find("\n", text.index(ADDRESS_LABEL))
    before = text.rfind("\n", 0, text.index(CLASS_LABEL))
    if after < 0 or before <= after:
        return None
    return after + 1, before


def _lines(text: str) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    start = 0
    for line in text.split("\n"):
        found.append((start, line))
        start += len(line) + 1
    return found


def html_box(normalized: Normalized) -> tuple[Provision, Span] | None:
    """The one marked box of the six, and its whole line from its mark."""
    lines = _lines(normalized.text)
    marked: list[tuple[Provision, Span]] = []
    for provision in PROVISIONS:
        opening = f" {OPENINGS[provision]}"
        hits = [(at, line) for at, line in lines if line[1:].startswith(opening)]
        if len(hits) != 1:
            return None
        at, line = hits[0]
        if line[0] != EMPTY_MARK and line[0] not in MARKED:
            return None
        if line[0] in MARKED:
            marked.append((provision, (at, at + len(line))))
    return marked[0] if len(marked) == 1 else None
