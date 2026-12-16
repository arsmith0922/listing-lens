"""The hand oracles of the memo-facts-v2 sets (D88, commit 3c) of AGM Group, ATA and Xiao-I at
2026-10-31: literal values read from the seven recorded results by hand rules, never recomputed by
the code under test. The shape of one company's oracle is here, and the other two modules use it.
Each value is a tuple in its value model's field order, with dates as JSON writes them."""

from __future__ import annotations

from typing import NamedTuple


class Oracle(NamedTuple):
    company: dict[str, tuple[object, ...]]  # company fact id -> its value
    route: tuple[object, ...]  # the route fact's value
    question: tuple[str, str]  # asked, relation
    route_cites: tuple[str, ...]  # the accessions of the route's filing rows, sorted
    flags: tuple[tuple[str, str, str], ...]  # id, window mark, severity, in reading order
    quotes: tuple[str, ...]  # the quote table's keys, sorted
    counts: dict[str, int]  # the flags.window and flags.before counts
    context: tuple[int, ...]  # each context kind in the window, then each before it
    deadlines: tuple[object, ...]  # the deadlines fact's value
    stop: str | None  # the accession of the deadlines' stop row
    searches: dict[str, tuple[object, ...]]  # search -> its value, less its name
    note: bool  # whether the auditor note fact exists
    primary: tuple[int, int, int]  # primary facts of the company, route and red flags sections


AGMH = Oracle(
    company={
        "issuer.incorporation": ("D8", "Virgin Islands, British", "record_as_served"),
        "issuer.business_address": ("WANCHAI", "K3", "Hong Kong", "record_as_served"),
        "issuer.filer_forms": ("foreign_issuer_forms", "6-K", "2026-10-29", "cutoff"),
        "issuer.filer_category.non-accelerated-filer": (
            "Non-accelerated filer",
            "record_as_served",
        ),
    },
    route=(
        "route",
        "traditional_ipo",
        ("traditional_ipo", "direct_listing"),
        "offering_forms_alike",
        "read",
        "phrase",
        "this is an initial public offering",
        "listed",
        "2018-04-17",
        None,
    ),
    question=("traditional_ipo", "same"),
    route_cites=(
        "0001213900-17-012457",
        "0001213900-17-012720",
        "0001213900-18-002113",
        "0001354457-18-000094",
        "9999999995-17-003048",
    ),
    flags=(
        ("flag.exchange_deficiency_notice.2026-10-13.0001185185-26-004716", "in", "high"),
        ("flag.missed_annual_report.2026-05-29.0001213900-25-042324", "in", "high"),
        ("flag.exchange_deficiency_notice.2026-05-26.0001185185-26-002113", "in", "high"),
        ("flag.exchange_delisting_step.2025-06-09.0001213900-25-052376", "in", "high"),
        ("flag.exchange_delisting_step.2025-04-04.0001213900-25-029052", "in", "high"),
        ("flag.exchange_deficiency_notice.2025-03-19.0001213900-25-025133", "in", "high"),
        ("flag.exchange_deficiency_notice.2024-07-19.0001213900-24-063028", "in", "high"),
        ("flag.missed_annual_report.2024-05-29.0001213900-23-085777", "in", "high"),
        ("flag.exchange_deficiency_notice.2024-05-24.0001213900-24-046674", "in", "high"),
        ("flag.late_filing_notice.2026-04-30.0001185185-26-001656", "in", "medium"),
        ("flag.late_filing_notice.2025-04-28.0001213900-25-036151", "in", "medium"),
        ("flag.reported_auditor_change.2024-05-10.0001213900-24-041757", "in", "medium"),
        ("flag.late_filing_notice.2024-04-30.0001213900-24-037829", "in", "medium"),
        ("flag.reported_auditor_change.2024-03-27.0001213900-24-026255", "in", "medium"),
        ("flag.exchange_deficiency_notice.2023-08-08.0001213900-23-064579", "before", "high"),
        ("flag.reported_auditor_change.2023-07-06.0001213900-23-055185", "before", "medium"),
        ("flag.missed_annual_report.2023-05-29.0001213900-22-027279", "before", "high"),
        ("flag.exchange_deficiency_notice.2023-05-19.0001213900-23-041607", "before", "high"),
        ("flag.late_filing_notice.2023-05-01.0001213900-23-034755", "before", "medium"),
        ("flag.late_filing_notice.2022-05-02.0001213900-22-022891", "before", "medium"),
        ("flag.reported_auditor_change.2022-04-11.0001213900-22-019073", "before", "medium"),
        ("flag.going_concern_doubt.2021-09-29.0001213900-21-050614", "before", "high"),
        ("flag.going_concern_doubt.2021-04-22.0001213900-21-022596", "before", "high"),
        ("flag.exchange_deficiency_notice.2020-04-01.0001213900-20-008272", "before", "high"),
    ),
    quotes=(
        "flag.exchange_deficiency_notice.2020-04-01.0001213900-20-008272",
        "flag.exchange_deficiency_notice.2023-05-19.0001213900-23-041607",
        "flag.exchange_deficiency_notice.2023-08-08.0001213900-23-064579",
        "flag.exchange_deficiency_notice.2024-05-24.0001213900-24-046674",
        "flag.exchange_deficiency_notice.2024-07-19.0001213900-24-063028",
        "flag.exchange_deficiency_notice.2025-03-19.0001213900-25-025133",
        "flag.exchange_deficiency_notice.2026-05-26.0001185185-26-002113",
        "flag.exchange_deficiency_notice.2026-10-13.0001185185-26-004716",
        "flag.exchange_delisting_step.2025-04-04.0001213900-25-029052",
        "flag.exchange_delisting_step.2025-06-09.0001213900-25-052376",
        "flag.going_concern_doubt.2021-04-22.0001213900-21-022596",
        "flag.going_concern_doubt.2021-09-29.0001213900-21-050614",
        "flag.reported_auditor_change.2022-04-11.0001213900-22-019073",
        "flag.reported_auditor_change.2023-07-06.0001213900-23-055185",
        "flag.reported_auditor_change.2024-03-27.0001213900-24-026255",
        "flag.reported_auditor_change.2024-05-10.0001213900-24-041757",
    ),
    counts={
        "flags.window.all": 14,
        "flags.window.high": 9,
        "flags.window.medium": 5,
        "flags.window.kind.missed_annual_report": 2,
        "flags.window.kind.exchange_deficiency_notice": 5,
        "flags.window.kind.exchange_delisting_step": 2,
        "flags.window.kind.late_filing_notice": 3,
        "flags.window.kind.reported_auditor_change": 2,
        "flags.before.all": 13,
        "flags.before.high": 6,
        "flags.before.medium": 7,
        "flags.before.omitted": 3,
    },
    context=(0, 1, 3, 8, 0, 0, 6, 0, 0, 0, 10, 17, 0, 0, 1, 0),
    deadlines=("computed", "foreign_issuer_forms", 8, None),
    stop=None,
    searches={
        "notice": ("read", 22, 20, None, 2, 0, False, 0, 3, ()),
        "auditor": ("read", 10, 10, 0, 0, 0, False, 0, 4, ()),
        "going_concern": ("read", 6, 4, 0, 2, 0, False, 0, 2, ()),
    },
    note=True,
    primary=(4, 1, 13),
)


AACG = Oracle(
    company={
        "issuer.incorporation": ("E9", "Cayman Islands", "record_as_served"),
        "issuer.business_address": ("BAOHE, HEFEI, ANHUI", "F4", "China", "record_as_served"),
        "issuer.filer_forms": ("foreign_issuer_forms", "6-K", "2026-07-22", "cutoff"),
        "issuer.filer_category.non-accelerated-filer": (
            "Non-accelerated filer",
            "record_as_served",
        ),
    },
    route=(
        "route",
        "traditional_ipo",
        ("traditional_ipo", "direct_listing"),
        "offering_forms_alike",
        "read",
        "phrase",
        "less the underwriting discount",
        "listed",
        "2008-01-28",
        None,
    ),
    question=("traditional_ipo", "same"),
    route_cites=(
        "0001145549-08-000038",
        "0001145549-08-000147",
        "0001145549-08-000165",
        "9999999995-08-000311",
        "9999999997-08-004221",
    ),
    flags=(
        ("flag.exchange_deficiency_notice.2025-05-14.0001104659-25-048600", "in", "high"),
        ("flag.exchange_deficiency_notice.2024-12-03.0001104659-24-124894", "in", "high"),
        ("flag.exchange_deficiency_notice.2024-06-03.0001104659-24-067846", "in", "high"),
        ("flag.exchange_deficiency_notice.2023-12-15.0001104659-23-126382", "in", "high"),
        ("flag.reported_auditor_change.2023-07-03.0001193125-23-180912", "before", "medium"),
        ("flag.exchange_deficiency_notice.2020-05-14.0001564590-20-025524", "before", "high"),
        ("flag.reported_auditor_change.2015-08-12.0001104659-15-058836", "before", "medium"),
    ),
    quotes=(
        "flag.exchange_deficiency_notice.2020-05-14.0001564590-20-025524",
        "flag.exchange_deficiency_notice.2023-12-15.0001104659-23-126382",
        "flag.exchange_deficiency_notice.2024-06-03.0001104659-24-067846",
        "flag.exchange_deficiency_notice.2024-12-03.0001104659-24-124894",
        "flag.exchange_deficiency_notice.2025-05-14.0001104659-25-048600",
        "flag.reported_auditor_change.2015-08-12.0001104659-15-058836",
        "flag.reported_auditor_change.2023-07-03.0001193125-23-180912",
    ),
    counts={
        "flags.window.all": 4,
        "flags.window.high": 4,
        "flags.window.medium": 0,
        "flags.window.kind.exchange_deficiency_notice": 4,
        "flags.before.all": 3,
        "flags.before.high": 1,
        "flags.before.medium": 2,
        "flags.before.omitted": 0,
    },
    context=(0, 0, 1, 1, 0, 0, 0, 0, 0, 1, 17, 17, 0, 0, 0, 0),
    deadlines=("computed", "foreign_issuer_forms", 17, None),
    stop=None,
    searches={
        "notice": ("read", 7, 7, None, 0, 0, False, 0, 2, ()),
        "auditor": ("read", 3, 2, 1, 0, 0, False, 0, 0, ()),
        "going_concern": ("read", 0, 0, 0, 0, 0, False, 0, 0, ()),
    },
    note=True,
    primary=(4, 1, 6),
)


AIXI = Oracle(
    company={
        "issuer.incorporation": ("E9", "Cayman Islands", "record_as_served"),
        "issuer.business_address": ("SHANGHAI", "F4", "China", "record_as_served"),
        "issuer.filer_forms": ("foreign_issuer_forms", "6-K", "2026-10-01", "cutoff"),
        "issuer.filer_category.non-accelerated-filer": (
            "Non-accelerated filer",
            "record_as_served",
        ),
        "issuer.filer_category.emerging-growth-company": (
            "Emerging growth company",
            "record_as_served",
        ),
    },
    route=(
        "route",
        "traditional_ipo",
        ("traditional_ipo", "direct_listing"),
        "offering_forms_alike",
        "read",
        "phrase",
        "this is an initial public offering",
        "listed",
        "2023-03-08",
        None,
    ),
    question=("traditional_ipo", "same"),
    route_cites=(
        "0001213900-23-014185",
        "0001213900-23-017726",
        "0001213900-23-019350",
        "0001354457-23-000163",
        "9999999995-23-000544",
    ),
    flags=(
        ("flag.going_concern_doubt.2026-10-01.0001213900-26-105823", "in", "high"),
        ("flag.exchange_deficiency_notice.2026-08-07.0001213900-26-086721", "in", "high"),
        ("flag.going_concern_doubt.2026-05-15.0001213900-26-057986", "in", "high"),
        ("flag.going_concern_doubt.2025-12-31.0001213900-25-127126", "in", "high"),
        ("flag.exchange_deficiency_notice.2025-12-23.0001213900-25-125474", "in", "high"),
        ("flag.going_concern_doubt.2025-05-15.0001213900-25-044439", "in", "high"),
        ("flag.exchange_deficiency_notice.2024-07-15.0001213900-24-061202", "in", "high"),
        ("flag.going_concern_doubt.2024-04-30.0001213900-24-037684", "in", "high"),
        ("flag.reported_auditor_change.2026-05-05.0001213900-26-052147", "in", "medium"),
        ("flag.late_filing_notice.2026-04-29.0001213900-26-049353", "in", "medium"),
        ("flag.late_filing_notice.2025-05-01.0001213900-25-038089", "in", "medium"),
        ("flag.reported_auditor_change.2023-12-08.0001213900-23-094273", "in", "medium"),
    ),
    quotes=(
        "flag.exchange_deficiency_notice.2024-07-15.0001213900-24-061202",
        "flag.exchange_deficiency_notice.2025-12-23.0001213900-25-125474",
        "flag.exchange_deficiency_notice.2026-08-07.0001213900-26-086721",
        "flag.going_concern_doubt.2024-04-30.0001213900-24-037684",
        "flag.going_concern_doubt.2025-05-15.0001213900-25-044439",
        "flag.going_concern_doubt.2025-12-31.0001213900-25-127126",
        "flag.going_concern_doubt.2026-05-15.0001213900-26-057986",
        "flag.going_concern_doubt.2026-10-01.0001213900-26-105823",
        "flag.reported_auditor_change.2023-12-08.0001213900-23-094273",
        "flag.reported_auditor_change.2026-05-05.0001213900-26-052147",
    ),
    counts={
        "flags.window.all": 12,
        "flags.window.high": 8,
        "flags.window.medium": 4,
        "flags.window.kind.exchange_deficiency_notice": 3,
        "flags.window.kind.going_concern_doubt": 5,
        "flags.window.kind.late_filing_notice": 2,
        "flags.window.kind.reported_auditor_change": 2,
        "flags.before.all": 0,
        "flags.before.high": 0,
        "flags.before.medium": 0,
        "flags.before.omitted": 0,
    },
    context=(0, 1, 1, 1, 0, 0, 2, 0, 0, 1, 9, 7, 0, 0, 0, 0),
    deadlines=("computed", "foreign_issuer_forms", 3, None),
    stop=None,
    searches={
        "notice": ("read", 6, 6, None, 0, 0, False, 0, 1, ()),
        "auditor": ("read", 2, 2, 0, 0, 0, False, 0, 0, ()),
        "going_concern": ("read", 5, 5, 0, 0, 0, False, 0, 0, ()),
    },
    note=True,
    primary=(5, 1, 11),
)
