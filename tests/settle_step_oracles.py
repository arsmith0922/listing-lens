"""classify_pathway's answer for each recorded company on the tool day, 2026-10-31 (D86), written
by hand from the settling oracles (tests/settling_oracles.py: each match's place and quote) and
D80's and D81's oracles for the stages, never from the code. For each document read: the one
route found, the phrase shown (the first calibrated one in the text's order), how many times the
route's phrases count, and where the quote starts. The quotes themselves are the oracles'."""

from __future__ import annotations

from typing import NamedTuple

from tests import settling_oracles as o


class Shown(NamedTuple):
    filing: str
    route: str | None  # None: no phrase counts in the document
    phrase: str | None
    uses: int
    quoted: int | None


class Answer(NamedTuple):
    outcome: str
    route: str | None
    stage: str | None
    status: str
    documents: tuple[Shown, ...]


IPO, DIRECT = "traditional_ipo", "direct_listing"
Read = tuple[str, int, int]  # the filing, the route's uses, where the quote starts


def _both(route: str, phrase: str, first: Read, last: Read, stage: str = "listed") -> Answer:
    """Two documents read, one route found in each, so it settles."""
    shown = tuple(Shown(f, route, phrase, uses, quoted) for f, uses, quoted in (first, last))
    return Answer("route", route, stage, "read", shown)


def _none(outcome: str, route: str | None, stage: str | None) -> Answer:
    return Answer(outcome, route, stage, "not_needed", ())


ANSWERS = {
    "aacg": _both(
        IPO, o.LESS_ONE, ("0001145549-08-000147", 1, 5318), ("0001145549-08-000165", 1, 886)
    ),
    "agmh": _both(
        IPO, o.AN_IPO, ("0001213900-17-012457", 1, 5290), ("0001213900-18-002113", 1, 245)
    ),
    # The F-1/A counts "this is an initial public offering" and "firm commitment basis"; the 424B4
    # those two, the second use of the latter and the underwriters' option sentence.
    "aixi": _both(
        IPO, o.AN_IPO, ("0001213900-23-017726", 2, 4628), ("0001213900-23-019350", 4, 211)
    ),
    "luckin": _both(
        IPO,
        o.AN_IPO,
        ("0001047469-19-002872", 2, 5710),
        ("0001047469-19-003174", 2, 367),
        "delisted",
    ),
    "coinbase": _both(
        DIRECT,
        o.NOT_UNDERWRITTEN,
        ("0001628280-21-005373", 1, 5714),
        ("0001628280-21-006850", 1, 496),
    ),
    "spotify": _both(
        DIRECT,
        o.NOT_UNDERWRITTEN,
        ("0001193125-18-092759", 1, 3850),
        ("0001193125-18-105231", 1, 360),
    ),
    "amplitude": _both(
        DIRECT,
        o.NOT_UNDERWRITTEN,
        ("0001193125-21-271522", 1, 5608),
        ("0001193125-21-284799", 1, 352),
    ),
    # Read, and nothing counts: its true route lies outside its set (R1).
    "trans_american": Answer(
        "candidates",
        None,
        "effective",
        "read",
        (Shown("0001683168-24-000829", None, None, 0, None),),
    ),
    "ge": _none("not_established", None, None),
    "credit_suisse": _none("not_established", None, "listed"),
    "lcaa": _none("route", "spac_ipo", "deregistered"),
    "lotus": _none("route", "de_spac", "listed"),
    "puda": _none("route", "reverse_merger", "delisted"),
    "lucid": _none("route", "de_spac", "merger_completed"),
}
