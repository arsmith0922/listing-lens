"""The auditor-change and going-concern readings as data (D87): exactly one of an outcome and a
reason, a quote exactly for a document read and held to its document, who ended the engagement
exactly for a change, whose words exactly for existing doubt, and an alleviation kept only beside
existing doubt. A filing's one reading per search comes from its documents read in rank order: the
first that decides, else the first-ranked document's reading (ruling 1)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from listinglens.core.errors import InputValidationError
from listinglens.domain.citation import PassageLocator
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.warning import (
    AuditorOutcome,
    AuditorReading,
    EndedBy,
    GoingConcernOutcome,
    GoingConcernReading,
    PassageUnread,
    SaidBy,
    filing_auditor,
    filing_going_concern,
)

CIK = Cik.parse(1808110)
FILING = AccessionNumber.parse("0001213900-24-074501")
OTHER = AccessionNumber.parse("0001213900-24-085560")
COVER, RELEASE = "ea0213040-6k_ddcenter.htm", "ea021304001ex99-1_ddcenter.htm"
REFUSED = (InputValidationError, ValidationError)


def quote(
    document: str = COVER, accession: AccessionNumber = FILING, start: int = 1152
) -> PassageLocator:
    return PassageLocator(
        cik=CIK,
        accession_no=accession,
        document_name=document,
        section_label="Auditor change",
        anchor_text="the Company dismissed KPMG",
        byte_start=0,
        byte_end=21691,
        char_start=start,
        char_end=start + 26,
    )


def auditor(
    outcome: AuditorOutcome | None,
    ended_by: EndedBy | None = None,
    not_read: PassageUnread | None = None,
    found: PassageLocator | None = None,
    document: str = COVER,
    accession: AccessionNumber = FILING,
) -> AuditorReading:
    return AuditorReading(
        cik=CIK,
        accession_no=accession,
        document_name=document,
        text_rules="1",
        reading_rules="1",
        outcome=outcome,
        ended_by=ended_by,
        not_read=not_read,
        quote=found,
    )


def concern(
    outcome: GoingConcernOutcome | None,
    said_by: SaidBy | None = None,
    not_read: PassageUnread | None = None,
    found: PassageLocator | None = None,
    alleviation: PassageLocator | None = None,
    document: str = COVER,
) -> GoingConcernReading:
    return GoingConcernReading(
        cik=CIK,
        accession_no=FILING,
        document_name=document,
        text_rules="1",
        reading_rules="1",
        outcome=outcome,
        said_by=said_by,
        not_read=not_read,
        quote=found,
        alleviation=alleviation,
    )


def test_an_auditor_reading_is_read_with_a_quote_or_unread_with_a_reason() -> None:
    assert auditor("change", "dismissed", found=quote()).ended_by == "dismissed"
    assert auditor("ratification", found=quote()).quote == quote()
    assert auditor(None, not_read="too_many_passages").quote is None
    with pytest.raises(REFUSED):  # both
        auditor("change", "dismissed", "no_phrase", quote())
    with pytest.raises(REFUSED):  # neither
        auditor(None)
    with pytest.raises(REFUSED):  # read with no quote
        auditor("no_change")
    with pytest.raises(REFUSED):  # unread with a quote
        auditor(None, not_read="not_utf8", found=quote())


def test_who_ended_it_is_given_exactly_for_a_change() -> None:
    with pytest.raises(REFUSED):
        auditor("change", found=quote())
    with pytest.raises(REFUSED):
        auditor("letter", "resigned", found=quote())
    with pytest.raises(REFUSED):
        auditor(None, "dismissed", "no_phrase")


def test_an_auditor_quote_is_from_this_filing_and_this_document() -> None:
    with pytest.raises(REFUSED):
        auditor("change", "dismissed", found=quote(document=RELEASE))
    with pytest.raises(REFUSED):
        auditor("change", "dismissed", found=quote(accession=OTHER))


def test_a_going_concern_reading_says_whose_words_exactly_for_existing_doubt() -> None:
    assert concern("existing", "auditor_report", found=quote()).said_by == "auditor_report"
    assert concern("hypothetical", found=quote()).said_by is None
    with pytest.raises(REFUSED):
        concern("existing", found=quote())
    with pytest.raises(REFUSED):
        concern("earlier_report", "auditor_report", found=quote())
    with pytest.raises(REFUSED):
        concern(None, not_read="no_phrase", found=quote())
    with pytest.raises(REFUSED):
        concern("no_doubt")


def test_an_alleviation_is_kept_only_beside_existing_doubt_and_apart_from_its_quote() -> None:
    kept = concern("existing", "company", found=quote(), alleviation=quote(start=4000))
    assert kept.alleviation == quote(start=4000)
    with pytest.raises(REFUSED):
        concern("alleviated", found=quote(), alleviation=quote(start=4000))
    with pytest.raises(REFUSED):
        concern("existing", "company", found=quote(), alleviation=quote())
    with pytest.raises(REFUSED):
        concern("existing", "company", found=quote(), alleviation=quote(document=RELEASE))


def test_a_filing_reads_on_until_a_document_decides() -> None:
    """Ruling 1: a cover that names the change only through its exhibit list reads no change, and
    the filing's release, read next, decides."""
    cover = auditor("no_change", found=quote())
    release = auditor("change", "dismissed", found=quote(document=RELEASE), document=RELEASE)
    assert filing_auditor([cover, release]) == release
    assert filing_auditor([release, cover]) == release
    letter = auditor("letter", found=quote(document=RELEASE), document=RELEASE)
    assert filing_auditor([cover, letter]) == cover  # none decides: the first-ranked stands
    unread = auditor(None, not_read="no_phrase")
    assert filing_auditor([unread, letter]) == unread


def test_a_filing_s_going_concern_reading_is_its_first_existing_doubt() -> None:
    first = concern("earlier_report", found=quote())
    doubt = concern("existing", "company", found=quote(document=RELEASE), document=RELEASE)
    assert filing_going_concern([first, doubt]) == doubt
    assert filing_going_concern([first]) == first


def test_a_filing_reading_takes_one_filing_s_documents() -> None:
    other = auditor("change", "dismissed", found=quote(accession=OTHER), accession=OTHER)
    with pytest.raises(REFUSED):
        filing_auditor([auditor("no_change", found=quote()), other])
    with pytest.raises(REFUSED):
        filing_auditor([])
    with pytest.raises(REFUSED):
        filing_going_concern([])
