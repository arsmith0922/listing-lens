"""The flags layer on the twelve recorded companies (D82), against the oracles written by hand in
flags_oracles.py: at 2026-11-25 and 2026-10-31, and at the day before Luckin's and Puda's delisting
25-NSEs. Each company's recorded Form 25 is read when it is on or before the cutoff, as the tool
reads it (D81)."""

from __future__ import annotations

import pytest

from listinglens.domain.identifiers import AccessionNumber
from tests.conftest import RepositoryFactory
from tests.flags_oracles import AT_2026_11_25
from tests.flags_oracles_more import AT_2026_10_31, LUCKIN_2020_06_30, PUDA_2011_09_11
from tests.flags_rows import Oracle, compact, context_counts, deadline_facts, recorded
from tests.issuer_support import RECORDED


def _check(repository_factory: RepositoryFactory, stem: str, cutoff: str, oracle: Oracle) -> None:
    found = recorded(repository_factory, stem, cutoff)
    window, history, context_in, context_before, facts = oracle
    assert compact(found, in_window=True) == window
    assert compact(found, in_window=False) == history
    assert context_counts(found, in_window=True) == context_in
    assert context_counts(found, in_window=False) == context_before
    assert deadline_facts(found) == facts


def test_the_oracles_cover_the_twelve() -> None:
    assert sorted(AT_2026_11_25) == sorted(RECORDED)


@pytest.mark.parametrize("stem", sorted(AT_2026_11_25))
def test_each_recorded_company_at_2026_11_25(
    repository_factory: RepositoryFactory, stem: str
) -> None:
    _check(repository_factory, stem, "2026-11-25", AT_2026_11_25[stem])


@pytest.mark.parametrize("stem", sorted(AT_2026_11_25))
def test_each_recorded_company_at_2026_10_31(
    repository_factory: RepositoryFactory, stem: str
) -> None:
    """The flags and deadlines equal 2026-11-25's; only the four companies' context differs."""
    window, history, context_in, context_before, facts = AT_2026_11_25[stem]
    context_in, context_before = AT_2026_10_31.get(stem, (context_in, context_before))
    _check(
        repository_factory,
        stem,
        "2026-10-31",
        (window, history, context_in, context_before, facts),
    )


def test_luckin_the_day_before_its_delisting(repository_factory: RepositoryFactory) -> None:
    _check(repository_factory, "luckin", "2020-06-30", LUCKIN_2020_06_30)


def test_puda_the_day_before_its_delisting(repository_factory: RepositoryFactory) -> None:
    _check(repository_factory, "puda", "2011-09-11", PUDA_2011_09_11)


def test_a_matched_notice_names_its_form_25_and_why(repository_factory: RepositoryFactory) -> None:
    lucid = recorded(repository_factory, "lucid", "2026-11-25")
    lcaa = recorded(repository_factory, "lcaa", "2026-11-25")
    matched = [
        (e.filing.accession_no.dashed, e.matched_by, e.matched and e.matched.accession_no.dashed)
        for found in (lucid, lcaa)
        for e in found.context
        if e.kind == "listing_notice_matched"
    ]
    assert matched == [
        ("0001104659-21-124667", "class_removal", "0001354457-21-001150"),
        ("0001104659-24-026598", "own_delisting", "0001354457-24-000106"),
    ]


def test_lucid_s_warrant_notice_is_a_flag_until_its_form_25_is_filed(
    repository_factory: RepositoryFactory,
) -> None:
    """Matching is as of the cutoff: two days after the 8-K the 25-NSE is not yet filed."""
    early = recorded(repository_factory, "lucid", "2021-10-10")
    notice = AccessionNumber.parse("0001104659-21-124667")
    assert [f.kind for f in early.flags if f.filing.accession_no == notice] == ["listing_notice"]
    later = recorded(repository_factory, "lucid", "2021-10-12")
    assert [f.kind for f in later.flags if f.filing.accession_no == notice] == []
