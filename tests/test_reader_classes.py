from __future__ import annotations

import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.removal import ClassFound, ClassReason, SecurityClass, UnreadClass
from listinglens.reader.classes import effect_of, head, kind_of, pieces, read_classes
from listinglens.reader.normalize import normalize
from listinglens.reader.quotes import Where
from tests.form25_oracles import LUCID_UNITS, LUCID_WARRANTS

# Which classes a description names (D81): the vocabulary, the head rule, the splits and the
# effect, on hand-built descriptions.
WHERE = Where(Cik.parse(1811210), AccessionNumber.parse("0001354457-21-001150"), "primary_doc.xml")


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("Common Stock", "common_equity"),
        ("Class A common shares", "common_equity"),
        ("Common Share", "common_equity"),
        ("Class A Ordinary Shares", "common_equity"),
        ("ordinary share", "common_equity"),
        ("American Depositary Shares", "common_equity"),
        ("American Depositary Share", "common_equity"),
        ("American Depositary Receipts", "common_equity"),
        ("ADSs", "common_equity"),
        ("ADS", "common_equity"),
        ("ADRs", "common_equity"),
        ("ADR", "common_equity"),
        ("warrant", "warrants"),
        ("Redeemable Warrants", "warrants"),
        ("unit", "units"),
        ("Units", "units"),
        ("Right", "rights"),
        ("rights", "rights"),
        ("6.25% Senior Notes due 2026", "notes"),
        ("note", "notes"),
        ("Convertible Debentures", "notes"),
        ("debenture", "notes"),
        ("iPath ETN", "notes"),
        ("VelocityShares ETNs", "notes"),
        ("Exchange-Traded Notes", "notes"),
        ("Series A Preferred Stock", "preferred"),
        ("preferred shares", "preferred"),
        ("Preferred Share", "preferred"),
        ("Preference Shares", "preferred"),
        ("preference share", "preferred"),
    ],
)
def test_each_kind_matches_whole_words_singular_or_plural_ignoring_case(
    text: str, kind: SecurityClass
) -> None:
    assert kind_of(text) == (kind, None)


@pytest.mark.parametrize(
    ("text", "why"),
    [
        ("Common Stock Purchase Warrants", "ambiguous_class"),
        ("Class A Common Stock and Warrants", "ambiguous_class"),
        ("Depositary Shares", "unknown_class"),  # they can represent preferred shares
        ("Shares of beneficial interest", "unknown_class"),
        ("Commonwealth Bonds", "unknown_class"),  # no whole word of a kind
        ("Warrantee Certificates", "unknown_class"),
        ("Gizmos", "unknown_class"),
        ("Common " + "x" * 300, "too_long"),
    ],
)
def test_a_class_naming_two_kinds_or_none_or_too_long_is_not_read(
    text: str, why: ClassReason
) -> None:
    assert kind_of(text) == (None, why)


@pytest.mark.parametrize(
    ("text", "named"),
    [
        ("Warrants, each exercisable for one share of Common Stock", "Warrants"),
        ("Units (each one share and one warrant)", "Units "),
        ("Rights to purchase common stock", "Rights "),
        ("Rights entitling holders to ordinary shares", "Rights "),
        ("Notes representing ordinary shares", "Notes "),
        ("Units consisting of common stock", "Units "),
        ("Warrants underlying common stock", "Warrants "),
        ("Warrants each for one share of Common Stock", "Warrants "),
        ("Warrants exercisable for Common Stock", "Warrants "),
        ("Preferred Stock; Common Stock", "Preferred Stock"),
        ("Common Stock", "Common Stock"),
    ],
)
def test_the_head_is_the_words_before_the_class_s_terms(text: str, named: str) -> None:
    assert head(text) == named


@pytest.mark.parametrize(("text", "kind"), [(LUCID_WARRANTS, "warrants"), (LUCID_UNITS, "units")])
def test_a_spac_s_warrants_or_units_alone_are_a_class_removal(text: str, kind: str) -> None:
    """Both name Class A Common Stock in their terms; neither is common equity (ruling 6)."""
    found = normalize(f"<p>{text}</p>", xml=False)
    read, unread = read_classes(found, (0, len(found.text)), WHERE)
    assert [c.kind for c in read] == [kind] and unread == []
    assert read[0].quote.anchor_text == text
    assert effect_of(read, unread) == ("class_removal", None)


def _pieces(markup: str, xml: bool = False) -> list[str]:
    found = normalize(markup, xml=xml)
    return [found.text[s:e] for s, e in pieces(found, (0, len(found.text)))]


def test_a_description_splits_at_semicolons_and_line_ends() -> None:
    assert _pieces("<p>Common Stock; Warrants</p><p>Units</p>") == [
        "Common Stock",
        "Warrants",
        "Units",
    ]


def test_a_comma_list_splits_only_when_each_part_names_one_kind() -> None:
    assert _pieces("<x>Class A Ordinary Shares, warrants, units</x>", xml=True) == [
        "Class A Ordinary Shares",
        "warrants",
        "units",
    ]
    assert _pieces("<x>Common Stock, $0.001 Par Value</x>", xml=True) == [
        "Common Stock, $0.001 Par Value"
    ]
    assert _pieces("<p>Class A Common Stock, par value $0.0001</p>") == [
        "Class A Common Stock, par value $0.0001"
    ]
    assert _pieces(f"<p>{LUCID_WARRANTS}</p>") == [LUCID_WARRANTS]  # its second part names none


def test_a_line_splits_at_its_elements_only_when_each_names_one_kind() -> None:
    lucid = f"<td><font>{LUCID_WARRANTS}</font> <font>{LUCID_UNITS}</font></td>"
    assert _pieces(lucid) == [LUCID_WARRANTS, LUCID_UNITS]
    assert _pieces("<p><b>Common Stock</b>, par value $0.01</p>") == [
        "Common Stock, par value $0.01"
    ]
    assert _pieces("<p><b>Class A</b> Common Stock</p>") == ["Class A Common Stock"]


def test_the_element_split_comes_before_the_comma_split() -> None:
    markup = "<p><font>Common Stock, $1 par</font> <font>Warrants, each for one share</font></p>"
    assert _pieces(markup) == ["Common Stock, $1 par", "Warrants, each for one share"]


def _read(markup: str) -> tuple[list[ClassFound], list[UnreadClass]]:
    found = normalize(markup, xml=False)
    return read_classes(found, (0, len(found.text)), WHERE)


def test_common_equity_among_other_classes_is_the_company_s_delisting() -> None:
    read, unread = _read("<p>Common Stock</p><p>Warrants</p>")
    assert effect_of(read, unread) == ("delisting", None)


def test_a_class_beside_common_equity_that_cannot_be_read_keeps_the_delisting_and_names_it() -> (
    None
):
    read, unread = _read("<p>Common Stock</p><p>Gizmos</p><p>Common Stock Purchase Warrants</p>")
    assert [c.kind for c in read] == ["common_equity"]
    assert [u.reason for u in unread] == ["unknown_class", "ambiguous_class"]
    assert effect_of(read, unread) == ("delisting", "unknown_class")  # the first in order


def test_a_class_not_read_beside_warrants_is_not_read_never_a_class_removal() -> None:
    read, unread = _read("<p>Warrants</p><p>Depositary Shares</p>")
    assert effect_of(read, unread) == ("not_read", "unknown_class")


def test_only_classes_of_other_kinds_are_a_class_removal() -> None:
    read, unread = _read("<p>Warrants; Units; Rights</p><p>Notes</p><p>Preferred Stock</p>")
    assert [c.kind for c in read] == ["warrants", "units", "rights", "notes", "preferred"]
    assert effect_of(read, unread) == ("class_removal", None)


def test_no_class_at_all_is_not_read() -> None:
    assert effect_of([], []) == ("not_read", "no_class_field")


def test_each_quote_is_its_class_at_its_span() -> None:
    found = normalize("<p>Common Stock;  Warrants </p>", xml=False)
    read, _ = read_classes(found, (0, len(found.text)), WHERE)
    assert [(c.quote.anchor_text, c.quote.char_start, c.quote.char_end) for c in read] == [
        ("Common Stock", 0, 12),
        ("Warrants", 14, 22),
    ]
    assert {c.quote.section_label for c in read} == {"Description of class of securities"}


@pytest.mark.parametrize(
    "text",
    ["Warrants each for one share of Common Stock", "Warrants exercisable for Common Stock"],
)
def test_warrants_on_common_stock_without_a_comma_are_warrants(text: str) -> None:
    assert kind_of(text) == ("warrants", None)


EQUITY_UNITS = (
    "Common Units",
    "Common Units representing limited partner interests",
    "Class A Common Units representing limited liability company interests",
    "Trust Units",
    "Units of Beneficial Interest",
    "Units representing limited partner interests",
)


@pytest.mark.parametrize("text", EQUITY_UNITS)
def test_units_that_may_be_the_company_s_equity_are_not_read(text: str) -> None:
    """Ruling 9: a partnership's, an LLC's or a trust's equity is often listed as units, so such
    units are ambiguous, never a class removal that would hide a delisting."""
    assert kind_of(text) == (None, "ambiguous_class")
    read, unread = _read(f"<p>{text}</p>")
    assert effect_of(read, unread) == ("not_read", "ambiguous_class")


def test_common_stock_beside_common_units_is_a_delisting_naming_the_units() -> None:
    read, unread = _read("<p>Common Stock; Common Units</p>")
    assert effect_of(read, unread) == ("delisting", "ambiguous_class")


@pytest.mark.parametrize(
    "text", [LUCID_UNITS, "Units, each consisting of one Class A ordinary share and one right"]
)
def test_a_spac_s_units_are_still_units(text: str) -> None:
    read, unread = _read(f"<p>{text}</p>")
    assert [c.kind for c in read] == ["units"]
    assert effect_of(read, unread) == ("class_removal", None)
