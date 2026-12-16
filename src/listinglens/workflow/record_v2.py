from __future__ import annotations

import json
from datetime import datetime
from typing import Final

from pydantic import BaseModel, model_validator

from listinglens.llm.ledger import CallRecord, RunTotals
from listinglens.memo.checker import CheckFinding
from listinglens.memo.context import RunContext
from listinglens.memo.facts import FactSet
from listinglens.memo.narrative_v2 import NarrativeV2
from listinglens.workflow.record import MemoRecord, WriterIdentity
from listinglens.workflow.verify import FORMAT_V2, check_record
from listinglens.workflow.writer import CONFIG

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
