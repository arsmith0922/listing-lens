"""Hand-built memo-facts-v2 sets (D88): every id, lead mark, value, count and citation written out
by hand, never computed by the code under test. One made-up company (CIK 42) has every v2 kind: its
company facts, a route settled by its forms and the question asked about it, a failed Form 25
lookup, a window with a high and a medium flag in it and a high flag before it, the flag counts and
the tool's own numbers, the deadlines, the three searches and the auditor note. A test changes one
row, or the quote table, and says what must happen."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date

from listinglens.memo.citations import SecRecordCite, citation_id
from listinglens.memo.fact_value import FactValue
from listinglens.memo.facts import FactSet
from listinglens.memo.values import CountValue
from listinglens.memo.values_v2 import (
    AuditorNoteValue,
    BusinessAddressValue,
    DeadlinesValue,
    FilerCategoryValue,
    FilerFormsValue,
    FlagValue,
    FlagWindowValue,
    IncorporationValue,
    LookupValue,
    RouteQuestionValue,
    RouteValue,
    SearchValue,
)

CIK = "0000000042"
NO_ROW = '"accession_no": null, "form_type": null, "filed_date": null, "index_url": null'


def own(field: str) -> SecRecordCite:
    """A field of the submissions record, or (filings) its list of filings."""
    text = f'{{"cik": "{CIK}", "record": "submissions", "field": "{field}", {NO_ROW}}}'
    return SecRecordCite.model_validate_json(text)


def row(accession: str, form_type: str, filed: date) -> SecRecordCite:
    """One filing row of the submissions record."""
    url = f"https://www.sec.gov/Archives/edgar/data/42/{accession.replace('-', '')}/"
    return SecRecordCite(
        cik=CIK,
        record="submissions",
        field="filing",
        accession_no=accession,
        form_type=form_type,
        filed_date=filed,
        index_url=url,
    )


LIST = own("filings")
INCORPORATION = own("state_of_incorporation")
ADDRESS = own("business_address")
CATEGORY = own("filer_category")
ANNUAL = row("0000000042-26-000001", "20-F", date(2026, 4, 30))
REGISTRATION = row("0000000042-23-000002", "F-1", date(2023, 1, 9))
FORM25 = row("0000000042-26-000007", "25-NSE", date(2026, 6, 1))
NOTICE = row("0000000042-26-000003", "6-K", date(2026, 3, 2))
LATE = row("0000000042-25-000004", "NT 20-F", date(2025, 5, 1))
MISSED = row("0000000042-21-000005", "20-F", date(2021, 4, 30))
REPORT = row("0000000042-22-000006", "20-F", date(2022, 9, 1))
HIGH = "flag.exchange_deficiency_notice.2026-03-02.0000000042-26-000003"
MEDIUM = "flag.late_filing_notice.2025-05-01.0000000042-25-000004"
OLDER = "flag.missed_annual_report.2022-05-02.0000000042-21-000005"
FLAG = (
    '{"flag": "exchange_deficiency_notice", "severity": "high", "window": "in", '
    '"on": "2026-03-02", "form_type": "6-K", "filed": "2026-03-02", "period": null, '
    '"report_filed": null, "detail": null, "item": null, "letter": false}'
)
SEARCH = (
    '{"status": "read", "matched": 2, "read": 2, "limit_reached": 0, "not_in_record": 0, '
    '"truncated": false, "unavailable": 0, "mentions": 0, "kinds_not_looked_for": []}'
)
ROUTE = (
    '{"outcome": "route", "route": "traditional_ipo", "candidates": [], "reason": null, '
    '"settlement": "not_needed", "settled_by": "forms", "phrase": null, "stage": "listed", '
    '"stage_on": "2023-03-01", "counterparty_cik": null}'
)


@dataclass(frozen=True)
class Row:
    lead: str
    value: FactValue
    cites: tuple[SecRecordCite, ...]
    rests_on: tuple[str, ...] = ()


def flag(**fields: object) -> FlagValue:
    return FlagValue.model_validate(FlagValue.model_validate_json(FLAG).model_dump() | fields)


def count(name: str, number: int, flag_kind: str | None = None) -> CountValue:
    return CountValue.model_validate({"name": name, "count": number, "flag": flag_kind})


def search(name: str, **fields: object) -> SearchValue:
    after = {"after_decision": None if name == "notice" else 0, "search": name}
    return SearchValue.model_validate_json(json.dumps(json.loads(SEARCH) | after | fields))


def route(**fields: object) -> RouteValue:
    return RouteValue.model_validate(RouteValue.model_validate_json(ROUTE).model_dump() | fields)


def flags_part() -> dict[str, Row]:
    """The window, its three flags, and their counts."""
    window = FlagWindowValue(first_day=date(2023, 11, 1), last_day=date(2026, 10, 31))
    medium = flag(
        flag="late_filing_notice",
        severity="medium",
        on=date(2025, 5, 1),
        form_type="NT 20-F",
        filed=date(2025, 5, 1),
        period=date(2024, 12, 31),
    )
    older = flag(
        flag="missed_annual_report",
        window="before",
        on=date(2022, 5, 2),
        form_type="20-F",
        filed=date(2021, 4, 30),
        period=date(2021, 12, 31),
        report_filed=date(2022, 9, 1),
    )
    kind = "flags.window.kind."
    notice, late = "exchange_deficiency_notice", "late_filing_notice"
    return {
        "flags.window": Row("secondary", window, (LIST,)),
        HIGH: Row("primary", flag(), (NOTICE,)),
        MEDIUM: Row("secondary", medium, (LATE,)),
        OLDER: Row("secondary", older, (MISSED, REPORT)),
        "count.flags.window.all": Row(
            "primary", count("flags.window.all", 2), (NOTICE, LATE), (HIGH, MEDIUM)
        ),
        "count.flags.window.high": Row(
            "context", count("flags.window.high", 1), (NOTICE,), (HIGH,)
        ),
        "count.flags.window.medium": Row(
            "context", count("flags.window.medium", 1), (LATE,), (MEDIUM,)
        ),
        f"count.{kind}{notice}": Row(
            "context", count(kind + notice, 1, notice), (NOTICE,), (HIGH,)
        ),
        f"count.{kind}{late}": Row("primary", count(kind + late, 1, late), (LATE,), (MEDIUM,)),
        "count.flags.before.all": Row("primary", count("flags.before.all", 2), (LIST,)),
        "count.flags.before.high": Row("context", count("flags.before.high", 2), (LIST,)),
        "count.flags.before.medium": Row("context", count("flags.before.medium", 0), (LIST,)),
        "count.flags.before.omitted": Row("context", count("flags.before.omitted", 1), (LIST,)),
        "count.context.window.officer_change": Row(
            "context", count("context.window.officer_change", 3), (LIST,)
        ),
    }


def sample() -> dict[str, Row]:
    """The made-up company's v2 facts, in reading order, each with its lead mark by hand."""
    category = "Non-accelerated filer"
    forms = FilerFormsValue(
        files_as="foreign_issuer_forms", form_type="20-F", filed=date(2026, 4, 30), as_of="cutoff"
    )
    deadlines = DeadlinesValue(
        status="computed", side="foreign_issuer_forms", years_checked=3, stopped_by=None
    )
    note = AuditorNoteValue(
        covers=1, business_address="F4", filer_category=category, filer_forms="foreign_issuer_forms"
    )
    failed = LookupValue(tool="list_red_flags", lookup="form25", error="upstream_error")
    question = RouteQuestionValue(asked="traditional_ipo", relation="same")
    return {
        "issuer.incorporation": Row(
            "primary",
            IncorporationValue(code="E9", place="Cayman Islands", as_of="record_as_served"),
            (INCORPORATION,),
        ),
        "issuer.business_address": Row(
            "primary",
            BusinessAddressValue(
                city="SHANGHAI", code="F4", place="China", as_of="record_as_served"
            ),
            (ADDRESS,),
        ),
        "issuer.filer_forms": Row("primary", forms, (ANNUAL, LIST)),
        "issuer.filer_category.non-accelerated-filer": Row(
            "primary", FilerCategoryValue(category=category, as_of="record_as_served"), (CATEGORY,)
        ),
        "route": Row("primary", route(), (LIST, REGISTRATION)),
        "route.question": Row("secondary", question, (LIST, REGISTRATION), ("route",)),
        "lookup.list_red_flags.form25.1": Row("primary", failed, (FORM25,)),
        **flags_part(),
        "flags.deadlines": Row("context", deadlines, (LIST,)),
        "search.notice": Row("context", search("notice"), (LIST,)),
        "search.auditor": Row("context", search("auditor"), (LIST,)),
        "search.going_concern": Row("context", search("going_concern"), (LIST,)),
        "flags.auditor_note": Row("secondary", note, (ADDRESS, CATEGORY, ANNUAL)),
    }


QUOTE: dict[str, object] = {
    "kind": "text",
    "cik": CIK,
    "accession_no": "0000000042-26-000003",
    "document_name": "notice-6k.htm",
    "section_label": "Exchange notice",
    "anchor_text": "received a letter from the Listing Qualifications Department",
    "char_start": 120,
    "char_end": 181,
}


def quotes() -> dict[str, dict[str, object]]:
    return {HIGH: dict(QUOTE)}


def as_json(rows: dict[str, Row], table: dict[str, dict[str, object]] | None = None) -> str:
    """The rows as a memo-facts-v2 set: facts sorted by id, each placed in the rows' order, and
    each citation filed once under its id."""
    cites = {citation_id(c): c.model_dump(mode="json") for r in rows.values() for c in r.cites}
    facts = [
        {
            "id": fact_id,
            "kind": r.value.type,
            "lead": r.lead,
            "order": order,
            "value": r.value.model_dump(mode="json"),
            "citations": sorted({citation_id(cite) for cite in r.cites}),
            "rests_on": sorted(r.rests_on),
        }
        for order, (fact_id, r) in enumerate(rows.items())
    ]
    data = {
        "format": "memo-facts-v2",
        "facts": sorted(facts, key=lambda fact: str(fact["id"])),
        "citations": dict(sorted(cites.items())),
        "quotes": quotes() if table is None else table,
    }
    return json.dumps(data)


def load(rows: dict[str, Row], table: dict[str, dict[str, object]] | None = None) -> FactSet:
    return FactSet.model_validate_json(as_json(rows, table))


def changed(
    fact_id: str,
    *,
    lead: str | None = None,
    value: FactValue | None = None,
    cites: tuple[SecRecordCite, ...] | None = None,
    rests_on: tuple[str, ...] | None = None,
) -> dict[str, Row]:
    """The sample with one row's lead, value, citations or rests_on replaced."""
    rows = sample()
    old = rows[fact_id]
    rows[fact_id] = Row(
        old.lead if lead is None else lead,
        old.value if value is None else value,
        old.cites if cites is None else cites,
        old.rests_on if rests_on is None else rests_on,
    )
    return rows
