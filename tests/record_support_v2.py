"""A real v2 memo record for the tests (D88, commit 4): AGM Group's v2 fact set from the recorded
results, the hand-built v2 draft as its narrative, and run 2's agmh.one call replayed through the
fake client and the run meter for its calls and totals (figures only, which a record checks against
each other, never against the narrative). The time is record_support's. Nothing here calls a
model."""

from __future__ import annotations

import hashlib
import json
from functools import cache

from listinglens.llm import FakeModelClient, Meter, load_price_table
from listinglens.memo.build import Built, build_fact_set_v2
from listinglens.memo.canonical import fact_set_digest
from listinglens.memo.facts import FactSet
from listinglens.memo.narrative_v2 import NarrativeV2
from listinglens.memo.statements_v2 import STATEMENT_IDS_V2
from listinglens.workflow.record import WriterIdentity
from listinglens.workflow.record_v2 import RECORD_FORMAT_V2, MemoRecordV2
from tests.draft_memos_support import load_script
from tests.memo_results_v2 import assemble_v2, results_v2, texts_v2
from tests.memo_v2_draft import agmh_draft
from tests.record_support import CREATED_AT, recordings

DASH = chr(0x2014)  # recorded only in ATA's and Xiao-I's quotes
ABOVE = chr(0x1F600)  # built: one character above U+FFFF


@cache
def agmh_built() -> Built:
    return build_fact_set_v2(results_v2("agmh"))


def edited_facts() -> FactSet:
    """AGM Group's v2 set with its first window flag's quote ending in U+2014 and U+1F600, edited
    into the tool's own result as commit 3c's edge-space test edits one."""
    recorded = dict(texts_v2()["agmh"])
    document = json.loads(recorded["flags"])
    quote = document["flags"][0]["quote"]
    quote["anchor_text"] = quote["anchor_text"] + DASH + ABOVE
    recorded["flags"] = json.dumps(document)
    return build_fact_set_v2(assemble_v2(recorded)).facts


def record_v2(
    fact_set: FactSet | None = None, narrative: NarrativeV2 | None = None
) -> MemoRecordV2:
    """AGM Group's v2 record: one call, the first attempt passing."""
    first = recordings("run-2")[("agmh.one", "memo.writer")]
    meter = Meter(FakeModelClient((first,)), load_price_table(), load_script().BUDGET)
    meter.complete(first.request)
    built = agmh_built()
    facts = built.facts if fact_set is None else fact_set
    request = first.request
    return MemoRecordV2(
        format=RECORD_FORMAT_V2,
        created_at=CREATED_AT,
        run_context=built.context,
        fact_set=facts,
        fact_set_digest=fact_set_digest(facts),
        narrative=agmh_draft() if narrative is None else narrative,
        writer=WriterIdentity(
            model=request.model,
            effort=request.effort,
            max_tokens=request.max_tokens,
            system_cache=request.system_cache,
            prompt_sha256=hashlib.sha256(request.system.encode("utf-8")).hexdigest(),
        ),
        attempts=1,
        first_findings=(),
        calls=tuple(meter.records),
        totals=meter.totals(),
        statements=STATEMENT_IDS_V2,
    )
