"""8-K items and Item 3.01 in the flags layer (D82), on hand-built rows: each flag item and its
fixed severity, one flag per item, the 2004-08-23 line, the format rule, an 8-K/A never read, and
when a 3.01 is context: within ten days of an exchange transfer's Form 25, of a class removal
marked 12d2-2(a), or of the company's own delisting, as of the cutoff."""

from __future__ import annotations

import pytest

from listinglens.domain.removal import Effect, Provision
from listinglens.flags.models import RedFlags
from tests.flags_rows import dated, hand_flags, hand_reading, kinds

CUTOFF = "2026-11-25"


@pytest.mark.parametrize(
    ("item", "kind", "severity"),
    [
        ("3.01", "listing_notice", "high"),
        ("4.02", "non_reliance", "high"),
        ("1.03", "bankruptcy", "high"),
        ("4.01", "auditor_change", "medium"),
        ("2.04", "obligation_triggered", "medium"),
    ],
)
def test_each_flag_item_gives_its_kind_and_fixed_severity(
    item: str, kind: str, severity: str
) -> None:
    found = hand_flags(dated(1, "8-K", "2025-03-03", f"{item},9.01"), cutoff=CUTOFF)
    assert [(f.kind, f.severity, f.item, f.on.isoformat()) for f in found.flags] == [
        (kind, severity, item, "2025-03-03")
    ]
    assert found.flags[0].filing.accession_no.dashed == "0001234567-25-000001"


def test_two_flag_items_on_one_8k_give_two_flags_in_the_record_s_order() -> None:
    found = hand_flags(dated(1, "8-K", "2025-03-03", "4.01,4.02,8.01,9.01"), cutoff=CUTOFF)
    assert [(f.kind, f.item) for f in found.flags] == [
        ("auditor_change", "4.01"),
        ("non_reliance", "4.02"),
    ]
    assert {f.filing.accession_no.dashed for f in found.flags} == {"0001234567-25-000001"}


def test_items_are_read_only_from_2004_08_23() -> None:
    found = hand_flags(
        dated(1, "8-K", "2004-08-20", "4.02"),
        dated(2, "8-K", "2004-08-23", "4.02"),
        cutoff="2005-01-31",
    )
    assert kinds(found) == [("non_reliance", "2004-08-23")]


def test_an_8k_with_a_piece_in_another_format_is_not_read() -> None:
    found = hand_flags(dated(1, "8-K", "2025-03-03", "4.02,9"), cutoff=CUTOFF)
    assert found.flags == ()
    assert found.context == ()


def test_an_8k_amendment_is_never_read() -> None:
    found = hand_flags(dated(1, "8-K/A", "2025-03-03", "3.01,4.02,1.03,5.02"), cutoff=CUTOFF)
    assert found.flags == ()
    assert found.context == ()


def test_item_5_02_is_context_beside_any_flag() -> None:
    found = hand_flags(dated(1, "8-K", "2025-03-03", "4.01,5.02"), cutoff=CUTOFF)
    assert kinds(found) == [("auditor_change", "2025-03-03")]
    assert [e.kind for e in found.context] == ["officer_change"]


def _shown(found: RedFlags) -> list[tuple[str, str]]:
    """Each flag's kind and date, then each context entry's kind and why it matched."""
    shown: list[tuple[str, str]] = [(f.kind, f.on.isoformat()) for f in found.flags]
    shown.extend((e.kind, str(e.matched_by)) for e in found.context)
    return shown


def _transfer(notice_day: str) -> list[tuple[str, str]]:
    """A listing (8-A12B and its certification), then a Form 25 on 2021-03-01 with a new 8-A12B
    the next day and its certification: an exchange transfer (D79). A 3.01 on the day given."""
    found = hand_flags(
        dated(1, "8-A12B", "2020-01-02", number="001-1"),
        dated(2, "CERTNAS", "2020-01-03", number="001-1"),
        dated(3, "25", "2021-03-01", number="001-1"),
        dated(4, "8-A12B", "2021-03-02", number="001-2"),
        dated(5, "CERTNYS", "2021-03-03", number="001-2"),
        dated(6, "8-K", notice_day, "3.01"),
        cutoff=CUTOFF,
    )
    return _shown(found)


def test_a_3_01_within_ten_days_of_a_transfer_is_context() -> None:
    assert _transfer("2021-02-19") == [("listing_notice_matched", "exchange_transfer")]
    assert _transfer("2021-03-11") == [("listing_notice_matched", "exchange_transfer")]
    assert _transfer("2021-02-18") == [("listing_notice", "2021-02-18")]
    assert _transfer("2021-03-12") == [("listing_notice", "2021-03-12")]


def _near_form25(
    notice_day: str, effect: Effect | None, box: Provision | None, cutoff: str = CUTOFF
) -> list[tuple[str, str]]:
    """A 3.01 on the day given and a 25-NSE on 2021-03-01, read as given or not read at all."""
    form25 = dated(2, "25-NSE", "2021-03-01")
    readings = [] if effect is None else [hand_reading(form25.accession_no, effect, box)]
    found = hand_flags(
        dated(1, "8-K", notice_day, "3.01"), form25, cutoff=cutoff, readings=readings
    )
    return _shown(found)


@pytest.mark.parametrize("box", ["12d2-2(a)(1)", "12d2-2(a)(2)", "12d2-2(a)(3)", "12d2-2(a)(4)"])
def test_a_3_01_within_ten_days_of_a_class_removal_marked_a_is_context(box: Provision) -> None:
    assert _near_form25("2021-02-19", "class_removal", box) == [
        ("listing_notice_matched", "class_removal")
    ]
    assert _near_form25("2021-03-11", "class_removal", box) == [
        ("listing_notice_matched", "class_removal")
    ]
    assert _near_form25("2021-03-12", "class_removal", box) == [("listing_notice", "2021-03-12")]


def test_a_3_01_near_a_class_removal_marked_b_or_c_or_unmarked_stays_a_flag() -> None:
    assert _near_form25("2021-03-05", "class_removal", "12d2-2(c)") == [
        ("listing_notice", "2021-03-05")
    ]
    assert _near_form25("2021-03-05", "class_removal", None) == [("listing_notice", "2021-03-05")]
    assert _near_form25("2021-03-05", "class_removal", "12d2-2(b)") == [
        ("listing_notice", "2021-03-05"),
        ("exchange_struck_class", "2021-03-01"),
    ]


@pytest.mark.parametrize(
    ("effect", "box"),
    [("delisting", "12d2-2(b)"), ("delisting", None), ("not_read", "12d2-2(b)"), (None, None)],
)
def test_a_3_01_within_ten_days_of_the_company_s_own_delisting_is_context(
    effect: Effect | None, box: Provision | None
) -> None:
    """A delisting read or not read, or a Form 25 with no reading: the outcome's own notice."""
    assert _near_form25("2021-02-19", effect, box) == [("listing_notice_matched", "own_delisting")]
    assert _near_form25("2021-02-18", effect, box) == [("listing_notice", "2021-02-18")]


def test_a_form_25_after_the_cutoff_matches_nothing() -> None:
    assert _near_form25("2021-02-25", None, None, cutoff="2021-02-28") == [
        ("listing_notice", "2021-02-25")
    ]
    assert _near_form25("2021-02-25", None, None, cutoff="2021-03-01") == [
        ("listing_notice_matched", "own_delisting")
    ]


def test_late_filing_notices_carry_their_period_and_an_amended_notice_is_not_counted() -> None:
    found = hand_flags(
        dated(1, "NT 10-K", "2025-03-31", period="2024-12-31"),
        dated(2, "NT 10-Q", "2025-05-15"),
        dated(3, "NT 20-F", "2025-04-30", period="2024-12-31"),
        dated(4, "NT 10-K/A", "2025-04-02", period="2024-12-31"),
        cutoff=CUTOFF,
    )
    assert [
        (f.kind, f.severity, f.on.isoformat(), f.period and f.period.isoformat())
        for f in found.flags
    ] == [
        ("late_filing_notice", "medium", "2025-05-15", None),
        ("late_filing_notice", "medium", "2025-04-30", "2024-12-31"),
        ("late_filing_notice", "medium", "2025-03-31", "2024-12-31"),
    ]


def test_the_context_forms() -> None:
    found = hand_flags(
        dated(1, "10-K/A", "2025-01-02"),
        dated(2, "10-Q/A", "2025-01-03"),
        dated(3, "20-F/A", "2025-01-04"),
        dated(4, "40-F/A", "2025-01-05"),
        dated(5, "10KSB/A", "2025-01-06"),
        dated(6, "10QSB/A", "2025-01-07"),
        dated(7, "UPLOAD", "2025-01-08"),
        dated(8, "CORRESP", "2025-01-09"),
        dated(9, "8-K/A", "2025-01-10", "5.02"),
        cutoff=CUTOFF,
    )
    assert [e.kind for e in found.context] == [
        "comment_response",
        "comment_letter",
        *["amended_periodic_report"] * 6,
    ]
    assert found.flags == ()
