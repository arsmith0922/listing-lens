"""D95: main_document on the parsed real index pages. Each of the five companies, settled by the
real settle step on its recorded window on its day, reads the file its record names, the one its
page types as the filing's form. Hacker Interstellar's F-1, whose record names its fee exhibit,
reads the file its page types F-1. The forms, dates and named files are copied from the records'
rows, and each main row from its page, at line 102 (105 on the F-1's page)."""

from __future__ import annotations

from typing import NamedTuple

import pytest

from listinglens.domain.company import CompanyRef, ResolvedCompany
from listinglens.domain.identifiers import Cik
from listinglens.domain.issuer import IssuerRecord
from listinglens.ingestion.payloads.index_page import parse_index_page
from listinglens.routes.document import (
    DocumentChoice,
    MainDocument,
    NotRead,
    Untyped,
    document_to_read,
    main_document,
)
from listinglens.tools.project_route import NOT_NEEDED
from listinglens.tools.settle_step import settle_step
from tests.conftest import RepositoryFactory
from tests.reading_stack import (
    CIKS,
    CUTOFF,
    index_page,
    page_routes,
    record_routes,
    window_routes,
)
from tests.routes_reads import to_read
from tests.routes_records import classify
from tests.settle_stack import RecordedDocuments
from tests.test_routes_document import by_hand
from tests.tools_stack import recorded_routes


class Read(NamedTuple):
    cutoff: str
    role: str
    accession: str
    form: str
    filed: str
    file_number: str
    effective_on: str | None
    document: str  # the record's named file, and the page's typed one


_RS, _FP = "registration_statement", "final_prospectus"
_DAY = CUTOFF.isoformat()
READS = {
    "cnfinance": Read(
        "2026-10-31",
        _FP,
        "0001193125-18-320893",
        "424B4",
        "2018-11-07",
        "333-226126",
        "2018-11-06",
        "d544187d424b4.htm",
    ),
    "ddc": Read(
        "2026-10-31",
        _FP,
        "0001213900-23-088829",
        "424B4",
        "2023-11-20",
        "333-272689",
        "2023-11-16",
        "f424b41123_ddc.htm",
    ),
    "hacker_interstellar": Read(
        _DAY,
        _RS,
        "0001213900-26-128116",
        "F-1/A",
        "2026-12-10",
        "333-293440",
        None,
        "ea0243202-22.htm",
    ),
    "jingrui_wang_pu": Read(
        _DAY,
        _RS,
        "0001104659-26-125497",
        "F-1/A",
        "2026-11-12",
        "333-298785",
        None,
        "tm2611036d2_f1a.htm",
    ),
    "guitar_group": Read(
        _DAY,
        _RS,
        "0001185185-26-005604",
        "F-1/A",
        "2026-11-25",
        "333-299847",
        None,
        "guitarf1a1111726.htm",
    ),
}


def company(stem: str) -> ResolvedCompany:
    cik = Cik.parse(CIKS[stem])
    return ResolvedCompany(cik=cik, issuer_name=stem, ref=CompanyRef(cik=cik))


def record(factory: RepositoryFactory, stem: str) -> IssuerRecord:
    """The company's record: the two listed companies over the recorded routes, the three in
    registration over their own recorded records."""
    repository, _ = factory(recorded_routes() | record_routes())
    return repository.issuer_record(company(stem))


def settled_on_window(factory: RepositoryFactory, stem: str) -> DocumentChoice | NotRead:
    """The classifier at the day, then the real settle step on the recorded windows, and the
    choice its own reads give."""
    found = classify(record(factory, stem), READS[stem].cutoff)
    documents = RecordedDocuments({**window_routes(), **page_routes()})
    done, step = settle_step(documents, company(stem), found, NOT_NEEDED, (), ())
    assert (done.outcome, done.route is not None and done.route.value) == (
        "route",
        "traditional_ipo",
    )
    return document_to_read(done, step.reads(), ())


def read_from_page(choice: DocumentChoice | NotRead) -> MainDocument | Untyped:
    assert isinstance(choice, DocumentChoice), choice
    accession = choice.filing.accession_no
    stem = next(stem for stem, number in CIKS.items() if number == choice.cik.value)
    listed = parse_index_page(index_page(stem, accession.dashed), "u", accession)
    return main_document(choice, listed)


def chosen(choice: DocumentChoice) -> tuple[object, ...]:
    on, filing = choice.effective_on, choice.filing
    return (
        choice.cutoff.isoformat(),
        choice.role,
        filing.accession_no.dashed,
        filing.form_type,
        filing.filed_date.isoformat(),
        choice.file_number,
        None if on is None else on.isoformat(),
        choice.named_document,
    )


@pytest.mark.parametrize("stem", list(READS))
def test_each_company_reads_the_file_its_record_names(
    repository_factory: RepositoryFactory, stem: str
) -> None:
    choice = settled_on_window(repository_factory, stem)
    found = read_from_page(choice)
    assert isinstance(choice, DocumentChoice) and isinstance(found, MainDocument), found
    assert chosen(choice) == tuple(READS[stem])
    assert (found.document, found.sequence, found.named_by_record) == (
        READS[stem].document,
        1,
        True,
    )


TRAP = "0001213900-26-015852"  # the F-1 of 2026-02-13, amended first on 2026-05-12
FEES = "ea024320208ex-fee_hacker.htm"


def test_the_f1s_typed_file_wins_over_the_fee_exhibit_its_record_names(
    repository_factory: RepositoryFactory,
) -> None:
    found = classify(record(repository_factory, "hacker_interstellar"), "2026-03-01")
    assert found.outcome == "candidates" and found.candidates is not None
    pairs = [
        (d.role, d.filing.accession_no.dashed, d.primary_document)
        for d in found.candidates.documents
    ]
    assert pairs == [(_RS, TRAP, FEES)]
    choice = to_read(by_hand(found))
    assert isinstance(choice, DocumentChoice)
    assert chosen(choice) == (
        "2026-03-01",
        _RS,
        TRAP,
        "F-1",
        "2026-02-13",
        "333-293440",
        None,
        FEES,
    )
    read = read_from_page(choice)
    assert isinstance(read, MainDocument), read
    assert (read.document, read.sequence, read.named_by_record) == ("ea0243202-08.htm", 1, False)
