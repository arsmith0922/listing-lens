"""The 6-K notice readings in the flags layer (D84), on hand-built rows and readings: each
outcome's flag or context and its fixed severity, dated and cited by the record's row; a notice
within ten days of an exchange transfer's Form 25, of a class removal marked 12d2-2(a) or of the
company's own delisting is context naming it, as of the cutoff, by the rule a 3.01 is matched by,
never a copy; regained compliance is never matched and cancels nothing; and every stray reading is
refused."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from listinglens.core.errors import InputValidationError
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.notice import NoticeOutcome, NoticeReading, NoticeUnread
from listinglens.domain.removal import Effect, Provision
from listinglens.flags.models import RedFlags
from tests.flags_rows import dated, hand_reading
from tests.notice_flags_support import hand_notice, hand_noticed

CUTOFF = "2026-11-25"
NOTICES = Path(__file__).parents[1] / "src" / "listinglens" / "flags" / "notices.py"


def shown(found: RedFlags) -> list[tuple[str, str]]:
    """Each flag's kind and date, then each context entry's kind and why it matched."""
    out = [(f.kind, f.on.isoformat()) for f in found.flags]
    return out + [(e.kind, str(e.matched_by)) for e in found.context]


@pytest.mark.parametrize(
    ("outcome", "expected"),
    [
        ("deficiency", [("exchange_deficiency_notice", "2025-03-10")]),
        ("delisting_step", [("exchange_delisting_step", "2025-03-10")]),
        ("regained", [("regained_compliance", "None")]),
        ("not_a_notice", []),
    ],
)
def test_each_outcome_gives_its_flag_or_context(
    outcome: NoticeOutcome, expected: list[tuple[str, str]]
) -> None:
    six_k = dated(1, "6-K", "2025-03-10")
    found = hand_noticed(six_k, cutoff=CUTOFF, notices=[hand_notice(six_k, outcome)])
    assert shown(found) == expected
    assert all(f.severity == "high" and f.item is None and f.period is None for f in found.flags)


@pytest.mark.parametrize("reason", ["not_text", "not_utf8", "no_phrase"])
def test_an_unread_document_gives_nothing(reason: NoticeUnread) -> None:
    six_k = dated(1, "6-K", "2025-03-10")
    found = hand_noticed(six_k, cutoff=CUTOFF, notices=[hand_notice(six_k, None, reason)])
    assert (found.flags, found.context) == ((), ())


def test_a_notice_is_dated_and_cited_by_the_record_s_row() -> None:
    """Its period (reportDate) is never its date, and the reading carries none."""
    six_k = dated(1, "6-K", "2025-03-10", period="2025-02-28")
    found = hand_noticed(six_k, cutoff=CUTOFF, notices=[hand_notice(six_k, "deficiency")])
    (flag,) = found.flags
    assert (flag.on.isoformat(), flag.filing.form_type) == ("2025-03-10", "6-K")
    assert (flag.filing.accession_no, flag.filing.filed_date) == (
        six_k.accession_no,
        six_k.filed_date,
    )


def test_regained_compliance_cancels_no_earlier_flag() -> None:
    notice, regained = dated(1, "6-K", "2025-03-10"), dated(2, "6-K", "2025-06-10")
    found = hand_noticed(
        notice,
        regained,
        cutoff=CUTOFF,
        notices=[hand_notice(notice, "deficiency"), hand_notice(regained, "regained")],
    )
    assert shown(found) == [
        ("exchange_deficiency_notice", "2025-03-10"),
        ("regained_compliance", "None"),
    ]


def _transfer(notice_day: str, outcome: NoticeOutcome = "deficiency") -> list[tuple[str, str]]:
    """A listing, then a Form 25 on 2021-03-01 with a new 8-A12B and its certification: an
    exchange transfer (D79). A 6-K notice on the day given."""
    six_k = dated(6, "6-K", notice_day)
    found = hand_noticed(
        dated(1, "8-A12B", "2020-01-02", number="001-1"),
        dated(2, "CERTNAS", "2020-01-03", number="001-1"),
        dated(3, "25", "2021-03-01", number="001-1"),
        dated(4, "8-A12B", "2021-03-02", number="001-2"),
        dated(5, "CERTNYS", "2021-03-03", number="001-2"),
        six_k,
        cutoff=CUTOFF,
        notices=[hand_notice(six_k, outcome)],
    )
    return shown(found)


def test_a_notice_within_ten_days_of_a_transfer_is_context() -> None:
    for day in ("2021-02-19", "2021-03-11"):
        assert _transfer(day) == [("exchange_notice_matched", "exchange_transfer")]
        assert _transfer(day, "delisting_step") == [
            ("exchange_notice_matched", "exchange_transfer")
        ]
    assert _transfer("2021-02-18") == [("exchange_deficiency_notice", "2021-02-18")]
    assert _transfer("2021-03-12") == [("exchange_deficiency_notice", "2021-03-12")]


def _near(
    notice_day: str,
    effect: Effect | None,
    box: Provision | None,
    outcome: NoticeOutcome = "deficiency",
    cutoff: str = CUTOFF,
) -> list[tuple[str, str]]:
    """A 6-K notice on the day given and a 25-NSE on 2021-03-01, read as given or not at all."""
    form25 = dated(2, "25-NSE", "2021-03-01")
    readings = [] if effect is None else [hand_reading(form25.accession_no, effect, box)]
    six_k = dated(1, "6-K", notice_day)
    notices = [hand_notice(six_k, outcome)]
    return shown(hand_noticed(six_k, form25, cutoff=cutoff, readings=readings, notices=notices))


@pytest.mark.parametrize("box", ["12d2-2(a)(1)", "12d2-2(a)(2)", "12d2-2(a)(3)", "12d2-2(a)(4)"])
def test_a_notice_within_ten_days_of_a_class_removal_marked_a_is_context(box: Provision) -> None:
    for day in ("2021-02-19", "2021-03-11"):
        assert _near(day, "class_removal", box) == [("exchange_notice_matched", "class_removal")]
    assert _near("2021-03-12", "class_removal", box) == [
        ("exchange_deficiency_notice", "2021-03-12")
    ]


def test_a_notice_near_a_class_removal_marked_b_stays_a_flag() -> None:
    assert _near("2021-03-05", "class_removal", "12d2-2(b)", "delisting_step") == [
        ("exchange_delisting_step", "2021-03-05"),
        ("exchange_struck_class", "2021-03-01"),
    ]


@pytest.mark.parametrize(("effect", "box"), [("delisting", None), ("not_read", None), (None, None)])
def test_a_notice_within_ten_days_of_the_company_s_own_delisting_is_context(
    effect: Effect | None, box: Provision | None
) -> None:
    for outcome in ("deficiency", "delisting_step"):
        assert _near("2021-02-19", effect, box, outcome) == [
            ("exchange_notice_matched", "own_delisting")
        ]
    assert _near("2021-02-18", effect, box) == [("exchange_deficiency_notice", "2021-02-18")]
    assert _near("2021-03-12", effect, box) == [("exchange_deficiency_notice", "2021-03-12")]


def test_a_form_25_after_the_cutoff_matches_nothing() -> None:
    assert _near("2021-02-25", None, None, cutoff="2021-02-28") == [
        ("exchange_deficiency_notice", "2021-02-25")
    ]
    assert _near("2021-02-25", None, None, cutoff="2021-03-01") == [
        ("exchange_notice_matched", "own_delisting")
    ]


def test_regained_compliance_is_never_matched() -> None:
    assert _near("2021-02-25", None, None, "regained") == [("regained_compliance", "None")]


def _refused(*notices: NoticeReading) -> None:
    """Refused by the notice check itself, naming the reading, never by a later validator."""
    six_k = dated(1, "6-K", "2025-03-10")
    with pytest.raises(InputValidationError) as refused:
        hand_noticed(
            six_k,
            dated(2, "8-K", "2025-03-11", "3.01"),
            dated(3, "6-K/A", "2025-03-12"),
            dated(4, "6-K", "2026-11-26"),
            cutoff=CUTOFF,
            notices=notices,
        )
    assert (refused.value.field, refused.value.value) == (
        "notices",
        notices[-1].accession_no.dashed,
    )


def test_every_stray_notice_reading_is_refused() -> None:
    six_k = dated(1, "6-K", "2025-03-10")
    _refused(hand_notice(six_k, "deficiency", cik=Cik.parse(7654321)))  # another company
    _refused(hand_notice(AccessionNumber.parse("0009999999-25-000001"), "deficiency"))  # absent
    _refused(hand_notice(dated(2, "8-K", "2025-03-11", "3.01"), "deficiency"))  # not a 6-K
    _refused(hand_notice(dated(3, "6-K/A", "2025-03-12"), "deficiency"))  # an amendment
    _refused(hand_notice(dated(4, "6-K", "2026-11-26"), "deficiency"))  # after the cutoff
    _refused(hand_notice(six_k, "deficiency"), hand_notice(six_k, "regained"))  # twice


def test_the_match_is_the_3_01_rule_itself_never_a_copy() -> None:
    """flags/notices.py imports items' matched and holds no day count, no date arithmetic and
    no call to abs or timedelta of its own."""
    tree = ast.parse(NOTICES.read_text(encoding="utf-8"))
    imported = {
        (node.module, alias.name)
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
    }
    assert ("listinglens.flags.items", "matched") in imported
    names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    assert not names & {"NOTICE_DAYS", "abs", "timedelta"}
    subtractions = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Sub)
    ]
    assert subtractions == []
    calls = {
        node.func.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    assert "matched" in calls
