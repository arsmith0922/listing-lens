"""classify_pathway's settle step (D86): each recorded company on the tool day as its hand oracle;
each document failure shown by its kind, never settling; nothing read when the IPO header failed
or a Form 25 was not read as a delisting or a class removal, or when the reason has no calibrated
phrase; the blocking phrase, two routes, and a provisional phrase on hand-built documents; and
any other error not caught."""

from __future__ import annotations

from pathlib import Path

import pytest

from listinglens.core.errors import AllowlistReason, AllowlistViolation, IngestionError
from listinglens.domain.company import CompanyRef, ResolvedCompany
from listinglens.domain.pathway import Pathway
from listinglens.domain.removal import Effect
from listinglens.routes.models import RouteResult
from listinglens.tools.args import ClassifyPathwayArgs
from listinglens.tools.models_removal import Form25Status
from listinglens.tools.models_settle import SettlementView
from listinglens.tools.project_route import NOT_NEEDED, Form25Lookup, Lookup, failure_kind
from listinglens.tools.project_settle import settlement_view
from listinglens.tools.settle_step import settle_step
from tests import settling_oracles as o
from tests.conftest import RepositoryFactory
from tests.issuer_support import RECORDED
from tests.routes_records import classify, hand, row, run
from tests.routes_support import HAND
from tests.settle_stack import SETTLE_CIKS, RecordedDocuments, filed, settle_urls
from tests.settle_step_oracles import ANSWERS
from tests.test_routes_removals import reading
from tests.test_tools_route_projection import TODAY, company_of
from tests.test_tools_route_views import FAILURES
from tests.tools_stack import recorded_service

EVERY = RECORDED | SETTLE_CIKS
CANDIDATES = [stem for stem, answer in ANSWERS.items() if answer.status == "read"]


@pytest.mark.parametrize("stem", list(ANSWERS))
def test_each_company_on_the_tool_day_is_its_oracle(tmp_path: Path, stem: str) -> None:
    answer = ANSWERS[stem]
    with recorded_service(tmp_path) as (service, _, _):
        result = service.classify_pathway(ClassifyPathwayArgs(cik=str(EVERY[stem])))
    route = None if result.route is None else result.route.value
    assert (result.outcome, route, result.stage) == answer[:3]
    settlement = result.settlement
    assert settlement.status == answer.status
    assert (settlement.text_rules, settlement.reading_rules) == (
        ("1", "1") if answer.status == "read" else (None, None)
    )
    settled = None if settlement.settled is None else settlement.settled.value
    assert settled == (answer.route if answer.status == "read" else None)
    names: dict[str | None, str] = {d.filing: d.name for d in o.DOCUMENTS if d.stem == stem}
    shown = []
    for document in settlement.documents:
        assert (document.status, document.error, document.not_read) == ("read", None, None)
        assert document.document == names[document.filing.accession_no]
        for found in document.found:
            assert found.status == "calibrated" and found.quote.section_label == "Settling phrase"
            (match,) = [
                m
                for d in o.DOCUMENTS
                if d.filing == document.filing.accession_no
                for m in d.matches
                if m.quoted == found.quote.char_start
            ][:1]
            assert found.quote.anchor_text == match.quote
        shown.append(
            (
                document.filing.accession_no,
                *((f.route.value, f.phrase, f.uses, f.quote.char_start) for f in document.found),
            )
        )
    expected = [
        (s.filing, *(() if s.route is None else ((s.route, s.phrase, s.uses, s.quoted),)))
        for s in answer.documents
    ]
    assert shown == expected
    if settled is not None:  # the set it settled is kept
        assert result.candidates is not None and settlement.settled in result.candidates.routes


def offering(factory: RepositoryFactory) -> RouteResult:
    """Coinbase's route layer answer on the tool day: candidates, two documents."""
    return run(factory, "coinbase", TODAY)


def step(
    found: RouteResult,
    overrides: dict[str, bytes | IngestionError] | None = None,
    ipo: Lookup = NOT_NEEDED,
    form25: tuple[Form25Lookup, ...] = (),
    company: ResolvedCompany | None = None,
) -> tuple[RouteResult, SettlementView, list[str]]:
    """The step with no earlier statement to go back to: no document here is stepped over."""
    documents = RecordedDocuments(overrides)
    who = company_of("coinbase") if company is None else company
    done, made = settle_step(documents, who, found, ipo, form25, ())
    return done, settlement_view(made), documents.requested


# Each filing's index page, then the document it types (D97).
COINBASE = [
    url for d in o.DOCUMENTS if d.stem == "coinbase" for url in settle_urls("coinbase", d.filing)
]
MAIN = COINBASE[1::2]  # the two documents


@pytest.mark.parametrize("which", [0, 1], ids=["registration", "final"])
@pytest.mark.parametrize(("error", "kind"), FAILURES, ids=[kind for _, kind in FAILURES])
def test_a_document_that_fails_is_shown_by_its_kind_and_nothing_settles(
    repository_factory: RepositoryFactory, error: IngestionError, kind: str, which: int
) -> None:
    found = offering(repository_factory)
    done, view, requested = step(found, {MAIN[which]: error})
    assert done == found and view.settled is None  # one unread document: candidates (ruling 3)
    assert requested == COINBASE  # the other is still read
    failed, other = view.documents[which], view.documents[1 - which]
    assert (failed.status, failed.error, failed.not_read) == ("unavailable", kind, None)
    assert failed.found == ()
    assert other.status == "read" and [f.route for f in other.found] == [Pathway.DIRECT_LISTING]
    assert failure_kind(error) == kind


def test_both_documents_failing_are_both_shown(repository_factory: RepositoryFactory) -> None:
    error = FAILURES[3][0]
    done, view, requested = step(offering(repository_factory), dict.fromkeys(MAIN, error))
    assert [d.status for d in view.documents] == ["unavailable", "unavailable"]
    assert view.status == "read" and view.settled is None and done.outcome == "candidates"
    assert requested == COINBASE


@pytest.mark.parametrize(
    ("body", "why"),
    [(b"\xff\xfe<p>x</p>", "not_utf8"), (b"<html></html>", "no_text")],
    ids=["not_utf8", "no_text"],
)
def test_a_document_that_cannot_be_read_is_not_read_with_its_reason(
    repository_factory: RepositoryFactory, body: bytes, why: str
) -> None:
    done, view, _ = step(offering(repository_factory), {MAIN[1]: body})
    assert [(d.status, d.not_read) for d in view.documents] == [("read", None), ("not_read", why)]
    assert done.outcome == "candidates" and view.settled is None


def test_an_error_outside_the_seven_kinds_is_not_caught(
    repository_factory: RepositoryFactory,
) -> None:
    refused = AllowlistViolation("example.com", "https://example.com/", AllowlistReason.HOST)
    with pytest.raises(AllowlistViolation):
        step(offering(repository_factory), {MAIN[0]: refused})


def test_a_failed_ipo_header_withholds_reading(repository_factory: RepositoryFactory) -> None:
    found = offering(repository_factory)
    statement = found.events[0].filing
    done, view, requested = step(found, ipo=Lookup(statement, error=FAILURES[3][0]))
    assert (done, view.status, view.documents, requested) == (found, "withheld", (), [])
    _, read, asked = step(found, ipo=Lookup(statement))  # read: nothing withheld
    assert read.status == "read" and asked == COINBASE


@pytest.mark.parametrize(
    ("status", "effect", "withheld"),
    [
        ("read", "delisting", False),
        ("read", "class_removal", False),
        ("read", "not_read", True),
        ("unavailable", None, True),
        ("no_document", None, True),
        ("limit_reached", None, True),
    ],
)
def test_a_form_25_not_read_as_a_delisting_or_class_removal_withholds_reading(
    repository_factory: RepositoryFactory,
    status: Form25Status,
    effect: Effect | None,
    withheld: bool,
) -> None:
    found = offering(repository_factory)
    filing = found.events[-1].filing
    given = None if effect is None else reading(filing.accession_no, effect, filing.cik)
    error = FAILURES[0][0] if status == "unavailable" else None
    lookup = Form25Lookup(filing, status, given, error)
    _, view, requested = step(found, form25=(lookup,))
    assert view.status == ("withheld" if withheld else "read")
    assert requested == ([] if withheld else COINBASE)


# Hand-built companies (rows 0001234567-YY-00000n), each document served by hand.
OFFER = (
    row(1, "S-1", "2015-01-05", "333-1", doc="s1.htm"),
    row(2, "EFFECT", "2015-03-02", "333-1", items="S-1,,2015-03-02 16:00:00"),
    row(3, "424B4", "2015-03-03", "333-1", doc="b4.htm"),
    row(4, "8-A12B", "2015-02-27", "001-1"),
    row(5, "CERT", "2015-02-27", "001-1"),
)
HAND_CO = ResolvedCompany(cik=HAND, issuer_name="HAND-BUILT CO", ref=CompanyRef(cik=HAND))
IPO_SENTENCE = b"<p>This is an initial public offering of shares of Hand Co.</p>"
DIRECT_SENTENCE = b"<p>The resale is not being underwritten by any investment bank.</p>"
BLOCKING = b"<p>Hand Co is a blank check company incorporated in Delaware.</p>"


def hand_step(
    found: RouteResult, s1: bytes, b4: bytes, year: int = 2015, final: str = "424B4"
) -> tuple[RouteResult, SettlementView, list[str]]:
    """Each document under its own index page, the final prospectus typed as given."""
    first, last = (row(n, "S-1", f"{year}-01-05").accession_no for n in (1, 3))
    statement = filed(HAND, first, "S-1", "s1.htm", s1)
    return step(found, {**statement, **filed(HAND, last, final, "b4.htm", b4)}, company=HAND_CO)


def test_a_spac_whose_record_lacks_its_certification_is_kept_from_settling() -> None:
    """D79's rule needs the listing to show it took effect, so with no CERT on record no IPO
    header is asked for and the SPAC reads as an offering. Its cover's blocking phrase keeps it
    from settling as a traditional IPO (ruling 1)."""
    rows = (
        row(1, "S-1", "2007-01-05", "333-1", doc="s1.htm"),
        row(2, "EFFECT", "2007-03-02", "333-1", items="S-1,,2007-03-02 16:00:00"),
        row(3, "424B4", "2007-03-03", "333-1", doc="b4.htm"),
        row(4, "8-A12B", "2007-02-27", "001-1"),
        row(5, "425", "2008-05-01"),
        row(6, "PREM14A", "2008-06-01"),
        row(7, "8-K", "2008-09-01", items="2.01,9.01"),
        row(8, "10-K", "2009-03-30"),
    )
    found = classify(hand(*rows, sic="3711"), TODAY)
    assert found.candidates is not None and found.candidates.why == "offering_forms_alike"
    cover = BLOCKING + IPO_SENTENCE
    done, view, _ = hand_step(found, cover, cover, 2007)
    assert done == found and view.settled is None
    shown = [(f.route, f.status) for f in view.documents[0].found]
    assert shown == [(Pathway.SPAC_IPO, "blocking"), (Pathway.TRADITIONAL_IPO, "calibrated")]
    settled, _, _ = hand_step(found, IPO_SENTENCE, IPO_SENTENCE, 2007)  # the cover alone settles
    assert settled.route == Pathway.TRADITIONAL_IPO
    denied = b"<p>Hand Co is not a blank check company.</p>" + IPO_SENTENCE
    assert hand_step(found, denied, denied, 2007)[0].route == Pathway.TRADITIONAL_IPO


def test_an_unread_form_25_can_hide_a_shell_merger_so_reading_is_withheld() -> None:
    rows = (*OFFER, row(6, "10-K", "2016-03-30"), row(7, "8-K", "2017-06-01", items="5.06"))
    removal = row(8, "25-NSE", "2017-06-08")
    record = hand(*rows, removal)
    unread = classify(record, TODAY)
    assert unread.candidates is not None and unread.candidates.why == "offering_forms_alike"
    cited = unread.stages[-1].filings[0]
    lookup = Form25Lookup(cited, "read", reading(removal.accession_no, "not_read"))
    _, view, requested = step(unread, form25=(lookup,), company=HAND_CO)
    assert (view.status, requested) == ("withheld", [])
    removed = classify(record, TODAY, readings=[reading(removal.accession_no, "class_removal")])
    assert (removed.outcome, removed.route) == ("route", Pathway.REVERSE_MERGER)


def test_phrases_for_both_routes_leave_the_candidates() -> None:
    found = classify(hand(*OFFER), TODAY)
    done, view, requested = hand_step(found, IPO_SENTENCE, DIRECT_SENTENCE)
    assert done == found and view.settled is None and len(requested) == 4
    assert [[f.route for f in d.found] for d in view.documents] == [
        [Pathway.TRADITIONAL_IPO],
        [Pathway.DIRECT_LISTING],
    ]


def test_a_provisional_phrase_is_shown_only_when_its_route_has_no_calibrated_one() -> None:
    found = classify(hand(*OFFER), TODAY)
    named = b"<p>We intend a direct listing of our shares.</p>"
    done, view, _ = hand_step(found, named, named)
    assert done == found and view.settled is None  # a provisional phrase never settles
    (only,) = view.documents[0].found
    assert (only.phrase, only.status, only.uses) == ("direct listing", "provisional", 1)
    both = named + DIRECT_SENTENCE
    settled, view, _ = hand_step(found, both, both)
    (shown,) = view.documents[0].found
    assert (shown.phrase, shown.status, shown.uses) == (o.NOT_UNDERWRITTEN, "calibrated", 2)
    assert settled.route == Pathway.DIRECT_LISTING == view.settled


def test_a_page_that_types_no_file_as_its_form_is_no_document_and_nothing_settles() -> None:
    found = classify(hand(*OFFER), TODAY)  # the record names b4.htm, its page types it EX-99.1
    done, view, requested = hand_step(found, IPO_SENTENCE, IPO_SENTENCE, final="EX-99.1")
    assert len(requested) == 3 and not requested[-1].endswith("b4.htm") and done == found
    assert [(d.status, d.document) for d in view.documents] == [
        ("read", "s1.htm"),
        ("no_document", None),
    ]


def test_a_reason_with_no_calibrated_phrase_reads_nothing(
    repository_factory: RepositoryFactory,
) -> None:
    lotus = run(repository_factory, "lotus", TODAY)  # no counterparty: merger_partner_unknown
    assert lotus.candidates is not None and lotus.candidates.why == "merger_partner_unknown"
    done, view, requested = step(lotus, company=company_of("lotus"))
    assert (done, view.status, requested) == (lotus, "no_calibrated_phrase", [])
    lcaa = run(repository_factory, "lcaa", "2021-03-09")
    assert lcaa.candidates is not None and lcaa.candidates.why == "blank_check_before_listing"
    assert step(lcaa, company=company_of("lcaa"))[1].status == "no_calibrated_phrase"
