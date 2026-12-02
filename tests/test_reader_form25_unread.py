"""Every class a Form 25 names that cannot be read is shown with its reason and its quote (D83):
in the form's order, each quote the text at its span in this filing's document, null only for a
class too long to quote, and not_read the first one's reason."""

from __future__ import annotations

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.removal import RemovalReading
from listinglens.reader.form25 import read_form25
from listinglens.reader.normalize import normalize

CIK = Cik.parse(1811210)
ACCESSION = AccessionNumber.parse("0001354457-21-001150")
NAME = "primary_doc.xml"


def _form(description: str) -> bytes:
    return (
        '<?xml version="1.0"?>\n<notificationOfRemoval><descriptionClassSecurity>'
        f"{description}</descriptionClassSecurity><ruleProvision>17 CFR 240.12d2-2(b)"
        "</ruleProvision></notificationOfRemoval>"
    ).encode()


def _read(description: str) -> tuple[RemovalReading, str]:
    body = _form(description)
    return read_form25(body, NAME, CIK, ACCESSION), normalize(body.decode(), xml=True).text


def test_each_class_not_read_beside_common_stock_is_quoted_in_order() -> None:
    reading, text = _read("Common Stock; Gizmos; Common Stock Purchase Warrants")
    assert (reading.effect, reading.not_read) == ("delisting", "unknown_class")
    assert [found.kind for found in reading.classes] == ["common_equity"]
    shown = [(u.reason, u.quote and u.quote.anchor_text) for u in reading.unread]
    assert shown == [
        ("unknown_class", "Gizmos"),
        ("ambiguous_class", "Common Stock Purchase Warrants"),
    ]
    for unread in reading.unread:
        assert unread.quote is not None
        assert text[unread.quote.char_start : unread.quote.char_end] == unread.quote.anchor_text
        assert (unread.quote.accession_no, unread.quote.document_name) == (ACCESSION, NAME)
        assert unread.quote.section_label == "Description of class of securities"
    starts = [u.quote.char_start for u in reading.unread if u.quote is not None]
    assert starts == sorted(starts)


def test_a_class_not_read_beside_warrants_is_not_read_and_quoted() -> None:
    reading, _ = _read("Warrants; Depositary Shares")
    assert (reading.effect, reading.not_read) == ("not_read", "unknown_class")
    assert [found.kind for found in reading.classes] == ["warrants"]
    assert [(u.reason, u.quote and u.quote.anchor_text) for u in reading.unread] == [
        ("unknown_class", "Depositary Shares")
    ]


def test_a_class_too_long_to_quote_is_shown_with_no_quote() -> None:
    reading, _ = _read("Gizmos " + "x" * 294)  # 301 characters
    assert (reading.effect, reading.not_read, reading.classes) == ("not_read", "too_long", ())
    assert [(u.reason, u.quote) for u in reading.unread] == [("too_long", None)]


def test_the_first_class_not_read_gives_not_read() -> None:
    reading, _ = _read("Common Units; Gizmos")
    assert [u.reason for u in reading.unread] == ["ambiguous_class", "unknown_class"]
    assert (reading.effect, reading.not_read) == ("not_read", "ambiguous_class")


def test_a_document_reason_has_no_class_not_read() -> None:
    reading = read_form25(b"<p>no form here</p>", "cover.htm", CIK, ACCESSION)
    assert (reading.effect, reading.not_read, reading.unread) == ("not_read", "no_class_field", ())
    unreadable = read_form25(b"%PDF", "scan.pdf", CIK, ACCESSION)
    assert (unreadable.not_read, unreadable.unread) == ("not_text", ())
