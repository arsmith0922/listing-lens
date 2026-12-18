"""The writer in the v2 format (D88, commit 6a, ruling 3): the v2 system text, user turn and
narrative schema in the first request, the schema in declared order and v1's sorted (D90), the
retry built on them, a draft read as a NarrativeV2, and a draft that will not build read under the
v2 layout. The format is a required keyword with no
default: a call without one is refused with a TypeError at the call, and mypy refuses it too, so
no caller can send the v1 prompt for v2 facts without naming V1_FORMAT."""

from __future__ import annotations

import importlib
import json
from collections.abc import Sequence

import pytest

from listinglens.core.errors import NarrativeRejected
from listinglens.llm import FakeModelClient, ModelResponse, make_recording
from listinglens.llm.projector import project_model
from listinglens.memo.layouts import V2
from listinglens.memo.narrative import Narrative
from listinglens.memo.narrative_v2 import NarrativeV2
from listinglens.memo.prompt import RETRY_HEAD
from listinglens.memo.prompt_v2 import SYSTEM_PROMPT_V2, user_turn_v2
from listinglens.workflow.writer import (
    DEFAULT_CONFIG,
    V1_FORMAT,
    V2_FORMAT,
    first_request,
    parse_draft,
    retry_request,
    write_narrative,
)
from tests.command_support import agmh_view
from tests.memo_v2_draft import agmh_draft
from tests.trace_support import spoiled_draft
from tests.workflow_support import AT, answer, metered

GOOD = agmh_draft().model_dump_json()


def v2_client(replies: Sequence[ModelResponse]) -> FakeModelClient:
    """Recordings for the v2 first request and, with a second reply, the retry after the first."""
    view = agmh_view()
    first = first_request(view, DEFAULT_CONFIG, form=V2_FORMAT)
    requests = [first]
    if len(replies) == 2:
        findings = parse_draft(replies[0].text, view, form=V2_FORMAT)[1]
        requests.append(retry_request(first, replies[0].text, findings))
    return FakeModelClient(
        make_recording(request, bound=20_000, response=reply, source="hand", recorded_at=AT)
        for request, reply in zip(requests, replies, strict=True)
    )


def test_the_first_v2_request_is_the_v2_prompt_turn_and_schema_and_todays_fields() -> None:
    view = agmh_view()
    request = first_request(view, DEFAULT_CONFIG, form=V2_FORMAT)
    assert request.system == SYSTEM_PROMPT_V2
    assert [(m.role, m.text) for m in request.messages] == [("user", user_turn_v2(view))]
    assert request.response_format is not None
    assert request.response_format.name == "narrative"
    declared = project_model(NarrativeV2, order="declared").schema_text
    assert request.response_format.schema_text == declared == V2_FORMAT.schema
    assert declared != project_model(NarrativeV2).schema_text
    assert (request.model, request.effort, request.max_tokens, request.system_cache) == (
        "claude-sonnet-5-5",
        "medium",
        12_000,
        "5m",
    )
    assert request.purpose == "memo.writer"


def test_a_v2_draft_that_passes_is_written_as_a_narrative_v2_in_one_attempt() -> None:
    meter, spy = metered(v2_client([answer(GOOD)]))
    written = write_narrative(meter, agmh_view(), form=V2_FORMAT)
    assert isinstance(written.narrative, NarrativeV2) and written.narrative == agmh_draft()
    assert (written.attempts, written.first_findings) == (1, ())
    assert [r.system for r in spy.requests] == [SYSTEM_PROMPT_V2]


def test_a_refused_v2_draft_is_retried_on_the_v2_turns_and_its_findings() -> None:
    spoiled = spoiled_draft()
    meter, spy = metered(v2_client([answer(spoiled), answer(GOOD, number=2)]))
    written = write_narrative(meter, agmh_view(), form=V2_FORMAT)
    assert written.attempts == 2
    assert [f.rule for f in written.first_findings] == ["digit_in_text", "quantity_word"]
    retry = spy.requests[1]
    assert retry.purpose == "memo.writer_retry" and retry.system == SYSTEM_PROMPT_V2
    assert [m.role for m in retry.messages] == ["user", "assistant", "user"]
    assert retry.messages[1].text == spoiled and retry.messages[2].text.startswith(RETRY_HEAD)


def test_a_v2_draft_rejected_twice_raises_with_the_last_findings() -> None:
    spoiled = spoiled_draft()
    meter, _ = metered(v2_client([answer(spoiled), answer(spoiled, number=2)]))
    with pytest.raises(NarrativeRejected) as caught:
        write_narrative(meter, agmh_view(), form=V2_FORMAT)
    assert sorted({f.rule for f in caught.value.findings}) == ["digit_in_text", "quantity_word"]


def test_a_v2_draft_that_will_not_build_is_read_under_the_v2_layout() -> None:
    """The company section is v2's alone, so only the v2 layout keeps it as the place of its
    error. The v1 layout, which has no such section, would drop it."""
    broken = json.loads(GOOD)
    broken["company"]["claims"][0]["refs"] = "not a list"
    narrative, findings = parse_draft(json.dumps(broken), agmh_view(), form=V2_FORMAT)
    assert narrative is None and findings
    assert {f.section for f in findings} == {"company"}
    assert all(f.rule in V2.rules for f in findings)
    v1_narrative, v1_findings = parse_draft(json.dumps(broken), agmh_view(), form=V1_FORMAT)
    assert v1_narrative is None and {f.section for f in v1_findings} != {"company"}


def test_a_call_without_a_format_is_refused() -> None:
    """The format has no default: each call without one raises a TypeError at the call. mypy
    refuses these calls too (a missing named argument), so the module is reached here as a plain
    module, which mypy does not read into."""
    writer = importlib.import_module("listinglens.workflow.writer")
    view, meter = agmh_view(), metered(v2_client([answer(GOOD)]))[0]
    with pytest.raises(TypeError, match="form"):
        writer.first_request(view, DEFAULT_CONFIG)
    with pytest.raises(TypeError, match="form"):
        writer.parse_draft(GOOD, view)
    with pytest.raises(TypeError, match="form"):
        writer.write_narrative(meter, view)


def test_each_format_names_the_schema_it_sends_v1s_sorted_and_v2s_declared() -> None:
    assert V1_FORMAT.schema == project_model(Narrative).schema_text
    assert V1_FORMAT.schema == project_model(Narrative, order="sorted").schema_text
    assert V2_FORMAT.schema == project_model(NarrativeV2, order="declared").schema_text
    v1 = first_request(agmh_view(), DEFAULT_CONFIG, form=V1_FORMAT).response_format
    assert v1 is not None and v1.schema_text == V1_FORMAT.schema
    assert list(json.loads(V2_FORMAT.schema)["properties"])[:2] == ["company", "route"]
    assert list(json.loads(V1_FORMAT.schema)["properties"])[:2] == ["exchange_status", "filings"]
