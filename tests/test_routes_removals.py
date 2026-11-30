"""Form 25 readings in the route layer (D81). Only a class removal changes anything: it is taken
out of the filings the rules read and cited as class_removed. A delisting or not_read reading, and
a Form 25 with no reading, stay ends exactly as before. A reading for anything but a Form 25 on or
before the cutoff that is no exchange transfer is refused. The results at 2026-11-25 are the hand
oracles of D78 and D79, changed only as the approved addendum says."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from listinglens.core.errors import InputValidationError
from listinglens.domain.citation import TextLocator
from listinglens.domain.filing import FilingRef
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.pathway import Pathway
from listinglens.domain.removal import ClassFound, Effect, RemovalReading, SecurityClass
from listinglens.routes.models import RouteResult
from listinglens.routes.removals import removal_to_check
from tests import test_routes_oracles as listed_oracles
from tests import test_routes_oracles_lucid as lucid
from tests import test_routes_oracles_routes as puda
from tests import test_routes_oracles_spac as spac
from tests.conftest import RepositoryFactory
from tests.issuer_support import RECORDED, record_of
from tests.routes_oracle_support import at, expect, listed
from tests.routes_records import (
    FORM25,
    classify,
    counterparty,
    hand,
    reading_of,
    row,
    run,
    run_as_served,
)
from tests.routes_support import HAND
from tests.test_routes_edges import OLD_LISTING, SPAC

CUTOFF = "2026-11-25"
WITHOUT_FORM25 = [stem for stem in RECORDED if stem not in FORM25]


def reading(accession: AccessionNumber, effect: Effect, cik: Cik = HAND) -> RemovalReading:
    """A hand-built reading: warrants, common stock or an unknown class, by its effect."""
    kind: SecurityClass = "warrants" if effect == "class_removal" else "common_equity"
    text = "Warrants" if effect == "class_removal" else "Common"
    quote = TextLocator(
        cik=cik,
        accession_no=accession,
        document_name="primary_doc.xml",
        section_label="Description of class of securities",
        anchor_text=text,
        char_start=0,
        char_end=len(text),
    )
    found = () if effect == "not_read" else (ClassFound(kind=kind, quote=quote),)
    return RemovalReading(
        accession_no=accession,
        document_name="primary_doc.xml",
        text_rules="1",
        effect=effect,
        classes=found,
        not_read="unknown_class" if effect == "not_read" else None,
        provision=None,
    )


def _kinds(result: RouteResult) -> list[str]:
    return [event.kind for event in result.events]


def _stages(result: RouteResult) -> list[tuple[str, str]]:
    return [(fact.stage, str(fact.on)) for fact in result.stages]


def test_lucid_with_its_header_reads_its_warrants_as_a_class_removal(
    repository_factory: RepositoryFactory,
) -> None:
    found = run_as_served(repository_factory, "lucid", CUTOFF, [reading_of("lucid")])
    expected = lucid._spac(
        CUTOFF, Pathway.DE_SPAC, lucid.MERGED, (*lucid.CLOSED, ("class_removed", lucid.W))
    )
    assert found == expected
    assert (found.stage, str(found.stages[-1].on)) == ("merger_completed", "2021-07-26")


def test_lucid_without_its_header_reads_its_warrants_as_a_class_removal(
    repository_factory: RepositoryFactory,
) -> None:
    found = run(repository_factory, "lucid", CUTOFF, readings=[reading_of("lucid")])
    assert found == expect(
        "lucid",
        CUTOFF,
        why="offering_forms_alike",
        evidence=(lucid.F1, lucid.L1, lucid.C1, lucid.EF, lucid.B4),
        documents=(lucid.STATEMENT, lucid.PROSPECTUS),
        stages=(lucid.IN, lucid.EFFECTIVE, lucid.FINAL, lucid.LISTED),
        registration=lucid.REGISTERED,
        listing=lucid.LISTING,
        events=(*lucid.THROUGH_PROSPECTUS, *lucid.TRANSFER, ("class_removed", lucid.W)),
    )
    assert (found.stage, str(found.stages[-1].on)) == ("listed", "2020-07-29")


def test_credit_suisse_reads_its_notes_as_a_class_removal_at_listed(
    repository_factory: RepositoryFactory,
) -> None:
    found = run(repository_factory, "credit_suisse", CUTOFF, readings=[reading_of("credit_suisse")])
    assert found == expect(
        "credit_suisse",
        CUTOFF,
        stages=(("listed", "2013-11-29", (listed_oracles.CS_8A, listed_oracles.CS_CERT)),),
        listing=listed(listed_oracles.CS_8A, listed_oracles.CS_CERT, "2013-11-29"),
        events=(
            ("listing_registered", listed_oracles.CS_8A),
            ("exchange_certified", listed_oracles.CS_CERT),
            ("class_removed", listed_oracles.CS_25),
        ),
    )


DELISTINGS = {
    "lcaa": spac.ORACLES[("lcaa", CUTOFF)],
    "luckin": listed_oracles.ORACLES[("luckin", CUTOFF)],
    "puda": puda.ORACLES[CUTOFF],
}


@pytest.mark.parametrize("stem", list(DELISTINGS))
def test_a_delisting_reading_changes_nothing(
    repository_factory: RepositoryFactory, stem: str
) -> None:
    read = reading_of(stem)
    assert read.effect == "delisting"
    assert run(repository_factory, stem, CUTOFF, readings=[read]) == DELISTINGS[stem]


def test_a_not_read_reading_keeps_its_form_25_an_end(repository_factory: RepositoryFactory) -> None:
    unread = reading(lucid.W.accession_no, "not_read", lucid.W.cik)
    found = run_as_served(repository_factory, "lucid", CUTOFF, [unread])
    assert found == lucid.WITH[CUTOFF]
    assert found.stage == "delisted"


def test_a_form_25_without_a_reading_stays_an_end(repository_factory: RepositoryFactory) -> None:
    assert run_as_served(repository_factory, "lucid", CUTOFF) == lucid.WITH[CUTOFF]
    assert run(repository_factory, "lucid", CUTOFF) == lucid.WITHOUT[CUTOFF]
    cs = run(repository_factory, "credit_suisse", CUTOFF)
    assert cs == listed_oracles.ORACLES[("credit_suisse", CUTOFF)]
    assert cs.stage == "delisted"


@pytest.mark.parametrize(
    ("cutoff", "accessions"),
    [
        (CUTOFF, (lucid.X.accession_no,)),  # its exchange transfer of 2021-07-23
        ("2021-10-11", (lucid.W.accession_no,)),  # the day before the 25-NSE was filed
        (CUTOFF, (lucid.K.accession_no,)),  # its closing 8-K
        (CUTOFF, (AccessionNumber.parse("0000000000-21-000001"),)),  # not in its record
        (CUTOFF, (lucid.W.accession_no, lucid.W.accession_no)),  # the same reading twice
    ],
    ids=["transfer", "before_its_filing", "an_8k", "not_in_the_record", "twice"],
)
def test_a_reading_for_anything_but_a_non_transfer_form_25_by_the_cutoff_is_refused(
    repository_factory: RepositoryFactory, cutoff: str, accessions: tuple[AccessionNumber, ...]
) -> None:
    stray = [reading(accession, "class_removal", lucid.W.cik) for accession in accessions]
    with pytest.raises(InputValidationError) as refused:
        run_as_served(repository_factory, "lucid", cutoff, stray)
    assert refused.value.field == "readings"


def test_a_class_removal_is_no_end_for_the_absorbed_rule() -> None:
    form25 = row(9, "25-NSE", "2021-09-10")  # after the merger, with no periodic report between
    record = hand(*SPAC, form25, sic="6770")
    absorbed = classify(record, CUTOFF)
    assert (absorbed.route, absorbed.stage) == (Pathway.SPAC_IPO, "delisted")
    found = classify(record, CUTOFF, readings=[reading(form25.accession_no, "class_removal")])
    assert (found.route, found.stage) == (Pathway.SPAC_IPO, "merger_completed")
    assert _kinds(found)[-1] == "class_removed"


def test_a_class_removal_is_no_end_for_the_shell_rule_s_listing_check() -> None:
    record = hand(*OLD_LISTING)  # listed in 1999, a Form 25 in 2002, then 2.01 and 5.01 in 2006
    assert classify(record, CUTOFF).route == Pathway.REVERSE_MERGER
    found = classify(
        record, CUTOFF, readings=[reading(OLD_LISTING[3].accession_no, "class_removal")]
    )
    assert (found.outcome, found.shell, found.stage) == ("not_established", None, "listed")
    assert "class_removed" in _kinds(found)


def test_a_class_removal_is_no_end_for_the_shell_rule_s_takeover_check() -> None:
    rows = (
        row(1, "10-K", "2016-03-30"),
        row(2, "8-K", "2017-02-01", items="2.01,5.06,9.01"),
        row(3, "25", "2017-03-01"),  # no periodic report between it and the 8-K
        row(4, "10-Q", "2017-05-15"),
    )
    record = hand(*rows)
    assert classify(record, CUTOFF).route is None  # a takeover, so no shell merger
    found = classify(record, CUTOFF, readings=[reading(rows[2].accession_no, "class_removal")])
    assert (found.route, found.stage) == (Pathway.REVERSE_MERGER, "merger_completed")


def test_class_removed_keeps_the_events_order_within_a_day(
    repository_factory: RepositoryFactory,
) -> None:
    lc25 = spac.LC_25  # accepted at 22:06:45Z, five minutes before its 8-K on the same day
    found = run(
        repository_factory,
        "lcaa",
        CUTOFF,
        readings=[reading(lc25.accession_no, "class_removal", lc25.cik)],
    )
    kinds = _kinds(found)
    assert kinds.index("class_removed") + 1 == kinds.index("merger_completed")
    assert "delisted" not in [fact.stage for fact in found.stages]


def test_removal_to_check_names_the_delisted_stage_s_form_25_once(
    repository_factory: RepositoryFactory,
) -> None:
    served = run_as_served(repository_factory, "lucid", CUTOFF)
    assert removal_to_check(served, ()) == lucid.W  # never its transfer, lucid.X
    assert removal_to_check(served, {lucid.W.accession_no}) is None
    read = run_as_served(repository_factory, "lucid", CUTOFF, [reading_of("lucid")])
    assert removal_to_check(read, {lucid.W.accession_no}) is None
    assert removal_to_check(read, ()) is None  # no delisted stage is left


@pytest.mark.parametrize("stem", list(FORM25))
def test_removal_to_check_names_each_recorded_delisting_s_form_25(
    repository_factory: RepositoryFactory, stem: str
) -> None:
    named = removal_to_check(run_as_served(repository_factory, stem, CUTOFF), ())
    assert named is not None and named.accession_no == reading_of(stem).accession_no


@pytest.mark.parametrize("stem", WITHOUT_FORM25)
def test_removal_to_check_names_nothing_for_the_seven_without_one(
    repository_factory: RepositoryFactory, stem: str
) -> None:
    assert len(WITHOUT_FORM25) == 7
    for cutoff in ("2026-10-31", CUTOFF):
        assert removal_to_check(run_as_served(repository_factory, stem, cutoff), ()) is None


def test_lotus_with_its_counterparty_keeps_it_and_orders_a_class_removal_among_its_events(
    repository_factory: RepositoryFactory,
) -> None:
    """D80's oracle plus a hand-added 25-NSE read as a class removal, filed between Lotus's CERT
    (21:55:36Z) and L Catterton's merger 8-K (22:11:49Z): its place needs both records."""
    added = at("lotus", "0001354457-24-000999", "25-NSE", "2024-02-22")
    extra = FilingRef(
        accession_no=added.accession_no,
        cik=added.cik,
        form_type="25-NSE",
        filed_date=added.filed_date,
        acceptance_datetime=datetime(2024, 2, 22, 22, 0, tzinfo=UTC),
        primary_document="xslF25X02/primary_doc.xml",
    )
    lotus = record_of(repository_factory, "lotus")
    record = lotus.model_copy(update={"filings": (*lotus.filings, extra)})
    given = counterparty(repository_factory, CUTOFF)
    unread = classify(record, CUTOFF, given)
    assert (unread.stage, unread.stages[-1].filings) == ("delisted", (added,))
    found = classify(
        record, CUTOFF, given, readings=[reading(added.accession_no, "class_removal", added.cik)]
    )
    assert found == expect(
        "lotus",
        CUTOFF,
        route=Pathway.DE_SPAC,
        stages=(
            spac.LT_IN,
            spac.LT_PENDING,
            ("merger_completed", "2024-02-22", (spac.LC_8K,)),
            spac.LT_LISTED,
        ),
        registration=spac.LT_ENTRY,
        listing=listed(spac.LT_8A, spac.LT_CERT, "2024-02-22"),
        events=(
            ("merger_communication", spac.LT_425),
            ("counterparty_link", spac.LT_COPY),
            ("registration_filed", spac.LT_F4),
            ("merger_prospectus", spac.LT_B3),
            ("effective", spac.LT_EFFECT),
            ("listing_registered", spac.LT_8A),
            ("exchange_certified", spac.LT_CERT),
            ("class_removed", added),
            ("merger_completed", spac.LC_8K),
        ),
        party=spac._party(completed=True),
    )
    assert found.counterparty == spac.WITH_COUNTERPARTY[CUTOFF].counterparty
    assert "delisted" not in [fact.stage for fact in found.stages]
