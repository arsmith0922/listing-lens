"""D96's hand oracles for Jingrui Wang Pu and Lafayette Energy, copied by hand from the rows of
their recorded records and from the recorded search pages, never from the code. Each day gives the
parts of classify_pathway's answer D96 decides: the entry, the stage and stages, the events, the
other registrations and each search. A filing is written as the tool shows it."""

from __future__ import annotations

from typing import Final, NamedTuple

Shown = dict[str, object]


def _filing(cik: str, accession: str, form: str, filed: str) -> Shown:
    folder = f"{int(cik)}/{accession.replace('-', '')}"
    return {
        "kind": "sec_record", "cik": cik, "record": "submissions", "field": "filing",
        "accession_no": accession, "form_type": form, "filed_date": filed,
        "index_url": f"https://www.sec.gov/Archives/edgar/data/{folder}/",
    }  # fmt: skip


class Day(NamedTuple):
    """One company on one day, its one search answered as recorded unless failing says it is not."""

    stem: str
    on: str
    failing: bool
    outcome: str
    route: str | None
    stage: str | None
    stages: list[Shown]
    registration: Shown
    others: list[Shown]
    events: list[Shown]
    lookups: list[Shown]
    settled: str | None
    documents: list[tuple[str, int]]  # each document read: its filing, and how many phrases


def _stage(name: str, on: str, filing: Shown) -> Shown:
    return {"stage": name, "on": on, "filings": [filing]}


def _event(kind: str, filing: Shown) -> Shown:
    return {"kind": kind, "filing": filing}


def _lookup(number: str, order: Shown, *, failing: bool = False) -> Shown:
    return {
        "file_number": number,
        "status": "unavailable" if failing else "read",
        "staff_actions": [order],
        "order": None if failing else order,
        "document": None if failing else "filename1.pdf",
        "error": "upstream_error" if failing else None,
    }


# Jingrui Wang Pu, CIK 0001998284, eleven rows. Five drafts on 377-07216 (DRS 2024-05-06, DRS/A
# 2024-06-28, 2024-08-26, 2024-10-10 and 2025-01-14), then 333-285871: F-1 2025-03-18, F-1/A
# 2025-04-21 and 2025-08-15. The order, 2026-07-10. Then 333-298785: F-1 2026-09-08, F-1/A
# 2026-11-12. No EFFECT and no RW.
_J = "0001998284"
J_FIRST = _filing(_J, "0001104659-25-024588", "F-1", "2025-03-18")
J_ORDER = _filing(_J, "9999999997-26-001188", "SEC STAFF ACTION", "2026-07-10")
J_SECOND = _filing(_J, "0001104659-26-105582", "F-1", "2026-09-08")


def _j_first(state: str, order: Shown | None) -> Shown:
    return {
        "file_number": "333-285871", "began": J_FIRST, "drafts": 5, "first_draft": "2024-05-06",
        "amendments": 2, "post_effective_amendments": 0, "abandonment": state,
        "abandoned_by": order,
    }  # fmt: skip


def _j_second(amendments: int) -> Shown:
    return {
        "file_number": "333-298785", "began": J_SECOND, "drafts": 0, "first_draft": None,
        "amendments": amendments, "post_effective_amendments": 0, "abandonment": "not_needed",
        "abandoned_by": None,
    }  # fmt: skip


def _j_other(state: str, order: Shown | None) -> Shown:
    return {
        "file_number": "333-285871", "kind": "offering", "began_on": "2025-03-18",
        "latest_on": "2025-08-15", "statements": 3, "drafts": 5, "first_draft": "2024-05-06",
        "effective": None, "withdrawn": None, "abandonment": state, "abandoned_by": order,
    }  # fmt: skip


_J_BEGAN = _stage("in_registration", "2025-03-18", J_FIRST)
_J_AGAIN = _stage("in_registration", "2026-09-08", J_SECOND)
_J_FILED, _J_FILED_AGAIN = (_event("registration_filed", f) for f in (J_FIRST, J_SECOND))
_J_READ, _J_FAILED = (_lookup("333-285871", J_ORDER, failing=failing) for failing in (False, True))
_JW, _SAME, _IPO = "jingrui_wang_pu", "candidates", "traditional_ipo"
# On its first three days its latest statement's index page was never recorded, so it reads as
# filing_not_found and nothing settles. On 2026-12-19 D95's window settles it, one phrase found.
JINGRUI_DAYS: Final = (
    Day(_JW, "2026-07-09", False, _SAME, None, "in_registration", [_J_BEGAN],
        _j_first("not_needed", None), [], [_J_FILED], [], None, []),
    Day(_JW, "2026-07-10", False, _SAME, None, "abandoned",
        [_J_BEGAN, _stage("abandoned", "2026-07-10", J_ORDER)], _j_first("abandoned", J_ORDER), [],
        [_J_FILED, _event("abandoned", J_ORDER)], [_J_READ], None, []),
    Day(_JW, "2026-07-10", True, _SAME, None, None, [_J_BEGAN], _j_first("unavailable", None), [],
        [_J_FILED], [_J_FAILED], None, []),
    Day(_JW, "2026-09-08", False, _SAME, None, "in_registration", [_J_AGAIN], _j_second(0),
        [_j_other("abandoned", J_ORDER)], [_J_FILED_AGAIN], [_J_READ], None, []),
    Day(_JW, "2026-12-19", False, "route", "traditional_ipo", "in_registration", [_J_AGAIN],
        _j_second(1), [_j_other("abandoned", J_ORDER)], [_J_FILED_AGAIN], [_J_READ],
        "traditional_ipo", [("0001104659-26-125497", 1)]),
    Day(_JW, "2026-12-19", True, "route", "traditional_ipo", "in_registration", [_J_AGAIN],
        _j_second(1), [_j_other("unavailable", None)], [_J_FILED_AGAIN], [_J_FAILED],
        "traditional_ipo", [("0001104659-26-125497", 1)]),
)  # fmt: skip

# Lafayette Energy, CIK 0001936031, nineteen rows, no overflow page. A D of 2022-07-08. Two drafts
# on 377-06472 (DRS 2022-11-23, DRS/A 2023-01-06), then 333-270446: S-1 2023-03-10, S-1/A
# 2023-03-29, 2023-04-27 and 2023-05-18, RW 2023-08-17. Then 333-276319: S-1 2023-12-29 and nine
# S-1/As from 2024-04-25 to 2025-03-19. The order, 2026-08-07. No EFFECT. The window's cover says
# "This is a firm commitment initial public offering", the sixth calibrated phrase (D97), so it
# settles on each day, whatever the abandonment search gave.
_L = "0001936031"
L_FIRST = _filing(_L, "0001654954-23-016103", "S-1", "2023-12-29")
L_ORDER = _filing(_L, "9999999997-26-001309", "SEC STAFF ACTION", "2026-08-07")
L_RW = _filing(_L, "0001654954-23-010984", "RW", "2023-08-17")


def _l_entry(state: str, order: Shown | None) -> Shown:
    return {
        "file_number": "333-276319", "began": L_FIRST, "drafts": 0, "first_draft": None,
        "amendments": 9, "post_effective_amendments": 0, "abandonment": state,
        "abandoned_by": order,
    }  # fmt: skip


_L_OTHERS: list[Shown] = [
    {
        "file_number": "333-270446", "kind": "offering", "began_on": "2023-03-10",
        "latest_on": "2023-05-18", "statements": 4, "drafts": 2, "first_draft": "2022-11-23",
        "effective": None, "withdrawn": L_RW, "abandonment": "not_needed", "abandoned_by": None,
    }
]  # fmt: skip
_L_BEGAN = _stage("in_registration", "2023-12-29", L_FIRST)
_L_ENDED = _stage("abandoned", "2026-08-07", L_ORDER)
_L_FILED, _L_ABANDONED = _event("registration_filed", L_FIRST), _event("abandoned", L_ORDER)
_LE, _READ = "lafayette_energy", [("0001654954-25-003034", 1)]
LAFAYETTE_DAYS: Final = (
    Day(_LE, "2026-08-06", False, "route", _IPO, "in_registration", [_L_BEGAN],
        _l_entry("not_needed", None), _L_OTHERS, [_L_FILED], [], _IPO, _READ),
    *(
        Day(_LE, on, False, "route", _IPO, "abandoned", [_L_BEGAN, _L_ENDED],
            _l_entry("abandoned", L_ORDER), _L_OTHERS, [_L_FILED, _L_ABANDONED],
            [_lookup("333-276319", L_ORDER)], _IPO, _READ)
        for on in ("2026-08-07", "2026-12-19")
    ),
    Day(_LE, "2026-12-19", True, "route", _IPO, None, [_L_BEGAN], _l_entry("unavailable", None),
        _L_OTHERS, [_L_FILED], [_lookup("333-276319", L_ORDER, failing=True)], _IPO, _READ),
)  # fmt: skip
DAYS: Final = (*JINGRUI_DAYS, *LAFAYETTE_DAYS)
