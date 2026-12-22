from __future__ import annotations

from typing import Final, get_args

from listinglens.memo import vocab_v2 as v
from listinglens.memo.build_issuer import FLAGS_V2, filing_list, sec_cite
from listinglens.memo.build_route import add_abandonment_lookups, add_lookup
from listinglens.memo.collect import Collector
from listinglens.memo.results_v2 import ToolResultsV2
from listinglens.memo.values_v2 import AuditorNoteValue, DeadlinesValue, SearchValue

# The rest of the red flags (D88, decision 3): the tool's own numbers of the older flags and of the
# context entries, which count no fact and cite the list of filings, then the deadline check, the
# three searches in the tool's order, the lookups that failed, or an abandonment search past the
# limit (D96), and the auditor note when the tool gives one. Context entries and mentions are
# counted only, never facts (3c rulings 3, 4 and 7).
BEFORE_COUNTS, CONTEXT_COUNTS, DEADLINES, SEARCHES, LOOKUPS, NOTE = 4, 5, 6, 7, 8, 9
WHEN: Final = ("window", "before")
# The parts the three searches share, copied as the tool gives them.
SHARED: Final[set[str]] = {
    "status",
    "matched",
    "read",
    "limit_reached",
    "not_in_record",
    "truncated",
}


def _tool_counts(c: Collector, results: ToolResultsV2) -> None:
    flags = results.flags
    rank = (*FLAGS_V2, BEFORE_COUNTS)
    before = {severity: 0 for severity in get_args(v.Severity)}
    for count in flags.flag_counts:
        before[count.severity] += count.before_window
    c.count("flags.before.all", sum(before.values()), [], rank)
    for severity, number in before.items():
        c.count(f"flags.before.{severity}", number, [], rank)
    c.count("flags.before.omitted", flags.history_omitted, [], rank)
    for when in WHEN:
        for kind in flags.context:
            number = kind.in_window if when == "window" else kind.before_window
            c.count(f"context.{when}.{kind.kind}", number, [], (*FLAGS_V2, CONTEXT_COUNTS))


def _deadlines(c: Collector, results: ToolResultsV2) -> None:
    deadlines = results.flags.deadlines
    stop = deadlines.stopped_by
    value = DeadlinesValue(
        status=deadlines.status,
        side=deadlines.side,
        years_checked=deadlines.years_checked,
        stopped_by=None if stop is None else stop.kind,
    )
    cites = [filing_list(results)] + ([] if stop is None else [sec_cite(stop.filing)])
    c.add(value, (*FLAGS_V2, DEADLINES), cites=cites)


def _searches(c: Collector, results: ToolResultsV2) -> None:
    """Each search's status and whole counts, and the kinds it did not look for when it failed.
    The notice search lists every mention, the other two the newest three and a count of the
    rest."""
    flags = results.flags
    missed = {count.kind for count in flags.flag_counts if not count.looked_for}
    notice, auditor, concern = flags.notice_search, flags.auditor_search, flags.going_concern_search
    rows: list[tuple[v.SearchName, dict[str, object]]] = [
        (
            "notice",
            notice.model_dump(include=SHARED)
            | {
                "after_decision": None,
                "unavailable": notice.listed("unavailable"),
                "mentions": len(flags.mentions),
            },
        ),
        (
            "auditor",
            auditor.model_dump(include=SHARED)
            | {
                "after_decision": auditor.after_decision,
                "unavailable": auditor.listed("unavailable"),
                "mentions": len(auditor.mentions) + auditor.mentions_omitted,
            },
        ),
        (
            "going_concern",
            concern.model_dump(include=SHARED)
            | {
                "after_decision": concern.after_decision,
                "unavailable": concern.listed("unavailable"),
                "mentions": len(concern.mentions) + concern.mentions_omitted,
            },
        ),
    ]
    for name, parts in rows:
        kinds = tuple(sorted(missed & set(v.SEARCH_KINDS[name])))
        value = SearchValue.model_validate({"search": name, "kinds_not_looked_for": kinds, **parts})
        c.add(value, (*FLAGS_V2, SEARCHES), cites=[filing_list(results)])


def _auditor_note(c: Collector, results: ToolResultsV2) -> None:
    note = results.flags.auditor_note
    if note is None:
        return
    held = {fact.fact: fact.value for fact in note.facts}
    value = AuditorNoteValue.model_validate(
        {
            "covers": note.covers,
            "business_address": held.get("business_address"),
            "filer_category": held.get("filer_category"),
            "filer_forms": held.get("filer_forms"),
        }
    )
    c.add(value, (*FLAGS_V2, NOTE), cites=[sec_cite(fact.cite) for fact in note.facts])


def add_search_facts(c: Collector, results: ToolResultsV2) -> None:
    flags = results.flags
    _tool_counts(c, results)
    _deadlines(c, results)
    _searches(c, results)
    tool: v.LookupTool = "list_red_flags"
    rank = (*FLAGS_V2, LOOKUPS)
    ipo = flags.ipo_header_lookup
    add_lookup(c, rank, (tool, "ipo_header", None), ipo.filing, ipo.error)
    for place, form25 in enumerate(flags.form25_lookups, start=1):
        add_lookup(c, rank, (tool, "form25", place), form25.filing, form25.error)
    add_abandonment_lookups(c, rank, tool, flags)
    _auditor_note(c, results)
