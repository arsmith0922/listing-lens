"""The window and the outcome in the flags layer (D82). Counted: from the day after the cutoff's
date three years earlier to the cutoff; history before it; nothing after the cutoff is read. The
company's own delisting is never a flag: no flag comes from a Form 25 read as a delisting or
not_read, from a Form 25 with no reading, or from a Form 15. Only a class removal marked
12d2-2(b) is flagged. Readings and facts are refused as classify_route refuses them."""

from __future__ import annotations

from datetime import date

import pytest

from listinglens.core.errors import InputValidationError
from listinglens.domain.identifiers import Cik
from listinglens.domain.removal import Effect, Provision
from listinglens.flags.build import red_flags
from listinglens.flags.models import first_day
from listinglens.issuer.build import build_issuer_structure
from tests.conftest import RepositoryFactory
from tests.flags_rows import compact, dated, hand_flags, hand_reading, kinds, recorded
from tests.routes_records import hand


@pytest.mark.parametrize(
    ("cutoff", "first"),
    [("2026-11-25", "2023-11-26"), ("2026-10-31", "2023-11-01"), ("2024-02-29", "2021-03-01")],
)
def test_the_first_day_counted(cutoff: str, first: str) -> None:
    assert first_day(date.fromisoformat(cutoff)) == date.fromisoformat(first)


@pytest.mark.parametrize(
    ("cutoff", "history_day", "window_day"),
    [
        ("2026-11-25", "2023-11-25", "2023-11-26"),
        ("2026-10-31", "2023-10-31", "2023-11-01"),
        ("2024-02-29", "2021-02-28", "2021-03-01"),
    ],
)
def test_both_edges_of_the_window(cutoff: str, history_day: str, window_day: str) -> None:
    found = hand_flags(
        dated(1, "8-K", history_day, "4.02"),
        dated(2, "8-K", window_day, "4.02"),
        dated(3, "8-K", cutoff, "4.02"),
        cutoff=cutoff,
    )
    assert [f.on for f in compact(found, in_window=True)] == [cutoff, window_day]
    assert [f.on for f in compact(found, in_window=False)] == [history_day]


def test_nothing_after_the_cutoff_is_read() -> None:
    found = hand_flags(
        dated(1, "8-K", "2026-11-26", "4.02"),
        dated(2, "NT 10-K", "2026-11-26"),
        dated(3, "UPLOAD", "2026-11-26"),
        cutoff="2026-11-25",
    )
    assert found.flags == ()
    assert found.context == ()


def _with_form25(effect: Effect | None, box: Provision | None) -> list[tuple[str, str]]:
    form25 = dated(1, "25-NSE", "2025-06-02")
    readings = [] if effect is None else [hand_reading(form25.accession_no, effect, box)]
    return kinds(hand_flags(form25, cutoff="2026-11-25", readings=readings))


def test_only_a_class_removal_marked_b_is_flagged() -> None:
    assert _with_form25("class_removal", "12d2-2(b)") == [("exchange_struck_class", "2025-06-02")]
    for box in ("12d2-2(a)(1)", "12d2-2(c)", None):
        assert _with_form25("class_removal", box) == [], box


@pytest.mark.parametrize(
    ("effect", "box"),
    [
        ("delisting", "12d2-2(b)"),
        ("delisting", "12d2-2(a)(3)"),
        ("not_read", "12d2-2(b)"),
        (None, None),
    ],
)
def test_the_company_s_own_delisting_is_never_a_flag(
    effect: Effect | None, box: Provision | None
) -> None:
    assert _with_form25(effect, box) == []


def test_a_form_15_is_never_a_flag() -> None:
    found = hand_flags(dated(1, "15-12B", "2025-06-02"), cutoff="2026-11-25")
    assert found.flags == ()
    assert found.context == ()


@pytest.mark.parametrize("stem", ["luckin", "puda"])
def test_a_recorded_delisting_marked_b_is_no_flag(
    repository_factory: RepositoryFactory, stem: str
) -> None:
    """Luckin's and Puda's 25-NSEs are read as delistings marked 12d2-2(b): the outcome."""
    found = recorded(repository_factory, stem, "2026-11-25")
    assert "exchange_struck_class" not in {flag.kind for flag in found.flags}


def test_a_stray_reading_is_refused() -> None:
    notice = dated(1, "8-K", "2025-06-02", "3.01")
    with pytest.raises(InputValidationError):
        hand_flags(
            notice,
            cutoff="2026-11-25",
            readings=[hand_reading(notice.accession_no, "class_removal", "12d2-2(b)")],
        )


def test_facts_of_another_cutoff_or_company_are_refused() -> None:
    record = hand(dated(1, "8-K", "2025-06-02", "4.02"))
    day = date(2026, 11, 25)
    with pytest.raises(InputValidationError):
        red_flags(record, build_issuer_structure(record, date(2026, 11, 24)), day)
    other = build_issuer_structure(record, day).model_copy(update={"cik": Cik.parse(7)})
    with pytest.raises(InputValidationError):
        red_flags(record, other, day)
