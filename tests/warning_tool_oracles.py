"""What list_red_flags shows from the auditor-change and going-concern searches (D87 commit 3,
plan section 7), written by hand from commit 2's reading oracles and the window rules, never from
the tool. An oracle's number is its place in tests/auditor_oracles.py (1 to 32) and then in
tests/going_concern_oracles.py (33 to 62); its quote, detail and filing come from there. The
dates are the filings' own, as the company's record gives them."""

from __future__ import annotations

from collections.abc import Collection
from datetime import date
from typing import NamedTuple

from tests.auditor_oracles import ORACLES as AUDITOR
from tests.going_concern_oracles import ORACLES as CONCERN
from tests.warning_stack import page_url, warning_url

WARNING_FLAGS = frozenset({"reported_auditor_change", "going_concern_doubt"})
WARNING_CONTEXT = frozenset({"going_concern_alleviated"})
DAY = date(2026, 11, 25)  # the window from 2023-11-26
EARLIER = date(2026, 10, 31)  # the window from 2023-11-01


class Counts(NamedTuple):
    """A search's counts: status, matched, read, after_decision, limit_reached, not_in_record,
    readings, mentions_omitted and, for the going-concern search, alleviations_beside."""

    status: str
    matched: int = 0
    read: int = 0
    after_decision: int = 0
    limit_reached: int = 0
    not_in_record: int = 0
    readings: int = 0
    omitted: int = 0
    beside: int = 0


class Shown(NamedTuple):
    """One flag or mention: its oracle, its date, and the EX-16 letter its filing matched."""

    oracle: int
    on: date
    letter: str | None = None


class Expected(NamedTuple):
    auditor: Counts
    concern: Counts
    changes: tuple[Shown, ...] = ()  # reported_auditor_change, newest first
    doubts: tuple[Shown, ...] = ()  # going_concern_doubt, newest first
    auditor_mentions: tuple[Shown, ...] = ()  # the newest three, newest first
    concern_mentions: tuple[Shown, ...] = ()
    alleviated: tuple[int, ...] = ()  # going_concern_alleviated entries, by oracle
    covers: int = 0  # the note's count, 0 when it is null
    facts: tuple[tuple[str, str], ...] = ()  # the note's facts: fact and value


def oracle(number: int) -> tuple[str, str, str]:
    """The oracle's company, filing and document."""
    found = AUDITOR[number - 1] if number <= len(AUDITOR) else CONCERN[number - len(AUDITOR) - 1]
    return found.stem, found.filing, found.document


_FOREIGN = (("filer_category", "Non-accelerated filer"), ("filer_forms", "foreign_issuer_forms"))
_AGM_LETTERS = {
    13: "ea020576301ex16-1_agmgroup.htm",
    12: "ea020265001ex99-1_agmgroup.htm",  # typed EX-16.1 in the search
    11: "ea181339ex16-1_agmgrouphold.htm",
    9: "ea158257ex16-1_agmgroup.htm",
    5: "f6k032819ex16-1_agmgrouphold.htm",
}
_AGM_DATES = {
    13: date(2024, 5, 10),
    12: date(2024, 3, 27),
    11: date(2023, 7, 6),
    9: date(2022, 4, 11),
    5: date(2019, 3, 29),
    4: date(2018, 1, 5),
}
_NONE = Counts("read")
_NOT_NEEDED = Counts("not_needed")
EXPECTED: dict[str, Expected] = {
    "aacg": Expected(
        Counts("read", matched=3, read=2, after_decision=1, readings=2),
        _NONE,
        changes=(Shown(2, date(2023, 7, 3)), Shown(1, date(2015, 8, 12))),
        covers=2,
        facts=(("business_address", "F4"), *_FOREIGN),
    ),
    "agmh": Expected(
        Counts("read", matched=10, read=10, readings=10, omitted=1),
        Counts("read", matched=6, read=4, limit_reached=2, readings=4),
        changes=tuple(Shown(n, on, _AGM_LETTERS.get(n)) for n, on in _AGM_DATES.items()),
        doubts=(Shown(36, date(2021, 9, 29)), Shown(35, date(2021, 4, 22))),
        auditor_mentions=(
            Shown(10, date(2022, 11, 16)),
            Shown(8, date(2021, 11, 17)),
            Shown(7, date(2020, 11, 18)),
        ),
        concern_mentions=(Shown(38, date(2023, 11, 13)), Shown(37, date(2022, 5, 17))),
        covers=6,
        facts=(("business_address", "K3"), *_FOREIGN),
    ),
    "aixi": Expected(
        Counts("read", matched=2, read=2, readings=2),
        Counts("read", matched=5, read=5, readings=5),
        changes=(
            Shown(15, date(2026, 5, 5)),
            Shown(14, date(2023, 12, 8), "ea189751ex16-1_xiaoicorp.htm"),
        ),
        doubts=(
            Shown(43, date(2026, 10, 1)),
            Shown(42, date(2026, 5, 15)),
            Shown(41, date(2025, 12, 31)),
            Shown(40, date(2025, 5, 15)),
            Shown(39, date(2024, 4, 30)),
        ),
        covers=2,
        facts=(("business_address", "F4"), *_FOREIGN),
    ),
    "credit_suisse": Expected(
        _NONE,
        Counts("read", matched=2, read=2, not_in_record=10, readings=2),
        concern_mentions=(Shown(45, date(2023, 4, 24)), Shown(44, date(2016, 3, 24))),
    ),
    "lotus": Expected(
        Counts("read", matched=1, read=1, readings=1),
        Counts("read", matched=6, read=6, readings=6),
        changes=(Shown(16, date(2025, 12, 31)),),
        doubts=(
            Shown(51, date(2026, 9, 14)),
            Shown(50, date(2026, 4, 28)),
            Shown(48, date(2025, 9, 11)),
            Shown(47, date(2025, 4, 30)),
            Shown(46, date(2024, 4, 22)),
        ),
        concern_mentions=(Shown(49, date(2025, 12, 31)),),
        covers=1,
        facts=(("business_address", "F4"), *_FOREIGN),
    ),
    "luckin": Expected(
        Counts("read", matched=4, read=3, after_decision=1, readings=3),
        Counts("read", matched=2, read=2, readings=2),
        changes=(
            Shown(19, date(2022, 4, 14)),
            Shown(18, date(2021, 4, 15)),
            Shown(17, date(2020, 9, 18)),
        ),
        concern_mentions=(Shown(53, date(2022, 4, 14)), Shown(52, date(2021, 9, 21))),
        covers=3,
        facts=(("business_address", "F4"),),
    ),
    "cnfinance": Expected(
        Counts("read", matched=4, read=2, after_decision=2, readings=2),
        _NONE,
        changes=(
            Shown(23, date(2026, 11, 13), "ea031204201ex16-1.htm"),
            Shown(21, date(2024, 12, 6), "ea022373301ex16-1_cnfinance.htm"),
        ),
        covers=2,
        facts=(("business_address", "F4"), *_FOREIGN),
    ),
    "ddc": Expected(
        Counts("read", matched=8, read=7, after_decision=1, readings=7, omitted=2),
        Counts("read", matched=5, read=5, readings=5),
        changes=(
            Shown(28, date(2024, 10, 4), "ea021676201ex16-1_ddcenter.htm"),
            Shown(26, date(2024, 8, 30)),
        ),
        doubts=(
            Shown(58, date(2026, 4, 21)),
            Shown(57, date(2025, 5, 15)),
            Shown(56, date(2025, 1, 28)),
            Shown(55, date(2024, 11, 19)),
        ),
        auditor_mentions=(
            Shown(32, date(2026, 6, 10)),
            Shown(31, date(2025, 7, 11)),
            Shown(30, date(2025, 6, 6)),
        ),
        concern_mentions=(Shown(54, date(2024, 8, 30)),),
        covers=2,
        facts=_FOREIGN,
    ),
    "trans_american": Expected(
        _NOT_NEEDED,
        Counts("read", matched=2, read=2, readings=2),
        doubts=(Shown(60, date(2025, 7, 17)), Shown(59, date(2024, 7, 2))),
    ),
    "lcaa": Expected(
        _NOT_NEEDED,
        Counts("read", matched=2, read=2, readings=2, beside=1),
        doubts=(Shown(62, date(2023, 3, 31)), Shown(61, date(2022, 3, 28))),
        alleviated=(61,),
    ),
    "puda": Expected(_NOT_NEEDED, _NONE),
    "coinbase": Expected(_NOT_NEEDED, _NONE),
    "lucid": Expected(_NOT_NEEDED, _NONE),
    "ge": Expected(_NOT_NEEDED, _NOT_NEEDED),
}


def at_earlier(stem: str) -> Expected:
    """The same at 2026-10-31, but for CNFinance, whose 2026-11-13 change is after it."""
    found = EXPECTED[stem]
    if stem != "cnfinance":
        return found
    return found._replace(
        auditor=Counts("read", matched=2, read=1, after_decision=1, readings=1),
        changes=found.changes[1:],
        covers=1,
    )


# The documents each search fetches at 2026-11-25, by oracle, in the order fetched: each filing
# newest first, its documents in rank order until one decides. A document both searches read is
# fetched once, by the auditor search, and served from the cache after.
READS: dict[str, tuple[tuple[int, ...], tuple[int, ...]]] = {
    "aacg": ((2, 1), ()),
    "agmh": ((13, 12, 11, 10, 9, 8, 7, 6, 5, 4), (38, 37, 36, 35)),
    "aixi": ((15, 14), (43, 42, 41, 40, 39)),
    "credit_suisse": ((), (45, 44)),
    "lotus": ((16,), (51, 50, 49, 48, 47, 46)),  # 49 is 16's document
    "luckin": ((19, 18, 17), (53, 52)),
    "cnfinance": ((23, 21), ()),
    "ddc": ((32, 31, 30, 29, 28, 26, 25), (58, 57, 56, 55, 54)),  # 54 is 26's document
    "trans_american": ((), (60, 59)),
    "lcaa": ((), (62, 61)),
}


def warning_requests(stem: str, day: date, fetched: Collection[str] = ()) -> list[str]:
    """What list_red_flags asks for after the notice step: each needed search's page, then each
    document it fetches, never one already fetched, by these searches or by an earlier step."""
    expected = EXPECTED[stem] if day >= DAY else at_earlier(stem)
    auditor, concern = READS.get(stem, ((), ()))
    if day < DAY and stem == "cnfinance":
        auditor = (21,)
    asked: list[str] = []
    for search, counts, numbers in (
        ("auditor", expected.auditor, auditor),
        ("going_concern", expected.concern, concern),
    ):
        if counts.status == "not_needed":
            continue
        asked.append(page_url(search, stem))
        asked += [warning_url(*oracle(n)) for n in numbers]
    return [url for url in dict.fromkeys(asked) if url not in fetched]
