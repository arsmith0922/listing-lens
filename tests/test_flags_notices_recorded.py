"""The flags layer with the 6-K notice readings on the recorded companies (D84), against the hand
oracles of notice_flags_oracles.py. The readings are what read_notice gives for the documents
notice_plan chooses, as the tool will read them. For the five D82 companies that file notices,
the D82 kinds stand exactly as D82's oracles wrote them and the new kinds are the 6-K part;
CNFinance's and DDC's flags are written whole; every other company is unchanged."""

from __future__ import annotations

import pytest

from listinglens.flags.models import RedFlags
from tests.conftest import RepositoryFactory
from tests.flags_oracles import AT_2026_11_25 as D82_AT_2026_11_25
from tests.flags_oracles_more import LUCKIN_2020_06_30 as D82_LUCKIN_2020_06_30
from tests.flags_rows import F, Oracle, compact, context_counts, deadline_facts, recorded
from tests.issuer_support import RECORDED
from tests.notice_flags_oracles import (
    AT_2026_11_25,
    LUCKIN_2020_06_30,
    LUCKIN_2020_07_01,
    LUCKIN_MATCHED,
    WHOLE,
    NoticePart,
)
from tests.notice_flags_support import noticed

NEW_FLAGS = {"exchange_deficiency_notice", "exchange_delisting_step"}
NEW_CONTEXT = {"exchange_notice_matched", "regained_compliance"}


def _split(found: RedFlags, in_window: bool) -> tuple[list[F], list[F]]:
    flags = compact(found, in_window)
    return [f for f in flags if f.kind not in NEW_FLAGS], [f for f in flags if f.kind in NEW_FLAGS]


def _counts(found: RedFlags, in_window: bool, new: bool) -> dict[str, int]:
    counts = context_counts(found, in_window)
    return {kind: n for kind, n in counts.items() if (kind in NEW_CONTEXT) == new}


def _check_part(found: RedFlags, part: NoticePart) -> None:
    window, history, context_in, context_before = part
    assert _split(found, True)[1] == window
    assert _split(found, False)[1] == history
    assert _counts(found, True, new=True) == context_in
    assert _counts(found, False, new=True) == context_before


def _check_d82(found: RedFlags, oracle: Oracle) -> None:
    window, history, context_in, context_before, facts = oracle
    assert _split(found, True)[0] == window
    assert _split(found, False)[0] == history
    assert _counts(found, True, new=False) == context_in
    assert _counts(found, False, new=False) == context_before
    assert deadline_facts(found) == facts


@pytest.mark.parametrize("stem", sorted(AT_2026_11_25))
def test_the_d82_part_stands_and_the_6_k_part_is_as_written(
    repository_factory: RepositoryFactory, stem: str
) -> None:
    found = noticed(repository_factory, stem, "2026-11-25")
    _check_d82(found, D82_AT_2026_11_25[stem])
    _check_part(found, AT_2026_11_25[stem])


def test_luckin_s_steps_are_flags_until_its_25_nse_and_then_match_it(
    repository_factory: RepositoryFactory,
) -> None:
    before = noticed(repository_factory, "luckin", "2020-06-30")
    _check_d82(before, D82_LUCKIN_2020_06_30)
    _check_part(before, LUCKIN_2020_06_30)
    _check_part(noticed(repository_factory, "luckin", "2020-07-01"), LUCKIN_2020_07_01)
    for cutoff in ("2020-07-01", "2026-11-25"):
        found = noticed(repository_factory, "luckin", cutoff)
        matched = [
            (
                e.filing.accession_no.dashed,
                e.matched_by,
                e.matched and e.matched.accession_no.dashed,
            )
            for e in found.context
            if e.kind == "exchange_notice_matched"
        ]
        assert matched == LUCKIN_MATCHED, cutoff


@pytest.mark.parametrize("cutoff", sorted(WHOLE))
@pytest.mark.parametrize("stem", ["cnfinance", "ddc"])
def test_cnfinance_and_ddc_whole(
    repository_factory: RepositoryFactory, stem: str, cutoff: str
) -> None:
    found = noticed(repository_factory, stem, cutoff)
    window, history, context_in, context_before, facts = WHOLE[cutoff][stem]
    assert compact(found, in_window=True) == window
    assert compact(found, in_window=False) == history
    assert context_counts(found, in_window=True) == context_in
    assert context_counts(found, in_window=False) == context_before
    assert deadline_facts(found) == facts


def test_lotus_s_notice_is_not_read_before_it_is_filed(
    repository_factory: RepositoryFactory,
) -> None:
    found = noticed(repository_factory, "lotus", "2026-10-31")
    assert [f for f in found.flags if f.kind in NEW_FLAGS] == []
    assert [e for e in found.context if e.kind in NEW_CONTEXT] == []


@pytest.mark.parametrize("stem", sorted(set(RECORDED) - set(AT_2026_11_25)))
def test_every_other_recorded_company_is_unchanged(
    repository_factory: RepositoryFactory, stem: str
) -> None:
    """Credit Suisse's search found nothing, and the six domestic records hold no 6-K."""
    assert noticed(repository_factory, stem, "2026-11-25") == recorded(
        repository_factory, stem, "2026-11-25"
    )
