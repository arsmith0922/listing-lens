"""How step 4 settles a candidate set (D78, D86): only with a cited match of one of its calibrated
phrases, in the file read for a role that phrase is looked for in, and never while its blocking
phrase is found. A provisional phrase never settles. There is one read for each of the set's
documents, in order, of its own filing or of an earlier statement of the entry, and any other is
refused (D97). settled() changes only the outcome, the route and settled_by. Nothing here reads
filing text: each match is written out as the reader would cite it."""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from listinglens.core.errors import InputValidationError
from listinglens.domain.citation import TextLocator
from listinglens.domain.identifiers import Cik
from listinglens.domain.pathway import Pathway
from listinglens.routes.models import (
    CandidateSet,
    ReadDocument,
    RouteResult,
    Settlement,
    SettlingPhrase,
)
from listinglens.routes.phrases import BECAUSE, PHRASES, ROUTES
from listinglens.routes.settle import settle, settled
from tests import settling_oracles as o
from tests.conftest import RepositoryFactory
from tests.routes_records import run
from tests.routes_support import PRIMARY, candidates, cited, document, match, settlement

S1A = cited(1, "S-1/A", "2021-03-08")  # the registration statement
B4 = cited(2, "424B4", "2021-03-12")  # the final prospectus
F4A = cited(3, "F-4/A", "2024-01-11")  # the merger registration
B3 = cited(4, "424B3", "2024-01-12")  # the merger prospectus
OFFER = candidates(
    "offering_forms_alike",
    document("registration_statement", S1A),
    document("final_prospectus", B4),
)
BLANK = candidates("blank_check_before_listing", document("registration_statement", S1A))
MERGE = candidates(
    "merger_partner_unknown",
    document("merger_registration", F4A),
    document("merger_prospectus", B3),
)


def reads_of(candidate_set: CandidateSet | None) -> tuple[ReadDocument, ...]:
    """The set's own filings as read, each in the file its record names."""
    assert candidate_set is not None
    return tuple(
        ReadDocument(role=d.role, filing=d.filing, document=d.primary_document or PRIMARY)
        for d in candidate_set.documents
    )


def settles(candidate_set: CandidateSet, settlements: Sequence[Settlement]) -> Pathway | None:
    return settle(candidate_set, reads_of(candidate_set), (), settlements)


def use(route: Pathway, phrase: str, at: TextLocator | None = None) -> Settlement:
    return settlement(route, phrase, match(S1A, phrase) if at is None else at)


DIRECT = use(Pathway.DIRECT_LISTING, o.NOT_UNDERWRITTEN)
AN_IPO = use(Pathway.TRADITIONAL_IPO, o.AN_IPO, match(B4, "This is an initial public offering"))
BLOCK = use(Pathway.SPAC_IPO, o.BLANK_CHECK)


def test_no_candidate_set_resolves_without_a_cited_match() -> None:
    for each in (OFFER, BLANK, MERGE):
        assert settles(each, ()) is None


def test_each_calibrated_phrase_settles_its_route_case_ignored() -> None:
    calibrated = [p for p in PHRASES["offering_forms_alike"] if p.status == "calibrated"]
    assert len(calibrated) == 6
    for phrase in calibrated:
        assert settles(OFFER, [use(phrase.route, phrase.phrase)]) == phrase.route
        cased = use(phrase.route, phrase.phrase, match(B4, phrase.phrase.upper()))
        assert settles(OFFER, [cased]) == phrase.route


def test_a_provisional_phrase_never_settles() -> None:
    assert settles(OFFER, [use(Pathway.DIRECT_LISTING, "direct listing")]) is None
    assert settles(BLANK, [use(Pathway.SPAC_IPO, o.TRUST)]) is None
    for route, phrase in (
        (Pathway.DE_SPAC, "special purpose acquisition company"),
        (Pathway.DE_SPAC, o.TRUST),
        (Pathway.REVERSE_MERGER, "reverse merger"),
    ):
        assert settles(MERGE, [use(route, phrase, match(F4A, phrase))]) is None
    # Beside a calibrated one it neither settles nor stops the calibrated one.
    assert settles(OFFER, [use(Pathway.DIRECT_LISTING, "direct listing"), AN_IPO]) == (
        Pathway.TRADITIONAL_IPO
    )


def test_the_blocking_phrase_stops_any_settling_and_never_settles_itself() -> None:
    assert settles(OFFER, [BLOCK]) is None
    assert settles(OFFER, [AN_IPO, BLOCK]) is None
    assert settles(OFFER, [BLOCK, DIRECT]) is None
    # In an exhibit or another filing it is not found, so it blocks nothing.
    exhibit = use(Pathway.SPAC_IPO, o.BLANK_CHECK, match(S1A, o.BLANK_CHECK, "ex99-1.htm"))
    elsewhere = use(
        Pathway.SPAC_IPO, o.BLANK_CHECK, match(cited(9, "S-1", "2020-01-02"), o.BLANK_CHECK)
    )
    assert settles(OFFER, [AN_IPO, exhibit, elsewhere]) == Pathway.TRADITIONAL_IPO
    assert Pathway.SPAC_IPO not in OFFER.routes


def test_matches_for_two_routes_leave_the_candidates() -> None:
    assert settles(OFFER, [DIRECT, AN_IPO]) is None
    assert settles(OFFER, [AN_IPO, DIRECT]) is None
    # A refused settlement never counts against an accepted one.
    exhibit = use(Pathway.TRADITIONAL_IPO, o.FIRM, match(B4, o.FIRM, "ex1-1.htm"))
    assert settles(OFFER, [DIRECT, exhibit]) == Pathway.DIRECT_LISTING


# A set whose one calibrated phrase is looked for in the registration statement only, so a match
# in the final prospectus is in another role's document.
REGISTRATION_ONLY = CandidateSet.model_validate(
    {
        **dict(OFFER),
        "settle_by": (
            SettlingPhrase(
                route=Pathway.TRADITIONAL_IPO,
                phrase=o.FIRM,
                roles=("registration_statement",),
                status="calibrated",
            ),
        ),
    }
)
# The file read is another than the one the record names, which is then never searched.
TYPED = tuple(
    ReadDocument(role=read.role, filing=read.filing, document="typed.htm")
    for read in reads_of(OFFER)
)


@pytest.mark.parametrize(
    ("candidate_set", "reads", "outside"),
    [
        (OFFER, reads_of(OFFER), match(cited(9, "S-1/A", "2021-03-01"), o.FIRM)),
        (OFFER, reads_of(OFFER), match(S1A, o.FIRM, cik=Cik.parse(7654321))),
        (OFFER, reads_of(OFFER), match(S1A, o.FIRM, name="ex1-1.htm")),
        (REGISTRATION_ONLY, reads_of(OFFER), match(B4, o.FIRM)),
        (OFFER, TYPED, match(S1A, o.FIRM)),
    ],
    ids=["another_filing", "another_company", "an_exhibit", "another_role", "not_the_file_read"],
)
def test_a_match_outside_the_files_read_is_refused(
    candidate_set: CandidateSet, reads: tuple[ReadDocument, ...], outside: TextLocator
) -> None:
    found = use(Pathway.TRADITIONAL_IPO, o.FIRM, outside)
    assert settle(candidate_set, reads, (), [found]) is None
    # The same phrase in the file read for the registration statement does settle.
    inside = use(Pathway.TRADITIONAL_IPO, o.FIRM, match(S1A, o.FIRM, name=reads[0].document))
    assert settle(candidate_set, reads, (), [inside]) == Pathway.TRADITIONAL_IPO


EARLIER = document("registration_statement", cited(5, "S-1", "2021-02-01"), "s1.htm")
STEPPED = ReadDocument(role=EARLIER.role, filing=EARLIER.filing, document="typed.htm")
S1A_READ, B4_READ = reads_of(OFFER)


def test_an_earlier_statement_read_in_place_of_the_latest_is_where_its_phrases_count() -> None:
    reads = (STEPPED, B4_READ)
    inside = use(Pathway.TRADITIONAL_IPO, o.FIRM, match(EARLIER.filing, o.FIRM, "typed.htm"))
    assert settle(OFFER, reads, (EARLIER,), [inside]) == Pathway.TRADITIONAL_IPO
    # The latest was stepped over and not read, so nothing in it counts.
    latest = use(Pathway.TRADITIONAL_IPO, o.FIRM)
    assert settle(OFFER, reads, (EARLIER,), [latest]) is None


OUTSIDE = ReadDocument(
    role="registration_statement", filing=cited(9, "S-1/A", "2021-03-01"), document=PRIMARY
)


@pytest.mark.parametrize(
    "reads",
    [
        (OUTSIDE, B4_READ),
        (S1A_READ,),
        (B4_READ, S1A_READ),
        (S1A_READ, ReadDocument(role="final_prospectus", filing=EARLIER.filing, document="s1.htm")),
        (S1A_READ, STEPPED, B4_READ),
    ],
    ids=["a_filing_outside_the_entry", "one_missing", "out_of_order",
         "a_statement_read_for_the_final_prospectus", "one_too_many"],
)  # fmt: skip
def test_reads_that_are_not_the_set_s_own_or_an_earlier_statement_s_are_refused(
    reads: tuple[ReadDocument, ...],
) -> None:
    with pytest.raises(InputValidationError) as refused:
        settle(OFFER, reads, (EARLIER,), [AN_IPO])
    assert (refused.value.field, refused.value.value) == ("read_documents", "offering_forms_alike")


@pytest.mark.parametrize(
    "wrong",
    [
        use(Pathway.TRADITIONAL_IPO, o.NOT_UNDERWRITTEN),
        use(Pathway.SPAC_IPO, o.FIRM),
        use(Pathway.TRADITIONAL_IPO, "firm commitment"),
    ],
    ids=["another_route_s_phrase", "a_route_not_a_candidate", "not_a_phrase"],
)
def test_a_settlement_that_is_not_one_of_the_set_s_phrases_is_refused(wrong: Settlement) -> None:
    assert settles(OFFER, [wrong]) is None


def test_a_match_that_is_not_the_phrase_cannot_be_built() -> None:
    for written in (o.FIRM + "s", "firm commitment"):
        with pytest.raises(InputValidationError):
            use(Pathway.TRADITIONAL_IPO, o.FIRM, match(S1A, written))


def coinbase(repository_factory: RepositoryFactory) -> RouteResult:
    return run(repository_factory, "coinbase", "2026-11-25")


def cited_in(result: RouteResult, role: int, phrase: str) -> Settlement:
    assert result.candidates is not None
    d = result.candidates.documents[role]
    assert d.primary_document is not None
    return settlement(Pathway.DIRECT_LISTING, phrase, match(d.filing, phrase, d.primary_document))


def test_settled_changes_only_the_outcome_the_route_and_settled_by(
    repository_factory: RepositoryFactory,
) -> None:
    result = coinbase(repository_factory)
    accepted = cited_in(result, 0, o.NOT_UNDERWRITTEN)
    provisional = cited_in(result, 1, "direct listing")
    reads = reads_of(result.candidates)
    done = settled(result, reads, (), [accepted, provisional])
    assert (done.outcome, done.route, done.settled_by) == (
        "route",
        Pathway.DIRECT_LISTING,
        (accepted,),
    )
    assert done.candidates == result.candidates and done.stage == result.stage == "listed"
    unchanged = {"outcome", "route", "settled_by"}
    assert {k: v for k, v in dict(done).items() if k not in unchanged} == {
        k: v for k, v in dict(result).items() if k not in unchanged
    }
    assert settled(result, reads, (), [provisional]) == result
    assert settled(result, reads, (), ()) == result


def test_a_settled_result_must_fit_its_set(repository_factory: RepositoryFactory) -> None:
    result = coinbase(repository_factory)
    accepted = cited_in(result, 0, o.NOT_UNDERWRITTEN)
    done = settled(result, reads_of(result.candidates), (), [accepted])
    provisional = cited_in(result, 1, "direct listing")
    for wrong in (
        {"outcome": "candidates", "route": None},  # settled_by kept, outcome not route
        {"route": Pathway.TRADITIONAL_IPO},  # a route its settlements do not name
        {"settled_by": (provisional,)},  # a provisional phrase
        {"candidates": None},  # the set dropped once settled
    ):
        with pytest.raises(InputValidationError):
            RouteResult.model_validate({**dict(done), **wrong})


def test_routes_phrases_holds_the_calibrated_table_and_no_dropped_phrase() -> None:
    table = {
        (why, phrase.route, phrase.phrase, phrase.roles, phrase.status)
        for why, phrases in PHRASES.items()
        for phrase in phrases
    }
    assert table == {(p.why, p.route, p.phrase, p.roles, p.status) for p in o.TABLE}
    assert not {p.phrase for p in o.DROPPED} & {phrase for _, _, phrase, _, _ in table}
    blocking = [p for p in PHRASES["offering_forms_alike"] if p.status == "blocking"]
    assert [(p.route, p.phrase) for p in blocking] == [(Pathway.SPAC_IPO, o.BLANK_CHECK)]
    assert all(p.status == "provisional" for p in (*PHRASES["blank_check_before_listing"],))
    assert all(p.status == "provisional" for p in PHRASES["merger_partner_unknown"])
    assert ROUTES == {
        "offering_forms_alike": (Pathway.TRADITIONAL_IPO, Pathway.DIRECT_LISTING),
        "blank_check_before_listing": (Pathway.SPAC_IPO, Pathway.TRADITIONAL_IPO),
        "merger_partner_unknown": (Pathway.DE_SPAC, Pathway.REVERSE_MERGER),
    }
    assert set(BECAUSE) == set(ROUTES) == set(PHRASES)
    # No phrase settles a blank check as a traditional IPO, and its reason says so.
    assert "No phrase settles it as a traditional IPO" in BECAUSE["blank_check_before_listing"]
