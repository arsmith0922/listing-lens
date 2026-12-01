"""Why classify_pathway reads in its order (D81, ruling B), on the route layer. A class removal can
uncover a shell merger and so end a merger registration's wait on its partner, which is why the
counterparty is asked after the readings. The IPO header can change which Form 25 the delisted
stage rests on, through the absorbed-SPAC rule, which is why it comes first. And the two header
lookups still never both apply once the readings are in place."""

from __future__ import annotations

from datetime import date

import pytest

from listinglens.domain.filing import FilingHeader, HeaderParty
from listinglens.domain.pathway import Pathway
from listinglens.domain.removal import RemovalReading
from listinglens.issuer.build import build_issuer_structure
from listinglens.routes.classify import link_to_check
from listinglens.routes.events import cite
from listinglens.routes.removals import removal_to_check
from listinglens.routes.spac import ipo_header_to_check
from tests.conftest import RepositoryFactory
from tests.issuer_support import RECORDED, record_of
from tests.routes_records import FORM25, classify, hand, reading_of, row, run_as_served
from tests.routes_support import HAND
from tests.test_routes_removals import reading

CUTOFF = "2026-11-25"
# A merger registration, its listing, a shell 8-K (5.06 alone, so never its registered
# completion) and a Form 25 a week later with no periodic report between: a takeover, so no shell
# merger, until the Form 25 reads as a class removal.
SHELL = (
    row(1, "425", "2023-01-31"),
    row(2, "F-4", "2023-10-16", "333-9"),
    row(3, "EFFECT", "2024-01-12", "333-9", items="F-4,,2024-01-12 16:00:00"),
    row(4, "8-A12B", "2024-02-22", "001-9"),
    row(5, "CERT", "2024-02-22", "001-9"),
    row(6, "8-K", "2024-06-03", items="5.06"),
    row(7, "25-NSE", "2024-06-10"),
)
# A SPAC whose served SIC changed: an earlier Form 25 for another class before its merger, and a
# later one after it with no periodic report between, which makes it absorbed once its IPO
# header shows it was a blank check.
IPO = (
    row(1, "S-1", "2020-07-14", "333-1"),
    row(2, "8-A12B", "2020-07-27", "001-1"),
    row(3, "CERT", "2020-07-27", "001-1"),
    row(4, "EFFECT", "2020-07-29", "333-1", items="S-1,,2020-07-29 16:00:00"),
    row(5, "425", "2021-02-23"),
    row(6, "25-NSE", "2021-03-01"),
    row(7, "8-K", "2021-07-26", items="2.01,9.01"),
    row(8, "25-NSE", "2021-08-02"),
)
HEADER = FilingHeader(
    accession_no=IPO[0].accession_no, filers=(HeaderParty(cik=HAND, sic="6770"),), subjects=()
)


def _removed(at: int) -> RemovalReading:
    return reading(SHELL[at].accession_no, "class_removal")


def test_a_class_removal_can_end_a_merger_registration_s_wait_on_its_partner() -> None:
    record = hand(*SHELL)
    waiting = classify(record, CUTOFF)
    assert waiting.candidates is not None and waiting.candidates.why == "merger_partner_unknown"
    assert link_to_check(waiting) == cite(SHELL[0])  # asked before the readings, it would fetch
    assert removal_to_check(waiting, ()) == cite(SHELL[6])
    read = classify(record, CUTOFF, readings=[_removed(6)])
    assert (read.route, read.stage) == (Pathway.REVERSE_MERGER, "listed")  # D78's shell order
    assert link_to_check(read) is None  # asked after them, nothing is needed


def test_the_ipo_header_changes_which_form_25_the_delisted_stage_rests_on() -> None:
    record = hand(*IPO, sic="3711")
    day = date.fromisoformat(CUTOFF)
    assert ipo_header_to_check(record, build_issuer_structure(record, day), day) == cite(IPO[0])
    without = classify(record, CUTOFF)
    assert without.candidates is not None and removal_to_check(without, ()) == cite(IPO[5])
    absorbed = classify(record, CUTOFF, ipo_header=HEADER)
    assert absorbed.route == Pathway.SPAC_IPO and removal_to_check(absorbed, ()) == cite(IPO[7])


@pytest.mark.parametrize("stem", list(RECORDED))
def test_the_two_lookups_never_both_apply_with_the_readings_in_place(
    repository_factory: RepositoryFactory, stem: str
) -> None:
    record = record_of(repository_factory, stem)
    readings = [reading_of(stem)] if stem in FORM25 else []
    for cutoff in ("2026-10-31", CUTOFF):
        day = date.fromisoformat(cutoff)
        named = ipo_header_to_check(record, build_issuer_structure(record, day), day)
        found = run_as_served(repository_factory, stem, cutoff, readings)
        assert named is None or link_to_check(found) is None, (stem, cutoff)


def test_the_two_lookups_never_both_apply_in_the_hand_built_cases() -> None:
    day = date.fromisoformat(CUTOFF)
    for record, readings, header in (
        (hand(*SHELL), [_removed(6)], None),
        (hand(*SHELL), [], None),
        (hand(*IPO, sic="3711"), [], HEADER),
    ):
        named = ipo_header_to_check(record, build_issuer_structure(record, day), day)
        found = classify(record, CUTOFF, ipo_header=header, readings=readings)
        assert named is None or link_to_check(found) is None
