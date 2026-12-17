from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from datetime import datetime
from typing import Final

from pydantic import BaseModel, model_validator

from listinglens.llm.ledger import CallRecord, RunTotals
from listinglens.llm.models import ModelRequest
from listinglens.memo.canonical import fact_set_digest
from listinglens.memo.checker import CheckFinding
from listinglens.memo.context import RunContext
from listinglens.memo.facts import FactSet
from listinglens.memo.narrative_v2 import NarrativeV2
from listinglens.memo.statements_v2 import STATEMENT_IDS_V2
from listinglens.workflow.record import MemoRecord, WriterIdentity
from listinglens.workflow.verify import FORMAT_V2, check_record
from listinglens.workflow.writer import CONFIG, Written

# The record of a v2 memo (D88, beside D72's): the same fields as a v1 record, its narrative a
# NarrativeV2 and its fact set memo-facts-v2, with the six statements of the v2 list. The validator
# reads it under the v2 layout. Its JSON text is ASCII: every character above U+007F, which only a
# flag's quote holds, is written as a lowercase \u escape, and one above U+FFFF as its surrogate
# pair, exactly as json.dumps writes them (ruling 2). A v1 record is written as it always was.
RECORD_FORMAT_V2: Final = FORMAT_V2


class MemoRecordV2(BaseModel):
    model_config = CONFIG

    format: str
    created_at: datetime
    run_context: RunContext
    fact_set: FactSet
    fact_set_digest: str
    narrative: NarrativeV2
    writer: WriterIdentity
    attempts: int
    first_findings: tuple[CheckFinding, ...]
    calls: tuple[CallRecord, ...]
    totals: RunTotals
    statements: tuple[str, ...]

    @model_validator(mode="after")
    def _the_record_holds_together(self) -> MemoRecordV2:
        check_record(self)
        return self


def build_record_v2(
    *,
    created_at: datetime,
    context: RunContext,
    fact_set: FactSet,
    written: Written[NarrativeV2],
    first_request: ModelRequest,
    calls: Sequence[CallRecord],
    totals: RunTotals,
) -> MemoRecordV2:
    """The v2 record of one run, as build_record makes a v1 record: the writer's result and
    request, the meter's records and totals, under the v2 format and statements."""
    return MemoRecordV2(
        format=RECORD_FORMAT_V2,
        created_at=created_at,
        run_context=context,
        fact_set=fact_set,
        fact_set_digest=fact_set_digest(fact_set),
        narrative=written.narrative,
        writer=WriterIdentity(
            model=first_request.model,
            effort=first_request.effort,
            max_tokens=first_request.max_tokens,
            system_cache=first_request.system_cache,
            prompt_sha256=hashlib.sha256(first_request.system.encode("utf-8")).hexdigest(),
        ),
        attempts=written.attempts,
        first_findings=written.first_findings,
        calls=tuple(calls),
        totals=totals,
        statements=STATEMENT_IDS_V2,
    )


def load_record(text: str | bytes) -> MemoRecord | MemoRecordV2:
    """A stored record by its own format's model, read first: memo-record-v2 by MemoRecordV2 and
    anything else by MemoRecord, whose validator refuses a format it does not know (ruling 5)."""
    try:
        head: object = json.loads(text)
    except ValueError:
        head = None
    if isinstance(head, dict) and head.get("format") == FORMAT_V2:
        return MemoRecordV2.model_validate_json(text)
    return MemoRecord.model_validate_json(text)


def record_json(record: MemoRecord | MemoRecordV2) -> str:
    """The record's JSON text: a v2 record ASCII-escaped, a v1 record as model_dump_json writes
    it, byte for byte."""
    if isinstance(record, MemoRecordV2):
        return record.model_dump_json(ensure_ascii=True)
    return record.model_dump_json()
