"""The auditor-change and going-concern readings in the flags layer (D87 commit 3), on hand-built
rows and readings: a reported change is a medium flag saying who ended the engagement, existing
doubt a high flag saying whose words it is in, each dated and cited by the record's row; an
annual report's doubt has its period and a 6-K's has none; an alleviation, alone or kept beside
existing doubt, is context that cancels nothing; every mention and unread document gives nothing;
and every stray reading is refused before any is applied."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

import pytest
from pydantic import ValidationError

from listinglens.core.errors import InputValidationError
from listinglens.domain.citation import PassageLocator
from listinglens.domain.filing import FilingRef
from listinglens.domain.identifiers import Cik
from listinglens.domain.warning import (
    AuditorOutcome,
    AuditorReading,
    EndedBy,
    GoingConcernOutcome,
    GoingConcernReading,
    SaidBy,
)
from listinglens.flags.build import red_flags
from listinglens.flags.items import flag
from listinglens.flags.models import DETAILS, SEVERITY, Detail, FlagKind, RedFlags
from listinglens.issuer.build import build_issuer_structure
from tests.flags_rows import dated
from tests.routes_records import hand
from tests.routes_support import HAND

CUTOFF = date(2026, 11, 25)
REFUSED = (InputValidationError, ValidationError)


def passage(ref: FilingRef, start: int = 10, cik: Cik = HAND) -> PassageLocator:
    return PassageLocator(
        cik=cik,
        accession_no=ref.accession_no,
        document_name="doc.htm",
        section_label="Auditor change",
        anchor_text="x" * 20,
        byte_start=0,
        byte_end=500,
        char_start=start,
        char_end=start + 20,
    )


def auditor(
    ref: FilingRef, outcome: AuditorOutcome = "change", ended: EndedBy | None = "dismissed",
    cik: Cik = HAND,
) -> AuditorReading:  # fmt: skip
    return AuditorReading(
        cik=cik,
        accession_no=ref.accession_no,
        document_name="doc.htm",
        text_rules="1",
        reading_rules="1",
        outcome=outcome,
        ended_by=ended if outcome == "change" else None,
        not_read=None,
        quote=passage(ref, cik=cik),
    )


def concern(
    ref: FilingRef, outcome: GoingConcernOutcome = "existing", said: SaidBy = "company",
    beside: bool = False,
) -> GoingConcernReading:  # fmt: skip
    return GoingConcernReading(
        cik=HAND,
        accession_no=ref.accession_no,
        document_name="doc.htm",
        text_rules="1",
        reading_rules="1",
        outcome=outcome,
        said_by=said if outcome == "existing" else None,
        not_read=None,
        quote=passage(ref),
        alleviation=passage(ref, 200) if beside else None,
    )


def unread_concern(ref: FilingRef) -> GoingConcernReading:
    return concern(ref).model_copy(
        update={"outcome": None, "said_by": None, "not_read": "no_phrase", "quote": None}
    )


def built(
    *rows: FilingRef,
    auditor_readings: Sequence[AuditorReading] = (),
    concern_readings: Sequence[GoingConcernReading] = (),
) -> RedFlags:
    record = hand(*rows)
    facts = build_issuer_structure(record, CUTOFF)
    return red_flags(record, facts, CUTOFF, auditor=auditor_readings, concern=concern_readings)


NEW = frozenset({"reported_auditor_change", "going_concern_doubt", "going_concern_alleviated"})


def shown(found: RedFlags) -> list[tuple[str, str, str | None]]:
    """The new kinds' flags and context: an annual report's row also gives its deadlines."""
    out = [(f.kind, f.on.isoformat(), f.detail) for f in found.flags if f.kind in NEW]
    return out + [
        (e.kind, e.filing.filed_date.isoformat(), None) for e in found.context if e.kind in NEW
    ]


SIX_K = dated(1, "6-K", "2025-03-10", period="2025-02-28")


@pytest.mark.parametrize("ended", ["dismissed", "resigned", "not_stated"])
def test_a_reported_change_is_a_medium_flag_saying_who_ended_it(ended: EndedBy) -> None:
    found = built(SIX_K, auditor_readings=[auditor(SIX_K, ended=ended)])
    assert shown(found) == [("reported_auditor_change", "2025-03-10", ended)]
    (only,) = found.flags
    assert (only.severity, only.item, only.period, only.report) == ("medium", None, None, None)
    assert (only.filing.accession_no, only.filing.form_type) == (SIX_K.accession_no, "6-K")


@pytest.mark.parametrize(
    "outcome",
    ["ratification", "retelling", "conditional", "not_announcing", "letter", "no_change"],
)
def test_every_other_auditor_outcome_gives_nothing(outcome: AuditorOutcome) -> None:
    found = built(SIX_K, auditor_readings=[auditor(SIX_K, outcome)])
    assert (found.flags, found.context, found.auditor_note) == ((), (), None)


@pytest.mark.parametrize("said", ["auditor_report", "company"])
def test_existing_doubt_is_a_high_flag_saying_whose_words_it_is_in(said: SaidBy) -> None:
    found = built(SIX_K, concern_readings=[concern(SIX_K, said=said)])
    assert shown(found) == [("going_concern_doubt", "2025-03-10", said)]
    assert found.flags[0].severity == "high"
    assert found.flags[0].period is None  # a 6-K's doubt has none, whatever its row's reportDate


@pytest.mark.parametrize("form", ["20-F", "10-K", "10-K405", "10KSB"])
def test_an_annual_report_s_doubt_has_its_period(form: str) -> None:
    annual = dated(2, form, "2025-04-30", period="2024-12-31")
    found = built(annual, concern_readings=[concern(annual, said="auditor_report")])
    assert [(f.kind, f.period) for f in found.flags if f.kind in NEW] == [
        ("going_concern_doubt", date(2024, 12, 31))
    ]


def test_an_alleviation_is_context_alone_or_beside_existing_doubt() -> None:
    annual = dated(2, "20-F", "2025-04-30", period="2024-12-31")
    found = built(
        SIX_K,
        annual,
        concern_readings=[concern(SIX_K, "alleviated"), concern(annual, beside=True)],
    )
    assert shown(found) == [
        ("going_concern_doubt", "2025-04-30", "company"),
        ("going_concern_alleviated", "2025-04-30", None),
        ("going_concern_alleviated", "2025-03-10", None),
    ]


@pytest.mark.parametrize("outcome", ["hypothetical", "negated", "described", "earlier_report"])
def test_every_other_going_concern_outcome_gives_nothing(outcome: GoingConcernOutcome) -> None:
    found = built(SIX_K, concern_readings=[concern(SIX_K, outcome)])
    assert (found.flags, found.context) == ((), ())
    assert built(SIX_K, concern_readings=[unread_concern(SIX_K)]).flags == ()


def test_a_flag_before_the_window_is_history_and_each_search_reads_its_own_kind() -> None:
    old = dated(3, "6-K", "2020-01-10")
    found = built(old, SIX_K, auditor_readings=[auditor(old)], concern_readings=[concern(SIX_K)])
    assert [(f.kind, found.counted(f.on)) for f in found.flags] == [
        ("going_concern_doubt", True),
        ("reported_auditor_change", False),
    ]


def test_each_new_kind_has_its_place_severity_and_details() -> None:
    assert (SEVERITY["reported_auditor_change"], SEVERITY["going_concern_doubt"]) == (
        "medium",
        "high",
    )
    assert {
        "reported_auditor_change": frozenset({"dismissed", "resigned", "not_stated"}),
        "going_concern_doubt": frozenset({"auditor_report", "company"}),
    } == DETAILS


@pytest.mark.parametrize(
    ("kind", "detail"),
    [
        ("reported_auditor_change", None),
        ("reported_auditor_change", "company"),
        ("going_concern_doubt", "dismissed"),
        ("going_concern_doubt", None),
        ("auditor_change", "dismissed"),
        ("late_filing_notice", "company"),
    ],
)
def test_a_detail_must_fit_its_kind(kind: FlagKind, detail: Detail | None) -> None:
    with pytest.raises(REFUSED):
        flag(kind, SIX_K, detail=detail)


def test_every_stray_reading_is_refused_before_any_is_applied() -> None:
    later = dated(4, "6-K", "2026-12-01")
    annual = dated(2, "20-F", "2025-04-30")
    eight_k = dated(5, "8-K", "2025-05-01")
    stray: list[tuple[list[AuditorReading], list[GoingConcernReading]]] = [
        ([auditor(SIX_K, cik=Cik.parse(320193))], []),  # another company's
        ([auditor(later)], []),  # a row after the cutoff
        ([auditor(dated(9, "6-K", "2025-01-01"))], []),  # a row the record does not hold
        ([auditor(annual)], []),  # the auditor search reads 6-Ks only
        ([], [concern(eight_k)]),  # the going-concern search reads 6-Ks and annual reports
        ([auditor(SIX_K), auditor(SIX_K, "no_change")], []),  # given twice
        ([], [concern(SIX_K), concern(SIX_K)]),
    ]
    for auditor_readings, concern_readings in stray:
        with pytest.raises(InputValidationError) as refused:
            built(
                SIX_K,
                later,
                annual,
                eight_k,
                auditor_readings=auditor_readings,
                concern_readings=concern_readings,
            )
        # by the layer's own check, before any is applied, never by a model after it
        assert refused.value.field in {"auditor_readings", "going_concern_readings"}
