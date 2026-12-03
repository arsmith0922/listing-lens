"""The 6-K notice reading as data (D84): exactly one of an outcome and a reason; a quote exactly
for a document read; and the quote held to this company, this filing and this document."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from listinglens.core.errors import InputValidationError
from listinglens.domain.citation import TextLocator
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.notice import NoticeOutcome, NoticeReading, NoticeUnread

CIK = Cik.parse(1705402)
FILING = AccessionNumber.parse("0001185185-26-004716")
OTHER = AccessionNumber.parse("0001185185-26-003430")
NAME = "agmhex99-1.htm"
REFUSED = (InputValidationError, ValidationError)


def quote(cik: Cik = CIK, accession: AccessionNumber = FILING, document: str = NAME) -> TextLocator:
    return TextLocator(
        cik=cik,
        accession_no=accession,
        document_name=document,
        section_label="Exchange notice",
        anchor_text="the Company did not meet",
        char_start=740,
        char_end=764,
    )


def reading(
    outcome: NoticeOutcome | None, not_read: NoticeUnread | None, found: TextLocator | None
) -> NoticeReading:
    return NoticeReading(
        cik=CIK,
        accession_no=FILING,
        document_name=NAME,
        text_rules="1",
        reading_rules="1",
        outcome=outcome,
        not_read=not_read,
        quote=found,
    )


def test_a_document_read_has_its_quote_and_one_unread_has_only_its_reason() -> None:
    assert reading("deficiency", None, quote()).outcome == "deficiency"
    assert reading("not_a_notice", None, quote()).quote == quote()
    assert reading(None, "no_phrase", None).not_read == "no_phrase"


@pytest.mark.parametrize(
    ("outcome", "not_read"), [(None, None), ("regained", "not_utf8"), ("not_a_notice", "not_text")]
)
def test_exactly_one_of_an_outcome_and_a_reason(
    outcome: NoticeOutcome | None, not_read: NoticeUnread | None
) -> None:
    with pytest.raises(REFUSED):
        reading(outcome, not_read, quote() if outcome else None)


def test_a_quote_exactly_for_a_document_read() -> None:
    with pytest.raises(REFUSED):
        reading("delisting_step", None, None)
    with pytest.raises(REFUSED):
        reading(None, "no_phrase", quote())


@pytest.mark.parametrize(
    "found",
    [
        quote(cik=Cik.parse(1935172)),
        quote(accession=OTHER),
        quote(document="agmh6k101226.htm"),
    ],
)
def test_the_quote_is_this_company_s_filing_and_document(found: TextLocator) -> None:
    with pytest.raises(REFUSED):
        reading("deficiency", None, found)


def test_the_reading_refuses_an_outcome_it_does_not_name() -> None:
    with pytest.raises(ValidationError):
        NoticeReading.model_validate(
            {
                "cik": CIK,
                "accession_no": FILING,
                "document_name": NAME,
                "text_rules": "1",
                "reading_rules": "1",
                "outcome": "mention",
                "not_read": None,
                "quote": quote(),
            }
        )
