"""D94: which document the reader reads. Only a settled traditional IPO is read (Austin's decisions
of 2026-12-19): its entry's final prospectus when its candidate set has one, else its registration
statement, as of the result's cutoff. Every other result is not read, for the first of the closed
reasons that holds. The oracles are written by hand from the raw rows (tests/document_oracles.py).
A result is settled here by hand, on a use of a calibrated phrase in the registration statement,
never in the document under test."""

from __future__ import annotations

from datetime import date

import pytest

from listinglens.core.errors import InputValidationError
from listinglens.domain.company import CompanyRef, ResolvedCompany
from listinglens.domain.filing import FilingRef
from listinglens.domain.identifiers import Cik
from listinglens.domain.issuer import IssuerRecord
from listinglens.domain.pathway import Pathway
from listinglens.routes.document import DocumentChoice, NotRead, document_to_read, role_document
from listinglens.routes.models import RouteResult
from listinglens.routes.settle import settled
from tests.conftest import RepositoryFactory
from tests.document_oracles import AGM_GROUP, FILE_NUMBERS, IPOS, NOT_READ, ROWS, RS, XIAO_I, Pick
from tests.issuer_support import RECORDED
from tests.notice_stack import NOTICE_CIKS
from tests.routes_records import (
    FORM25,
    classify,
    counterparty,
    hand,
    reading_of,
    row,
    run_as_served,
)
from tests.routes_support import candidates, cited, document, match, settlement
from tests.settle_stack import SETTLE_CIKS
from tests.settle_step_oracles import ANSWERS
from tests.test_routes_settle import reads_of
from tests.tools_stack import recorded_routes

TOOL_DAY = "2026-10-31"
PHRASES = {
    Pathway.TRADITIONAL_IPO: "this is an initial public offering",
    Pathway.DIRECT_LISTING: "not being underwritten by any investment bank",
}
DIRECT = {"coinbase", "spotify", "amplitude"}  # each settled by D86 as a direct listing


def cik_of(stem: str) -> Cik:
    return Cik.parse((RECORDED | NOTICE_CIKS | SETTLE_CIKS)[stem])


def record(factory: RepositoryFactory, stem: str) -> IssuerRecord:
    """A recorded company's record over the recorded routes, the four recorded with the
    notices and the settling documents included."""
    repository, _ = factory(recorded_routes())
    cik = cik_of(stem)
    return repository.issuer_record(
        ResolvedCompany(cik=cik, issuer_name=stem, ref=CompanyRef(cik=cik))
    )


def by_hand(result: RouteResult, route: Pathway = Pathway.TRADITIONAL_IPO) -> RouteResult:
    """The result settled on one use of the route's calibrated phrase in the file the registration
    statement's row names, as the settle step would settle it."""
    assert result.candidates is not None
    (statement,) = [d for d in result.candidates.documents if d.role == "registration_statement"]
    assert statement.primary_document is not None
    phrase = PHRASES[route]
    found = settlement(route, phrase, match(statement.filing, phrase, statement.primary_document))
    done = settled(result, reads_of(result.candidates), (), [found])
    assert (done.outcome, done.route) == ("route", route)
    return done


def served(factory: RepositoryFactory, stem: str) -> RouteResult:
    """The route as the tool answers it on the tool day before its settle step: the IPO header,
    the Form 25 readings and Lotus's counterparty where its answers use them."""
    if stem in NOTICE_CIKS or stem in SETTLE_CIKS:  # neither has a Form 25 or an IPO header
        return classify(record(factory, stem), TOOL_DAY)
    if stem == "lotus":
        return classify(record(factory, stem), TOOL_DAY, counterparty(factory, TOOL_DAY))
    readings = [reading_of(stem)] if stem in FORM25 else []
    return run_as_served(factory, stem, TOOL_DAY, readings)


def expected(stem: str, cutoff: str, pick: Pick) -> tuple[object, ...]:
    form, filed, named = ROWS[pick.accession]
    number = FILE_NUMBERS[stem]
    return (
        cik_of(stem),
        cutoff,
        number,
        pick.role,
        pick.accession,
        form,
        filed,
        named,
        pick.effective_on,
    )


def seen(choice: DocumentChoice | NotRead) -> tuple[object, ...]:
    assert isinstance(choice, DocumentChoice), choice
    assert choice.route == Pathway.TRADITIONAL_IPO
    filing, on = choice.filing, choice.effective_on
    return (
        choice.cik,
        choice.cutoff.isoformat(),
        choice.file_number,
        choice.role,
        filing.accession_no.dashed,
        filing.form_type,
        filing.filed_date.isoformat(),
        choice.named_document,
        None if on is None else on.isoformat(),
    )


def not_read(result: RouteResult, reason: str) -> NotRead:
    return NotRead.model_validate(
        {"cik": result.cik, "cutoff": result.cutoff, "reason": reason, "filing": None}
    )


@pytest.mark.parametrize("stem", list(IPOS))
def test_each_traditional_ipo_reads_its_entrys_final_prospectus(
    repository_factory: RepositoryFactory, stem: str
) -> None:
    pick, result = IPOS[stem], served(repository_factory, stem)
    assert document_to_read(result) == not_read(result, "not_settled")
    assert result.candidates is not None
    assert role_document(result.candidates).filing.accession_no.dashed == pick.accession
    done = by_hand(result)
    if stem in ANSWERS:  # settled as the tool settles it, the stage unchanged
        assert (done.outcome, done.route, done.stage) == ANSWERS[stem][:3]
    assert seen(document_to_read(done)) == expected(stem, TOOL_DAY, pick)


@pytest.mark.parametrize("stem", list(NOT_READ))
def test_every_other_recorded_company_is_not_read_for_its_reason(
    repository_factory: RepositoryFactory, stem: str
) -> None:
    result = served(repository_factory, stem)
    if stem in DIRECT:
        result = by_hand(result, Pathway.DIRECT_LISTING)
    assert (result.outcome, result.route, result.stage) == ANSWERS[stem][:3]
    assert document_to_read(result) == not_read(result, NOT_READ[stem])


@pytest.mark.parametrize("cutoff", list(XIAO_I))
def test_xiao_i_through_its_registration_reads_the_document_of_each_day(
    repository_factory: RepositoryFactory, cutoff: str
) -> None:
    pick, result = XIAO_I[cutoff], classify(record(repository_factory, "aixi"), cutoff)
    if pick is None:
        assert document_to_read(result) == not_read(result, "no_entry")
        return
    assert document_to_read(result) == not_read(result, "not_settled")
    assert seen(document_to_read(by_hand(result))) == expected("aixi", cutoff, pick)


@pytest.mark.parametrize("cutoff", list(AGM_GROUP))
def test_agm_group_reads_amendment_7_until_its_424b4_whatever_its_424b3(
    repository_factory: RepositoryFactory, cutoff: str
) -> None:
    result = classify(record(repository_factory, "agmh"), cutoff)
    assert document_to_read(result) == not_read(result, "not_settled")
    assert seen(document_to_read(by_hand(result))) == expected("agmh", cutoff, AGM_GROUP[cutoff])


def test_a_document_filed_after_the_cutoff_is_refused(
    repository_factory: RepositoryFactory,
) -> None:
    done = by_hand(served(repository_factory, "aixi"))
    early = RouteResult.model_validate({**dict(done), "cutoff": date(2023, 3, 12)})
    with pytest.raises(InputValidationError) as refused:
        document_to_read(early)
    assert (refused.value.field, refused.value.value) == ("cutoff", "2023-03-12")


def test_a_traditional_ipo_without_its_candidate_set_is_refused(
    repository_factory: RepositoryFactory,
) -> None:
    done = by_hand(served(repository_factory, "aacg"))
    bare = RouteResult.model_validate({**dict(done), "candidates": None, "settled_by": ()})
    with pytest.raises(InputValidationError) as refused:
        document_to_read(bare)
    assert refused.value.field == "candidates"


def test_role_document_refuses_a_set_with_neither_role_or_a_role_twice(
    repository_factory: RepositoryFactory,
) -> None:
    merger = classify(record(repository_factory, "lotus"), TOOL_DAY)  # no counterparty: merger set
    assert merger.candidates is not None and merger.candidates.why == "merger_partner_unknown"
    with pytest.raises(InputValidationError) as neither:
        role_document(merger.candidates)
    assert (neither.value.field, neither.value.value) == ("documents", "merger_partner_unknown")
    twice = candidates(
        "offering_forms_alike",
        document("registration_statement", cited(1, "S-1", "2020-01-02")),
        document("final_prospectus", cited(2, "424B4", "2020-03-02")),
        document("final_prospectus", cited(3, "424B4", "2020-03-03")),
    )
    with pytest.raises(InputValidationError) as repeated:
        role_document(twice)
    assert (repeated.value.field, repeated.value.value) == ("documents", "final_prospectus")


def hand_read(rows: tuple[FilingRef, ...], cutoff: str) -> tuple[object, ...]:
    """A hand-built company at the cutoff, settled by hand. It gives the reason nothing is read,
    which its unsettled result gives too, or the choice as its role, accession, file number and
    effective day, its unsettled result then not_settled."""
    result = classify(hand(*rows), cutoff)
    found = document_to_read(by_hand(result))
    if isinstance(found, NotRead):
        assert document_to_read(result) == not_read(result, found.reason)
        return (found.reason,)
    assert document_to_read(result) == not_read(result, "not_settled")
    on = None if found.effective_on is None else found.effective_on.isoformat()
    return (found.role, found.filing.accession_no.dashed, found.file_number, on)


# Jingrui Wang Pu's shape: a first registration never effective and never withdrawn, an SEC STAFF
# ACTION row, then a second registration. With no findings given (D96), only an RW ends one.
JINGRUI = (
    row(1, "F-1", "2025-03-18", "333-1", doc="s1.htm"),
    row(2, "F-1/A", "2025-05-02", "333-1", doc="s2.htm"),
    row(3, "F-1/A", "2025-06-03", "333-1", doc="s3.htm"),
    row(4, "SEC STAFF ACTION", "2026-07-10", "333-1"),
    row(5, "F-1", "2026-09-08", "333-2", doc="s5.htm"),
    row(6, "F-1/A", "2026-11-12", "333-2", doc="s6.htm"),
)
# Unitrend's shape: effective, a post-effective amendment and its EFFECT, withdrawn after
# effectiveness, then a new registration the next day.
UNITREND = (
    row(1, "F-1", "2024-06-27", "333-1", doc="s1.htm"),
    row(2, "F-1/A", "2025-08-29", "333-1", doc="s2.htm"),
    row(3, "8-A12B", "2025-09-11", "001-1"),
    row(4, "EFFECT", "2025-09-15", "333-1", items="F-1,,2025-09-15 16:00:00"),
    row(5, "POS AM", "2025-10-01", "333-1"),
    row(6, "EFFECT", "2025-10-06", "333-1", items="POS AM,0001234567-25-000005,2025-10-06"),
    row(7, "RW", "2026-01-21", "333-1"),
    row(8, "F-1", "2026-01-22", "333-2", doc="s8.htm"),
    row(9, "F-1/A", "2026-10-23", "333-2", doc="s9.htm"),
)
WITHDRAWN = (
    row(1, "S-1", "2024-01-02", "333-1", doc="s1.htm"),
    row(2, "S-1/A", "2024-02-01", "333-1", doc="s2.htm"),
    row(3, "RW", "2024-06-03", "333-1"),
)


@pytest.mark.parametrize(
    ("cutoff", "read"),
    [
        ("2026-07-09", (RS, "0001234567-25-000003", "333-1", None)),
        ("2026-07-10", (RS, "0001234567-25-000003", "333-1", None)),
        ("2026-09-08", (RS, "0001234567-26-000005", "333-2", None)),
        ("2026-11-12", (RS, "0001234567-26-000006", "333-2", None)),
    ],
)
def test_two_registrations_neither_effective_read_the_latest(
    cutoff: str, read: tuple[object, ...]
) -> None:
    assert hand_read(JINGRUI, cutoff) == read


@pytest.mark.parametrize(
    ("cutoff", "read"),
    [
        ("2025-12-01", (RS, "0001234567-25-000002", "333-1", "2025-09-15")),
        ("2026-01-21", ("entry_withdrawn",)),
        ("2026-01-22", (RS, "0001234567-26-000008", "333-2", None)),
        ("2026-10-23", (RS, "0001234567-26-000009", "333-2", None)),
    ],
)
def test_a_registration_withdrawn_after_effectiveness_gives_way_to_the_next(
    cutoff: str, read: tuple[object, ...]
) -> None:
    assert hand_read(UNITREND, cutoff) == read


def test_a_withdrawn_entry_is_never_read_settled_or_not() -> None:
    result = classify(hand(*WITHDRAWN), "2024-12-31")
    assert document_to_read(result) == not_read(result, "entry_withdrawn")
    assert document_to_read(by_hand(result)) == not_read(result, "entry_withdrawn")
