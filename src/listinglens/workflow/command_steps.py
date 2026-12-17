from __future__ import annotations

import asyncio

from listinglens.core.errors import (
    BudgetExceeded,
    DaysDiffer,
    MemoError,
    ModelError,
    NarrativeRejected,
    ToolCallFailed,
    ToolResultRejected,
    WriterFailed,
)
from listinglens.llm.budget import Meter
from listinglens.memo.build import Built, build_fact_set_v2
from listinglens.workflow import command_text as text
from listinglens.workflow import run

# The command's steps that need none of its named exceptions (D74, D88): the stop that carries an
# exit code and a fixed line, the seven tools and the v2 facts, the writer, and the cost line. A
# refusal from any of the seven, and a run whose calls crossed midnight UTC, stop the memo with
# exit 4, so there is never a memo with a section missing. They read no settings, build no client,
# read no clock and print nothing: command.py does all of that.


class Stop(Exception):
    def __init__(self, code: int, line: str) -> None:
        self.code = code
        self.line = line
        super().__init__(line)


def collect_facts(opener: run.OpenTools, calls: run.ToolCalls) -> Built:
    try:
        results = asyncio.run(run.collect(opener, calls))
    except ToolCallFailed as exc:
        server = exc.tool == "server"
        raise Stop(
            text.EXIT_TOOLS,
            text.SERVER_STOPPED if server else text.TOOL_ERROR.format(tool=exc.tool),
        ) from None
    except ToolResultRejected as exc:
        line = text.TOOL_REFUSED.format(tool=exc.tool, field=exc.field, detail=exc.detail)
        raise Stop(text.EXIT_TOOLS, line) from None
    except DaysDiffer:
        raise Stop(text.EXIT_TOOLS, text.DAYS_DIFFER) from None
    except Exception:
        raise Stop(text.EXIT_TOOLS, text.SERVER_STOPPED) from None
    try:
        return build_fact_set_v2(results)
    except MemoError as exc:
        raise Stop(text.EXIT_TOOLS, text.NO_FACTS.format(name=type(exc).__name__)) from None


def write_draft(built: Built, meter: Meter) -> run.Drafted:
    try:
        return run.draft(built, meter)
    except BudgetExceeded as exc:
        line = text.BUDGET_STOP.format(cap=text.CAP_WORDS[exc.cap])
    except WriterFailed as exc:
        line = text.WRITER_FAILED.format(words=text.WRITER_WORDS[exc.reason])
    except NarrativeRejected as exc:
        line = text.REJECTED.format(rules=", ".join(sorted({f.rule for f in exc.findings})))
    except ModelError as exc:
        line = text.MODEL_FAILED.format(name=type(exc).__name__)
    raise Stop(text.EXIT_MODEL, line)


def cost_line(meter: Meter) -> str:
    totals = meter.totals()
    return text.COST.format(
        dollars=format(totals.dollars, "f"),
        tokens=f"{totals.tokens:,}",
        version=totals.price_table_version,
        attempts=totals.attempts,
    )
