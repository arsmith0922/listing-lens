"""list_red_flags' 6-K notice part through the tool (D84), written by hand from the recorded
searches and submissions JSON, never from the code: for each company whose record holds a 6-K, the
documents the tool reads at 2026-11-25, newest first (the press release before the cover, as the
recorded search names them), each a notice or a mention; at 2026-10-31 the same, less any filed
after it. AGM Group's two oldest matches are past the limit of 20. Each quote is commit 2's oracle
for that document (tests/notice_oracles.py and tests/notice_oracles_more.py)."""

from __future__ import annotations

from datetime import date
from typing import NamedTuple

from tests.notice_stack import NOTICE_CIKS, document_url, search_url

SIX_FLAGS = frozenset({"exchange_deficiency_notice", "exchange_delisting_step"})
SIX_CONTEXT = frozenset({"exchange_notice_matched", "regained_compliance"})
CIKS = {
    "agmh": 1705402,
    "aixi": 1935172,
    "aacg": 1420529,
    "luckin": 1767582,
    "lotus": 1962746,
    "credit_suisse": 1053092,
    **NOTICE_CIKS,
}


class Doc(NamedTuple):
    filed: str
    accession: str
    document: str
    mention: bool = False  # read to not_a_notice: a mention, never a flag or context


DOCS: dict[str, tuple[Doc, ...]] = {
    "agmh": (
        Doc("2026-10-13", "0001185185-26-004716", "agmhex99-1.htm"),
        Doc("2026-08-12", "0001185185-26-003430", "agmhex99-1.htm"),
        Doc("2026-05-26", "0001185185-26-002113", "agmh6k052626.htm"),
        Doc("2025-10-14", "0001185185-25-001432", "agmhex99-1.htm"),
        Doc("2025-09-23", "0001185185-25-001265", "agmhex4-1.htm", True),  # an EX-4.1
        Doc("2025-06-20", "0001213900-25-056256", "ea024633801ex99-1_agmgroup.htm"),
        Doc("2025-06-09", "0001213900-25-052376", "ea024509101ex99-1_agmgroup.htm"),
        Doc("2025-05-15", "0001213900-25-043600", "ea024214101ex99-1_agmgroup.htm", True),
        Doc("2025-04-04", "0001213900-25-029052", "ea0236848-6k_agmgroup.htm"),
        Doc("2025-03-19", "0001213900-25-025133", "ea023494201ex99-1_agmgroup.htm"),
        Doc("2024-09-18", "0001213900-24-079913", "ea021488901-6k_agmgroup.htm"),
        Doc("2024-07-19", "0001213900-24-063028", "ea0209727-6k_agmgroup.htm"),
        Doc("2024-06-21", "0001213900-24-054798", "ea020822201-6k_agmgroup.htm"),
        Doc("2024-05-24", "0001213900-24-046674", "ea0206717-6k_agmgroup.htm"),
        Doc("2023-11-14", "0001213900-23-087003", "ea188275-f6k_agmgroup.htm"),
        Doc("2023-08-08", "0001213900-23-064579", "ea183059-6k_agmgrouphold.htm"),
        Doc("2023-05-19", "0001213900-23-041607", "ea178950-6k_agmgrouphold.htm"),
        Doc("2021-12-13", "0001213900-21-064960", "ea152136ex10-2_agmgrouphold.htm", True),
        Doc("2020-07-27", "0001213900-20-018669", "ea124368ex99-1_agmgroup.htm"),
        Doc("2020-04-01", "0001213900-20-008272", "ea120210-6k_agmgroup.htm"),
    ),
    "aixi": (
        Doc("2026-08-07", "0001213900-26-086721", "ea0301084-6k_xiao1.htm"),
        Doc("2026-06-03", "0001213900-26-064535", "ea029317701ex99-1.htm"),
        Doc("2025-12-23", "0001213900-25-125474", "ea027076901ex99-1_xiao1.htm"),
        Doc("2024-10-28", "0001213900-24-091186", "ea0218689-6k_xiao1corp.htm", True),
        Doc("2024-09-11", "0001213900-24-077517", "ea021420901ex99-1_xiao1corp.htm"),
        Doc("2024-07-15", "0001213900-24-061202", "ea020941301ex99-1_xiao1.htm"),
    ),
    "aacg": (
        Doc("2025-05-19", "0001104659-25-050225", "tm2515524d1_6k.htm", True),
        Doc("2025-05-14", "0001104659-25-048600", "tm2514924d1_ex99-1.htm"),
        Doc("2024-12-03", "0001104659-24-124894", "tm2429881d1_ex99-1.htm"),
        Doc("2024-06-03", "0001104659-24-067846", "tm2416130d1_6k.htm"),
        Doc("2023-12-15", "0001104659-23-126382", "tm2332890d1_ex99-1.htm"),
        Doc("2020-05-14", "0001564590-20-025524", "aacg-ex991_6.htm"),
        Doc("2018-02-06", "0001104659-18-006849", "a18-5475_1ex99d2.htm", True),
    ),
    "luckin": (
        Doc("2020-06-26", "0001104659-20-077150", "a20-23516_2ex99d1.htm"),
        Doc("2020-06-23", "0001104659-20-075861", "a20-23212_1ex99d1.htm"),
        Doc("2020-05-19", "0001104659-20-063497", "a20-20057_1ex99d1.htm"),
    ),
    "lotus": (Doc("2026-11-02", "0001104659-26-121492", "tm2628740d1_ex99-1.htm"),),
    "credit_suisse": (),  # searched; the search matches nothing
    "cnfinance": (
        Doc("2025-10-14", "0001213900-25-098290", "ea026112301ex99-1_cnfinance.htm"),
        Doc("2025-04-18", "0001213900-25-033380", "ea023882401ex99-1cnfinan.htm"),
    ),
    "ddc": (
        Doc("2026-11-20", "0001213900-26-122713", "ea031299701ex99-1.htm", True),
        Doc("2026-06-10", "0001213900-26-067049", "ea029390601ex99-1.htm", True),
        Doc("2025-02-19", "0001213900-25-015078", "ea023139301ex99-1_ddcenter.htm"),
        Doc("2024-11-19", "0001213900-24-099916", "ea0221768-6k_ddcenter.htm"),
        Doc("2024-10-31", "0001213900-24-092876", "ea021927801ex99-1_ddcenter.htm", True),
        Doc("2024-07-11", "0001213900-24-060642", "ea020921801ex99-1_ddcenter.htm"),
        Doc("2024-05-21", "0001213900-24-045565", "ea020660401ex99-1_ddcenter.htm"),
        Doc("2024-04-26", "0001213900-24-036607", "ea020463101ex99-1_ddcenter.htm"),
    ),
}
# AGM Group's matches past the limit of 20, newest first: a deficiency of 2020-02-05 and a
# mention of 2018-11-16, never fetched.
AGM_LIMIT_REACHED = ("0001213900-20-002696", "0001213900-18-016043")
# How the 6-K part differs at 2026-10-31 from 3a's notice part at 2026-11-25
# (tests/notice_flags_oracles.py): AGM Group's regained compliance of 2023-11-14 is inside the
# window from 2023-11-01, and Lotus's notice of 2026-11-02 is after the cutoff.
AT_2026_10_31_CONTEXT = {"agmh": ({"regained_compliance": 6}, {"regained_compliance": 1})}


def read_at(stem: str, day: date) -> tuple[Doc, ...]:
    return tuple(doc for doc in DOCS.get(stem, ()) if date.fromisoformat(doc.filed) <= day)


def notice_requests(stem: str, day: date) -> list[str]:
    """What list_red_flags asks for after the Form 25 step: the search page, then each document
    read, newest first; nothing for a company whose record holds no 6-K."""
    if stem not in DOCS:
        return []
    documents = [document_url(CIKS[stem], d.accession, d.document) for d in read_at(stem, day)]
    return [search_url(stem), *documents]
