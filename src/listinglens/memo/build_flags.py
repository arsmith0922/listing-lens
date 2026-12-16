from __future__ import annotations

from collections.abc import Sequence
from typing import Final, get_args

from listinglens.memo import vocab_v2 as v
from listinglens.memo.build_issuer import FLAGS_V2, filing_list, row_of, sec_cite
from listinglens.memo.collect import Collector
from listinglens.memo.ids import flag_id
from listinglens.memo.quotes import FlagQuote, PassageQuote, TextQuote
from listinglens.memo.results_v2 import ToolResultsV2
from listinglens.memo.values_v2 import FlagValue, FlagWindowValue
from listinglens.tools.models_flags import FlagView

# The red flags (D88, decision 3), from list_red_flags: the window, one fact per flag in it and per
# older flag the tool lists, each citing its filing and any late report, and the counts of the
# window counted by those facts. The quote of each quoted flag goes to the quote table, copied
# from the tool by model_dump, byte for byte, and never into a fact (ruling 1). Window flags come
# high first, then newest first, then in the flag layer's kind order, then in the tool's order,
# and the older flags newest first, then by kind, then in the tool's order (3c ruling 1).
WINDOW, IN_WINDOW, OLDER, WINDOW_COUNTS = 0, 1, 2, 3
KIND_ORDER: Final = {kind: place for place, kind in enumerate(get_args(v.FlagKind))}


def _newest_first(views: Sequence[FlagView], by_severity: bool) -> list[FlagView]:
    keyed = [
        (by_severity and view.severity != "high", -view.on.toordinal(), KIND_ORDER[view.kind], at)
        for at, view in enumerate(views)
    ]
    return [views[key[3]] for key in sorted(keyed)]


def _add_flag(
    c: Collector, view: FlagView, mark: v.WindowMark, quotes: dict[str, FlagQuote]
) -> str:
    accession, form_type, filed = row_of(view.filing)
    cites = [sec_cite(view.filing)]
    report = None
    if view.report is not None:
        report = row_of(view.report)[2]
        cites.append(sec_cite(view.report))
    value = FlagValue(
        flag=view.kind,
        severity=view.severity,
        window=mark,
        on=view.on,
        form_type=form_type,
        filed=filed,
        period=view.period,
        report_filed=report,
        detail=view.detail,
        item=view.item,
        letter=view.auditor_letter is not None,
    )
    rank = (*FLAGS_V2, IN_WINDOW if mark == "in" else OLDER)
    fact_id = c.add(value, rank, cites=cites, fact_id=flag_id(value, accession))
    quote = view.quote
    if quote is not None:
        copied = quote.model_dump()
        quotes[fact_id] = (
            TextQuote.model_validate(copied)
            if quote.kind == "text"
            else PassageQuote.model_validate(copied)
        )
    return fact_id


def _window_counts(c: Collector, results: ToolResultsV2, ids: Sequence[str]) -> None:
    """flags.window.all, .high and .medium, and .kind.<kind> for each kind the window holds,
    each counted by the flag facts it counts."""
    rank = (*FLAGS_V2, WINDOW_COUNTS)
    values = {fact_id: c.fact(fact_id).value for fact_id in ids}
    flags = {key: value for key, value in values.items() if isinstance(value, FlagValue)}
    c.count("flags.window.all", len(flags), list(flags), rank)
    for severity in get_args(v.Severity):
        held = [key for key, value in flags.items() if value.severity == severity]
        c.count(f"flags.window.{severity}", len(held), held, rank)
    for count in results.flags.flag_counts:
        held = [key for key, value in flags.items() if value.flag == count.kind]
        if held:
            c.count(f"flags.window.kind.{count.kind}", len(held), held, rank, flag=count.kind)


def add_flag_facts(c: Collector, results: ToolResultsV2) -> dict[str, FlagQuote]:
    """The window, the flags and the counts of the window, and the quote table of the flags."""
    flags = results.flags
    window = FlagWindowValue(first_day=flags.window.first_day, last_day=flags.window.last_day)
    c.add(window, (*FLAGS_V2, WINDOW), cites=[filing_list(results)])
    quotes: dict[str, FlagQuote] = {}
    ids = [_add_flag(c, view, "in", quotes) for view in _newest_first(flags.flags, True)]
    for view in _newest_first(flags.history, False):
        _add_flag(c, view, "before", quotes)
    _window_counts(c, results, ids)
    return quotes
