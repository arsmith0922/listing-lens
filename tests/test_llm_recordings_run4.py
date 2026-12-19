"""Run 4 of the drafting script, committed unchanged in live_writer/run-4/ (D91): 15 recordings and
a manifest, eleven v2 first attempts and four retries, made with D90's v2 prompt (pinned by the
hash D90 recorded, not by the code, which will move on) and the v2 schema in declared order. They
load, match the manifest byte for byte, replay with the figures the run printed, and show what
today's checker finds on each answer: seven first attempts pass, four are retried, and all four
retries pass. What D90 set out to change is pinned on the recorded answers: every one writes its
sections and its claim fields in declared order, no section with facts of its own is left empty,
and no claim ends in leaked JSON. The checks every run shares are in live_run_support."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from decimal import Decimal
from itertools import pairwise
from typing import NamedTuple

from listinglens.llm import Recording, load_price_table
from listinglens.llm.cost import price_usage, worst_case_cost
from listinglens.memo.checker_rules import RULE_ORDER_V2
from listinglens.memo.narrative_v2 import SECTIONS_V2
from listinglens.workflow.writer import V2_FORMAT, parse_draft
from tests.live_run_support import (
    RunSpec,
    check_folder,
    check_manifest,
    check_prompt,
    check_requests,
    recording_files,
    replay,
)
from tests.test_llm_recordings_run3 import answer_of, view_of

# the sha256 of the v2 system prompt of D90 (8,715 characters) and of the v2 schema it sends in
# declared order (1,201 characters), as D90 recorded them
D90_PROMPT_SHA = "8b466040ec3b717f73702082301fe142b0c763fc33229c986d40de0227f9af12"
DECLARED_SCHEMA_SHA = "576e1f8ba720a4ad6697f56a17ba04639dcf1ffd609f463860ae47fc882a718e"
MANIFEST_SHA = "4c85c88595c3fb9d1cf45299d323dd95c21b1563cbc02128d55e42d65cf9a5f8"
RUN4 = RunSpec(
    name="run-4",
    recordings=15,
    manifest_sha=MANIFEST_SHA,
    prompt_sha=D90_PROMPT_SHA,
    prompt_chars=8_715,
    purposes={"memo.writer": 11, "memo.writer_retry": 4},
    attempts=15,
    tokens=338_787,
    dollars=Decimal("1.15010780"),
)


class Call(NamedTuple):
    fingerprint: str  # its first 12 characters, as the file name gives them
    input: int
    output: int
    thinking: int
    cost: str
    worst_case: str
    bound: int
    billed: int  # the billed prompt tokens: uncached, written and read
    margin: int  # the bound less the billed prompt


# The 15 calls in the order they were made, typed from the run's output (D91).
CALLS = (
    Call("3ba918a60b86", 9_350, 3_665, 0, "0.06470500", "0.17863200", 14_658, 13_092, 1_566),
    Call("878470243a02", 12_274, 4_158, 0, "0.06650220", "0.19149600", 17_874, 16_016, 1_858),
    Call("14f0bc784f49", 11_458, 4_924, 0, "0.07253020", "0.18790400", 16_976, 15_200, 1_776),
    Call("a5335052ef00", 16_444, 4_922, 0, "0.08248220", "0.20984400", 22_461, 20_186, 2_275),
    Call("0886b2be28e1", 8_873, 3_413, 0, "0.05225020", "0.17653200", 14_133, 12_615, 1_518),
    Call("b764ca60225c", 7_800, 2_932, 0, "0.04529420", "0.17181200", 12_953, 11_542, 1_411),
    Call("f705d221d584", 10_307, 4_005, 0, "0.06103820", "0.18284000", 15_710, 14_049, 1_661),
    Call("ef1021a58adf", 11_836, 4_763, 0, "0.07167620", "0.18956800", 17_392, 15_578, 1_814),
    Call("12adf2d08dd0", 16_661, 5_036, 273, "0.08405620", "0.21080000", 22_700, 20_403, 2_297),
    Call("bfaba6f8ba30", 21_270, 6_428, 0, "0.10719420", "0.23108000", 27_770, 25_012, 2_758),
    Call("b07efd6615ed", 27_797, 6_440, 0, "0.12036820", "0.25979600", 34_949, 31_539, 3_410),
    Call("ce3573dbd467", 22_016, 6_076, 0, "0.10516620", "0.23436000", 28_590, 25_758, 2_832),
    Call("94ff6391e430", 8_768, 3_349, 0, "0.05140020", "0.17606800", 14_017, 12_510, 1_507),
    Call("35b22a69e153", 10_580, 5_298, 0, "0.07451420", "0.18404400", 16_011, 14_322, 1_689),
    Call("62126b8273c6", 15_948, 5_866, 486, "0.09093020", "0.20766000", 21_915, 19_690, 2_225),
)
# The draft each call answers (a draft's second call is its retry) and what today's checker finds
# on its answer under v2's 27 rules: a first attempt's rules as the run printed them, and none on
# each retry, all of which passed.
ANSWERS = (
    ("aacg.one", "none"),
    ("agmh.one", "none"),
    ("aixi.one", "quantity_word:1"),
    ("aixi.one", "none"),
    ("credit_suisse.one", "none"),
    ("ge.one", "none"),
    ("luckin.one", "none"),
    ("trans_american.one", "quantity_word:1"),
    ("trans_american.one", "none"),
    ("aixi.three", "quantity_word:2"),
    ("aixi.three", "none"),
    ("trans_american.three", "none"),
    ("coinbase.one", "none"),
    ("lotus.one", "primary_fact_unreferenced:1"),
    ("lotus.one", "none"),
)
DRAFTS = tuple(draft for draft, _ in ANSWERS)
RULES = tuple(rules for _, rules in ANSWERS)
CACHED_PREFIX = 3_742
CLAIM_FIELDS = ["kind", "text", "refs", "basis"]
# The answers that leave exchange_status empty, by fingerprint: ge.one, luckin.one, both of
# trans_american.one's and trans_american.three's, whose facts hold no Nasdaq status.
NO_EXCHANGE = ("b764ca60225c", "f705d221d584", "ef1021a58adf", "12adf2d08dd0", "ce3573dbd467")
# What would show a leaked field: a key written in the text, or a claim ending past its sentence.
LEAK_MARKS = ("'basis'", '"basis"', "'refs'", '"refs"', "'kind'", '"kind"')
LEAK_ENDS = ("}", ".basis", "]", "'")


def recordings_in_order() -> list[Recording]:
    return sorted(check_prompt(RUN4), key=lambda r: (r.recorded_at, r.request.purpose))


def findings_of(recording: Recording) -> list[str]:
    return [
        f.rule
        for f in parse_draft(recording.response.text, view_of(recording)[1], form=V2_FORMAT)[1]
    ]


def rules_of(recording: Recording) -> str:
    """What today's checker finds under v2's 27 rules, as the run printed it."""
    counts = sorted(Counter(findings_of(recording)).items())
    return ",".join(f"{rule}:{count}" for rule, count in counts) or "none"


def kinds_shown(recording: Recording) -> set[str]:
    """The kinds of the facts the writer was shown, read with plain json from the recorded turn."""
    block = recording.request.messages[0].text.split("\nEND OF FACTS\n")[0]
    return {json.loads(line)["kind"] for line in block.removeprefix("FACTS\n").split("\n")}


def test_run_4_is_15_recordings_and_a_manifest_and_nothing_else() -> None:
    check_folder(RUN4)


def test_every_recording_loads_and_the_manifest_matches_each_file_byte_for_byte() -> None:
    check_manifest(RUN4)


def test_every_recording_carries_d90s_prompt_and_sends_the_v2_schema_in_declared_order() -> None:
    for recording in check_prompt(RUN4):
        user = recording.request.messages[0].text
        assert user.startswith("FACTS\n")
        assert user.endswith("\nEND OF PRIMARY FACTS\nWrite the narrative.")
        schema = recording.request.response_format
        assert schema is not None and len(schema.schema_text) == 1_201
        assert hashlib.sha256(schema.schema_text.encode()).hexdigest() == DECLARED_SCHEMA_SHA


def test_run_4_is_eleven_first_attempts_and_four_retries_each_one_a_completed_answer() -> None:
    check_requests(RUN4)
    made = recordings_in_order()
    for before, recording in pairwise(made):
        if recording.request.purpose == "memo.writer_retry":  # it sends the first draft back
            first, draft, findings = recording.request.messages
            assert before.request.purpose == "memo.writer" and len(before.request.messages) == 1
            assert first == before.request.messages[0] and draft.role == "assistant"
            assert draft.text == before.response.text and findings.role == "user"


def test_the_15_files_are_the_calls_in_the_order_they_were_made() -> None:
    made = recordings_in_order()
    seen: set[str] = set()
    files = []
    for call, draft in zip(CALLS, DRAFTS, strict=True):
        files.append(f"memo.writer{'_retry' if draft in seen else ''}-{call.fingerprint}.json")
        seen.add(draft)
    assert [f"{r.request.purpose}-{r.fingerprint[:12]}.json" for r in made] == files
    assert [p.name for p in recording_files(RUN4)] == sorted(files)
    assert [view_of(r)[0] for r in made] == list(DRAFTS)
    assert made[0].recorded_at == "2026-12-18T22:55:56+00:00"
    assert made[-1].recorded_at == "2026-12-18T23:01:51+00:00"
    retried = [i for i, r in enumerate(made) if r.request.purpose == "memo.writer_retry"]
    assert retried == [3, 8, 10, 14]  # each in the recorded second of its first attempt
    assert all(made[i].recorded_at == made[i - 1].recorded_at for i in retried)


def test_each_calls_usage_bound_and_margin_are_the_figures_the_run_printed() -> None:
    made = recordings_in_order()
    for recording, call in zip(made, CALLS, strict=True):
        usage = recording.response.usage
        got = (usage.input_tokens, usage.output_tokens, usage.thinking_tokens, recording.bound)
        assert got == (call.input, call.output, call.thinking, call.bound), call.fingerprint
        assert usage.prompt_tokens == call.billed
        assert recording.bound - usage.prompt_tokens == call.margin
        assert recording.response.served_model == "claude-sonnet-5-5"
    assert [r.response.usage.cache_write_5m_tokens for r in made] == [CACHED_PREFIX] + [0] * 14
    assert [r.response.usage.cache_read_tokens for r in made] == [0] + [CACHED_PREFIX] * 14
    assert max(c.output for c in CALLS) == 6_440 < 12_000
    assert [c.thinking for c in CALLS if c.thinking] == [273, 486]
    assert (min(c.margin for c in CALLS), max(c.margin for c in CALLS)) == (1_411, 3_410)


def test_the_run_replays_through_the_fake_client_and_the_meter_with_the_figures_it_printed() -> (
    None
):
    totals, recordings = replay(RUN4)
    assert (totals.attempts, totals.tokens, totals.dollars) == (15, 338_787, Decimal("1.1501078"))
    prices = load_price_table().prices_for("claude-sonnet-5-5")
    made = sorted(recordings, key=lambda r: (r.recorded_at, r.request.purpose))
    costs = [price_usage(r.response.usage, prices).total for r in made]
    assert [str(cost) for cost in costs] == [c.cost for c in CALLS]
    worst = [str(worst_case_cost(prices, input_bound=r.bound, max_tokens=12_000)) for r in made]
    assert worst == [c.worst_case for c in CALLS]
    firsts = sum(
        (c for c, r in zip(costs, made, strict=True) if r.request.purpose == "memo.writer"),
        Decimal(0),
    )
    assert (firsts, totals.dollars - firsts) == (Decimal("0.77227100"), Decimal("0.37783680"))


def test_today_the_checker_finds_on_each_answer_what_the_run_printed() -> None:
    assert len(RULE_ORDER_V2) == 27
    assert [rules_of(r) for r in recordings_in_order()] == list(RULES)
    firsts = [rule for rule, draft in zip(RULES, DRAFTS, strict=True) if DRAFTS.count(draft) == 1]
    assert firsts == ["none"] * 7


def test_every_answer_writes_its_sections_and_claim_fields_in_declared_order() -> None:
    """The order the v2 schema now declares (D90), read with plain json from the 15 answers."""
    claims = 0
    for recording in recordings_in_order():
        answer = answer_of(recording)
        assert list(answer) == list(SECTIONS_V2) and len(answer) == 10
        for body in answer.values():
            assert all(list(claim) == CLAIM_FIELDS for claim in body["claims"])
            claims += len(body["claims"])
    assert claims == 459


def test_no_answer_leaves_a_section_with_facts_of_its_own_empty() -> None:
    """section_without_claim never fires, and the only empty section in any answer is
    exchange_status, in the five answers whose facts hold no Nasdaq status."""
    empty: dict[str, list[str]] = {}
    for recording in recordings_in_order():
        assert "section_without_claim" not in findings_of(recording)
        answer = answer_of(recording)
        if sections := [section for section, body in answer.items() if not body["claims"]]:
            empty[recording.fingerprint[:12]] = sections
        assert ("nasdaq_status" in kinds_shown(recording)) == (
            recording.fingerprint[:12] not in NO_EXCHANGE
        )
    assert empty == {fingerprint: ["exchange_status"] for fingerprint in NO_EXCHANGE}


def test_no_claim_ends_in_leaked_json_and_no_placeholder_is_malformed() -> None:
    """The leaks of run 3 are gone: no claim names a field of the claim or ends past its sentence,
    and malformed_placeholder and placeholder_not_in_refs never fire."""
    for recording in recordings_in_order():
        rules = findings_of(recording)
        assert "malformed_placeholder" not in rules and "placeholder_not_in_refs" not in rules
        for body in answer_of(recording).values():
            for claim in body["claims"]:
                text = str(claim["text"])
                assert not any(mark in text for mark in LEAK_MARKS), recording.fingerprint
                assert not text.rstrip().endswith(LEAK_ENDS), recording.fingerprint
