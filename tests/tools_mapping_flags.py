from __future__ import annotations

from pydantic import BaseModel

from listinglens.domain.notice import NoticeReading
from listinglens.flags.models import ContextEntry, Deadlines, Flag, RedFlags, Stop

# The flags part of the field mapping (D45, D82, D84): every field of every flags-layer model, and
# of the 6-K notice reading, that list_red_flags reads, and the view field it becomes. It is merged
# into MAPPING in tests/tools_mapping.py, which stays the one table the test reads.


def _same(view: str, *fields: str) -> dict[str, str]:
    return {field: f"{view}.{field}" for field in fields}


FLAGS_MAPPING: dict[type[BaseModel], dict[str, str]] = {
    Flag: {
        "kind": "FlagView.kind, FlagCountView.kind",
        "severity": "FlagView.severity, FlagCountView.severity",
        "on": "FlagView.on, FlagCountView.in_window, FlagCountView.before_window",
        **_same("FlagView", "filing", "item", "period", "report"),
    },
    ContextEntry: {
        "kind": "ContextKindView.kind, ContextKindView.in_window, ContextKindView.before_window",
        **_same("ContextEntryView", "filing", "matched", "matched_by"),
    },
    Stop: _same("StopView", "kind", "filing"),
    Deadlines: {
        **_same(
            "DeadlinesView",
            "status",
            "side",
            "fiscal_year_end",
            "cycle_changes",
            "years_checked",
            "next_deadline",
            "stopped_by",
        ),
        "first_report": "DeadlinesView.first_annual_report",
        "latest_report": "DeadlinesView.latest_annual_report",
    },
    RedFlags: {
        "cik": "omitted: the company echo carries it, and every citation names it",
        "cutoff": "ListRedFlagsResult.cutoff, FlagWindowView.last_day",
        "first_day": "FlagWindowView.first_day",
        "flags": "ListRedFlagsResult.flags, ListRedFlagsResult.history, "
        "ListRedFlagsResult.history_omitted, ListRedFlagsResult.flag_counts",
        "context": "ListRedFlagsResult.context, ContextKindView.cited, ContextKindView.omitted",
        "deadlines": "ListRedFlagsResult.deadlines",
    },
    # A 6-K notice reading (D84): its quote goes on the flag, context entry or mention its
    # accession gave, and a document not read to an outcome is a lookup.
    NoticeReading: {
        "cik": "omitted: the quote and every citation name the company",
        "accession_no": "omitted: it joins each quote to its entry, whose citation carries it",
        "document_name": "NoticeLookupView.document",
        "text_rules": "NoticeSearchView.text_rules",
        "reading_rules": "NoticeSearchView.reading_rules",
        "outcome": "ListRedFlagsResult.mentions, NoticeSearchView.read",
        "not_read": "NoticeLookupView.not_read",
        "quote": "FlagView.quote, ContextEntryView.quote, MentionView.quote",
    },
}
