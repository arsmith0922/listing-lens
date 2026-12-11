"""How step 4 settles a candidate set (D78, D86): only with a cited match of one of its calibrated
phrases, in the primary document of a filing of a role that phrase is looked for in, and never
while its blocking phrase is found. A provisional phrase never settles. settled() changes only
the outcome, the route and settled_by. Nothing here reads filing text: each match is written out
as the reader would cite it."""

from __future__ import annotations

import pytest

from listinglens.core.errors import InputValidationError
from listinglens.domain.citation import TextLocator
from listinglens.domain.identifiers import Cik
from listinglens.domain.pathway import Pathway
from listinglens.routes.models import CandidateSet, RouteResult, Settlement, SettlingPhrase
from listinglens.routes.phrases import BECAUSE, PHRASES, ROUTES
from listinglens.routes.settle import settle, settled
from tests import settling_oracles as o
from tests.conftest import RepositoryFactory
from tests.routes_records import run
from tests.routes_support import candidates, cited, document, match, settlement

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


def use(route: Pathway, phrase: str, at: TextLocator | None = None) -> Settlement:
    return settlement(route, phrase, match(S1A, phrase) if at is None else at)


DIRECT = use(Pathway.DIRECT_LISTING, o.NOT_UNDERWRITTEN)
AN_IPO = use(Pathway.TRADITIONAL_IPO, o.AN_IPO, match(B4, "This is an initial public offering"))
BLOCK = use(Pathway.SPAC_IPO, o.BLANK_CHECK)


def test_no_candidate_set_resolves_without_a_cited_match() -> None:
    for each in (OFFER, BLANK, MERGE):
        assert settle(each, ()) is None


def test_each_calibrated_phrase_settles_its_route_case_ignored() -> None:
    calibrated = [p for p in PHRASES["offering_forms_alike"] if p.status == "calibrated"]
    assert len(calibrated) == 5
    for phrase in calibrated:
        assert settle(OFFER, [use(phrase.route, phrase.phrase)]) == phrase.route
        cased = use(phrase.route, phrase.phrase, match(B4, phrase.phrase.upper()))
        assert settle(OFFER, [cased]) == phrase.route


def test_a_provisional_phrase_never_settles() -> None:
    assert settle(OFFER, [use(Pathway.DIRECT_LISTING, "direct listing")]) is None
    assert settle(BLANK, [use(Pathway.SPAC_IPO, o.TRUST)]) is None
    for route, phrase in (
        (Pathway.DE_SPAC, "special purpose acquisition company"),
        (Pathway.DE_SPAC, o.TRUST),
        (Pathway.REVERSE_MERGER, "reverse merger"),
    ):
        assert settle(MERGE, [use(route, phrase, match(F4A, phrase))]) is None
    # Beside a calibrated one it neither settles nor stops the calibrated one.
    assert settle(OFFER, [use(Pathway.DIRECT_LISTING, "direct listing"), AN_IPO]) == (
        Pathway.TRADITIONAL_IPO
    )


def test_the_blocking_phrase_stops_any_settling_and_never_settles_itself() -> None:
    assert settle(OFFER, [BLOCK]) is None
    assert settle(OFFER, [AN_IPO, BLOCK]) is None
    assert settle(OFFER, [BLOCK, DIRECT]) is None
    # In an exhibit or another filing it is not found, so it blocks nothing.
    exhibit = use(Pathway.SPAC_IPO, o.BLANK_CHECK, match(S1A, o.BLANK_CHECK, "ex99-1.htm"))
    elsewhere = use(
        Pathway.SPAC_IPO, o.BLANK_CHECK, match(cited(9, "S-1", "2020-01-02"), o.BLANK_CHECK)
    )
    assert settle(OFFER, [AN_IPO, exhibit, elsewhere]) == Pathway.TRADITIONAL_IPO
    assert Pathway.SPAC_IPO not in OFFER.routes


def test_matches_for_two_routes_leave_the_candidates() -> None:
    assert settle(OFFER, [DIRECT, AN_IPO]) is None
    assert settle(OFFER, [AN_IPO, DIRECT]) is None
    # A refused settlement never counts against an accepted one.
    exhibit = use(Pathway.TRADITIONAL_IPO, o.FIRM, match(B4, o.FIRM, "ex1-1.htm"))
    assert settle(OFFER, [DIRECT, exhibit]) == Pathway.DIRECT_LISTING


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
NO_PRIMARY = candidates("offering_forms_alike", document("registration_statement", S1A, None))


@pytest.mark.parametrize(
    ("candidate_set", "outside"),
    [
        (OFFER, match(cited(9, "S-1/A", "2021-03-01"), o.FIRM)),
        (OFFER, match(S1A, o.FIRM, cik=Cik.parse(7654321))),
        (OFFER, match(S1A, o.FIRM, name="ex1-1.htm")),
        (REGISTRATION_ONLY, match(B4, o.FIRM)),
        (NO_PRIMARY, match(S1A, o.FIRM)),
    ],
    ids=["another_filing", "another_company", "an_exhibit", "another_role", "no_primary_named"],
)
def test_a_match_outside_the_named_documents_is_refused(
    candidate_set: CandidateSet, outside: TextLocator
) -> None:
    assert settle(candidate_set, [use(Pathway.TRADITIONAL_IPO, o.FIRM, outside)]) is None
    # The same phrase in the primary document of the registration statement does settle.
    inside = use(Pathway.TRADITIONAL_IPO, o.FIRM)
    assert settle(
        REGISTRATION_ONLY if candidate_set is NO_PRIMARY else candidate_set, [inside]
    ) == (Pathway.TRADITIONAL_IPO)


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
    assert settle(OFFER, [wrong]) is None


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
    done = settled(result, [accepted, provisional])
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
    assert settled(result, [provisional]) == result
    assert settled(result, ()) == result


def test_a_settled_result_must_fit_its_set(repository_factory: RepositoryFactory) -> None:
    result = coinbase(repository_factory)
    done = settled(result, [cited_in(result, 0, o.NOT_UNDERWRITTEN)])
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
