"""The hand oracles of the memo-facts-v2 sets (D88, commit 3c) of GE, Lotus and
Coinbase at 2026-10-31, in the shape memo_v2_oracles_one.py gives: literal values read from
the seven recorded results by hand rules, never recomputed by the code under test."""

from __future__ import annotations

from tests.memo_v2_oracles_one import Oracle

GE = Oracle(
    company={
        "issuer.incorporation": ("NY", "NY", "record_as_served"),
        "issuer.business_address": ("EVENDALE", "OH", "OH", "record_as_served"),
        "issuer.filer_forms": ("domestic_forms", "8-K", "2026-09-22", "cutoff"),
        "issuer.filer_category.large-accelerated-filer": (
            "Large accelerated filer",
            "record_as_served",
        ),
    },
    route=("not_established", None, (), None, "not_needed", None, None, None, None, None),
    question=("traditional_ipo", "not_established"),
    route_cites=(),
    flags=(),
    quotes=(),
    counts={
        "flags.window.all": 0,
        "flags.window.high": 0,
        "flags.window.medium": 0,
        "flags.before.all": 0,
        "flags.before.high": 0,
        "flags.before.medium": 0,
        "flags.before.omitted": 0,
    },
    context=(3, 0, 0, 0, 0, 0, 0, 0, 2, 0, 1, 0, 0, 0, 0, 0),
    deadlines=("no_annual_report", None, 0, None),
    stop=None,
    searches={
        "notice": ("not_needed", 0, 0, None, 0, 0, False, 0, 0, ()),
        "auditor": ("not_needed", 0, 0, 0, 0, 0, False, 0, 0, ()),
        "going_concern": ("not_needed", 0, 0, 0, 0, 0, False, 0, 0, ()),
    },
    note=False,
    primary=(4, 1, 2),
)


LOTUS = Oracle(
    company={
        "issuer.incorporation": ("E9", "Cayman Islands", "record_as_served"),
        "issuer.business_address": ("SHANGHAI", "F4", "China", "record_as_served"),
        "issuer.filer_forms": ("foreign_issuer_forms", "6-K", "2026-09-14", "cutoff"),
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
        "de_spac",
        (),
        None,
        "not_needed",
        "forms",
        None,
        "listed",
        "2024-02-22",
        "0001841024",
    ),
    question=("traditional_ipo", "differ"),
    route_cites=(
        "0001104659-23-008580",
        "0001104659-24-026245",
        "0001354457-24-000105",
        "9999999995-24-000111",
    ),
    flags=(
        ("flag.going_concern_doubt.2026-09-14.0001104659-26-107484", "in", "high"),
        ("flag.going_concern_doubt.2026-04-28.0001104659-26-050310", "in", "high"),
        ("flag.going_concern_doubt.2025-09-11.0001410578-25-002021", "in", "high"),
        ("flag.going_concern_doubt.2025-04-30.0001410578-25-001020", "in", "high"),
        ("flag.going_concern_doubt.2024-04-22.0001104659-24-050028", "in", "high"),
        ("flag.reported_auditor_change.2025-12-31.0001104659-25-125648", "in", "medium"),
    ),
    quotes=(
        "flag.going_concern_doubt.2024-04-22.0001104659-24-050028",
        "flag.going_concern_doubt.2025-04-30.0001410578-25-001020",
        "flag.going_concern_doubt.2025-09-11.0001410578-25-002021",
        "flag.going_concern_doubt.2026-04-28.0001104659-26-050310",
        "flag.going_concern_doubt.2026-09-14.0001104659-26-107484",
        "flag.reported_auditor_change.2025-12-31.0001104659-25-125648",
    ),
    counts={
        "flags.window.all": 6,
        "flags.window.high": 5,
        "flags.window.medium": 1,
        "flags.window.kind.going_concern_doubt": 5,
        "flags.window.kind.reported_auditor_change": 1,
        "flags.before.all": 0,
        "flags.before.high": 0,
        "flags.before.medium": 0,
        "flags.before.omitted": 0,
    },
    context=(0, 0, 8, 10, 0, 0, 0, 0, 0, 0, 4, 1, 0, 0, 0, 0),
    deadlines=("computed", "foreign_issuer_forms", 2, None),
    stop=None,
    searches={
        "notice": ("read", 0, 0, None, 0, 0, False, 0, 0, ()),
        "auditor": ("read", 1, 1, 0, 0, 0, False, 0, 0, ()),
        "going_concern": ("read", 6, 6, 0, 0, 0, False, 0, 1, ()),
    },
    note=True,
    primary=(5, 2, 7),
)


COINBASE = Oracle(
    company={
        "issuer.incorporation": ("TX", "TX", "record_as_served"),
        "issuer.business_address": ("NEW YORK", "NY", "NY", "record_as_served"),
        "issuer.filer_forms": ("domestic_forms", "10-Q", "2026-10-29", "cutoff"),
        "issuer.filer_category.large-accelerated-filer": (
            "Large accelerated filer",
            "record_as_served",
        ),
    },
    route=(
        "route",
        "direct_listing",
        ("traditional_ipo", "direct_listing"),
        "offering_forms_alike",
        "read",
        "phrase",
        "not being underwritten by any investment bank",
        "listed",
        "2021-04-01",
        None,
    ),
    question=("traditional_ipo", "differ"),
    route_cites=(
        "0001354457-21-000402",
        "0001628280-21-005373",
        "0001628280-21-005378",
        "0001628280-21-006850",
        "9999999995-21-001252",
    ),
    flags=(),
    quotes=(),
    counts={
        "flags.window.all": 0,
        "flags.window.high": 0,
        "flags.window.medium": 0,
        "flags.before.all": 0,
        "flags.before.high": 0,
        "flags.before.medium": 0,
        "flags.before.omitted": 0,
    },
    context=(7, 0, 4, 5, 0, 0, 0, 0, 2, 0, 4, 5, 0, 0, 0, 0),
    deadlines=("computed", "domestic_forms", 4, None),
    stop=None,
    searches={
        "notice": ("not_needed", 0, 0, None, 0, 0, False, 0, 0, ()),
        "auditor": ("not_needed", 0, 0, 0, 0, 0, False, 0, 0, ()),
        "going_concern": ("read", 0, 0, 0, 0, 0, False, 0, 0, ()),
    },
    note=False,
    primary=(4, 2, 1),
)
