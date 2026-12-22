"""list_red_flags' whole result for GE on the tool day, 2026-10-31 (D82), written by hand from the
fixture JSON (submissions_ge.json and its two pages, each trimmed to 40 rows), never from the
code: no flag kind, three 5.02s in the window (from 2023-11-01) and two before it, one comment
letter of 2008, no annual report in the trimmed record, and nothing to look up. Since D84 the
counts list the two 6-K kinds and the context the two 6-K kinds, all zero for a domestic filer,
which files no 6-K, so its record is never searched: every kind looked for, no quote, no mention,
and the notice search not_needed. Since D87 the counts list the auditor-change and going-concern
kinds and the context the alleviated doubt, all zero: the trimmed record holds no 6-K and no annual
report, so neither search runs, both are not_needed, and there is no auditor note. Since D96 the
counts list the abandoned registration, zero: the record holds no registration to search for."""

from __future__ import annotations

from tests.flags_texts import FLAGS_SCOPE_NOTE

CIK = "0000040545"
ARCHIVES = "https://www.sec.gov/Archives/edgar/data/40545/"
HIGH = ("listing_notice", "non_reliance", "bankruptcy", "missed_annual_report")
UNSEARCHED: dict[str, object] = {
    "error": None,
    "truncated": False,
    "matched": 0,
    "read": 0,
    "after_decision": 0,
    "limit_reached": 0,
    "not_in_record": 0,
    "readings": 0,
    "text_rules": None,
    "reading_rules": None,
    "mentions": [],
    "mentions_omitted": 0,
    "lookups": [],
    "status": "not_needed",
}


def filing(accession: str, form: str, filed: str) -> dict[str, object]:
    return {
        "kind": "sec_record", "cik": CIK, "record": "submissions", "field": "filing",
        "accession_no": accession, "form_type": form, "filed_date": filed,
        "index_url": ARCHIVES + accession.replace("-", "") + "/",
    }  # fmt: skip


def officer(accession: str, filed: str) -> dict[str, object]:
    return {
        "filing": filing(accession, "8-K", filed),
        "matched": None,
        "matched_by": None,
        "quote": None,
    }


def kind(name: str, in_window: int = 0, before: int = 0, *cited: object) -> dict[str, object]:
    return {
        "kind": name,
        "in_window": in_window,
        "before_window": before,
        "cited": list(cited),
        "omitted": 0,
    }


GE = {
    "company": {
        "cik": CIK,
        "issuer_name": "GENERAL ELECTRIC CO",
        "resolved_from": {"kind": "cik", "value": CIK},
    },
    "evaluated_on": "2026-10-31",
    "scope_note": FLAGS_SCOPE_NOTE,
    "cutoff": "2026-10-31",
    "window": {"first_day": "2023-11-01", "last_day": "2026-10-31"},
    "flags": [],
    "flag_counts": [
        *(
            {
                "kind": name,
                "severity": "high",
                "in_window": 0,
                "before_window": 0,
                "looked_for": True,
            }
            for name in (
                *HIGH,
                "exchange_struck_class",
                "exchange_deficiency_notice",
                "exchange_delisting_step",
                "going_concern_doubt",
                "registration_abandoned",
            )
        ),
        *(
            {
                "kind": name,
                "severity": "medium",
                "in_window": 0,
                "before_window": 0,
                "looked_for": True,
            }
            for name in (
                "late_filing_notice",
                "auditor_change",
                "reported_auditor_change",
                "obligation_triggered",
            )
        ),
    ],
    "history": [],
    "history_omitted": 0,
    "context": [
        kind(
            "officer_change",
            3,
            2,  # 2018-12-10 and 2018-10-04
            officer("0000040545-26-000059", "2026-09-22"),  # items 5.02, 8.01, 9.01
            officer("0000040545-26-000039", "2026-06-11"),  # items 5.02, 9.01
            officer("0000040545-26-000032", "2026-05-07"),  # items 5.02, 5.07
        ),
        kind("amended_periodic_report"),
        kind("comment_letter", 0, 1),  # UPLOAD 0000000000-08-045982, 2008-09-12
        kind("comment_response"),
        kind("listing_notice_matched"),
        kind("exchange_notice_matched"),
        kind("regained_compliance"),
        kind("going_concern_alleviated"),
    ],
    "deadlines": {
        "status": "no_annual_report",
        "side": None,
        "fiscal_year_end": None,
        "first_annual_report": None,
        "latest_annual_report": None,
        "cycle_changes": [],
        "years_checked": 0,
        "next_deadline": None,
        "stopped_by": None,
    },
    "ipo_header_lookup": {"status": "not_needed", "filing": None, "error": None},
    "form25_lookups": [],
    "abandonment_lookups": [],
    "mentions": [],
    "notice_search": {
        "status": "not_needed",
        "error": None,
        "truncated": False,
        "matched": 0,
        "read": 0,
        "limit_reached": 0,
        "not_in_record": 0,
        "text_rules": None,
        "reading_rules": None,
        "notice_lookups": [],
    },
    "auditor_search": UNSEARCHED,
    "going_concern_search": {**UNSEARCHED, "alleviations_beside": 0},
    "auditor_note": None,
}
