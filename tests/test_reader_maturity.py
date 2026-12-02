"""A maturity means debt (D83): a class whose text names none of the six kinds but states a
maturity is read as notes. A class that names a kind anywhere is read as before, so it never turns
a class beside common stock into a class removal. Credit Suisse's 25-NSE of 2008-09-30 is written
here by hand from the architect's quote of the SEC's live document."""

from __future__ import annotations

import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.removal import ClassReason
from listinglens.reader.classes import kind_of
from listinglens.reader.form25 import read_form25

CIK = Cik.parse(1053092)  # Credit Suisse
ACCESSION = AccessionNumber.parse("0001143313-08-000179")  # its 25-NSE of 2008-09-30
CREDIT_SUISSE_2008 = (
    "Five-Year Contingent Protection Securities linked to the S&P 500 Index, maturing September "
    "30, 2008"
)


def _form(description: str, box: str = "17 CFR 240.12d2-2(a)(2)") -> bytes:
    """A 25-NSE in the recorded XML shape; & is escaped in its bytes, as the SEC serves it."""
    escaped = description.replace("&", "&amp;")
    return (
        '<?xml version="1.0"?>\n<notificationOfRemoval>\n'
        "    <issuer><cik>0001053092</cik><entityName>CREDIT SUISSE AG</entityName></issuer>\n"
        f"    <descriptionClassSecurity>{escaped}</descriptionClassSecurity>\n"
        f"    <ruleProvision>{box}</ruleProvision>\n"
        "</notificationOfRemoval>\n"
    ).encode()


def test_credit_suisse_s_2008_class_is_notes() -> None:
    assert kind_of(CREDIT_SUISSE_2008) == ("notes", None)


def test_credit_suisse_s_2008_form_25_is_a_class_removal_quoted_as_decoded() -> None:
    body = _form(CREDIT_SUISSE_2008)
    assert b"S&amp;P 500" in body
    reading = read_form25(body, "primary_doc.xml", CIK, ACCESSION)
    assert (reading.effect, reading.not_read, reading.unread) == ("class_removal", None, ())
    assert [found.kind for found in reading.classes] == ["notes"]
    quote = reading.classes[0].quote
    assert quote.anchor_text == CREDIT_SUISSE_2008  # S&P, decoded by the text rules
    assert reading.provision is not None and reading.provision.provision == "12d2-2(a)(2)"


@pytest.mark.parametrize(
    "text",
    [
        "Senior Notes due 2030",
        "6.25% Senior Notes due 2026",
        "14.25% Reverse Convertible Notes Linked to Ford Motor Corporation, maturing April 29, "
        "2008",  # Credit Suisse's first 2008 Form 25, read by its head
    ],
)
def test_notes_named_by_the_head_are_notes_as_before(text: str) -> None:
    assert kind_of(text) == ("notes", None)


def test_common_stock_is_unchanged() -> None:
    assert kind_of("Common Stock") == ("common_equity", None)


@pytest.mark.parametrize(
    "text",
    [
        "Market-Linked Securities due December 4, 2034",
        "Callable Securities due on March 1, 2030",
        "Capital Securities due 2030",
        "Index Securities due June 2030",
        "Step-Up Securities that matures 2030",
        "Buffered Securities maturing in 2031",
    ],
)
def test_a_class_naming_no_kind_that_states_a_maturity_is_notes(text: str) -> None:
    assert kind_of(text) == ("notes", None)


@pytest.mark.parametrize(
    "text",
    [
        "Depositary Shares",  # no maturity
        "Gizmos",
        "Depositary Shares due to be exchanged",  # due with no date
        "Securities due 30 days after demand",
        "Securities due May",  # a month with no number
        "Nonmaturing Deposit Shares",  # not the whole word
        "Securities due 20300",  # not a four-digit year
        "Securities due 2030, Common Stock",  # a kind named after the head
    ],
)
def test_a_class_with_no_kind_and_no_maturity_or_a_kind_after_its_head_is_unknown(
    text: str,
) -> None:
    assert kind_of(text) == (None, "unknown_class")


def test_a_class_beside_common_stock_never_becomes_a_class_removal() -> None:
    reading = read_form25(
        _form("Securities due 2030, Common Stock"), "primary_doc.xml", CIK, ACCESSION
    )
    assert (reading.effect, reading.not_read) == ("not_read", "unknown_class")


@pytest.mark.parametrize(
    ("text", "why"),
    [
        ("Common Units, maturing 2030", "ambiguous_class"),  # ruling 9's units
        ("Class A Common Stock and Warrants due 2030", "ambiguous_class"),
        ("Securities maturing 2030 " + "x" * 300, "too_long"),
    ],
)
def test_a_head_naming_a_kind_or_a_class_too_long_is_read_as_before(
    text: str, why: ClassReason
) -> None:
    assert kind_of(text) == (None, why)
