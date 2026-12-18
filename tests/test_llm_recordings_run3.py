"""Run 3 of the drafting script, committed unchanged in live_writer/run-3/ (D89): 16 recordings and
a manifest, eleven v2 first attempts and five retries, made with the v2 prompt of D88 (pinned by
the hash of the text `git show f6c0a24` gives, not by the code, which will move on). They load,
match the manifest byte for byte, replay with the figures the run printed, and show what today's
checker finds on each answer under the v2 format. Under run 3's 26 rules: six first attempts pass,
five hold only company claims and are retried, and four of the retries pass. The empty-section rule
of D90 also finds sections with facts and no claim on nine answers, so today five first attempts
and two retries pass. The checks every run shares are in live_run_support."""

from __future__ import annotations

import json
from collections import Counter
from decimal import Decimal
from itertools import pairwise
from typing import NamedTuple

from listinglens.llm import Recording, load_price_table, load_recordings
from listinglens.llm.cost import price_usage, worst_case_cost
from listinglens.memo.checker_rules import RULE_ORDER_V2
from listinglens.memo.narrative_v2 import SECTIONS_V2
from listinglens.memo.view import WriterView
from listinglens.workflow.writer import V2_FORMAT, parse_draft
from tests.live_run_support import (
    RunSpec,
    check_folder,
    check_manifest,
    check_prompt,
    check_requests,
    recording_files,
    replay,
    run_dir,
)
from tests.test_llm_recordings_run2 import RUN2
from tests.test_memo_classification import pairs, recorded_pairs
from tests.test_scripts_draft_memos import VIEWS

# the sha256 of the v2 system prompt of D88, from the _PARAGRAPHS_V2 literal of
# `git show f6c0a24:src/listinglens/memo/prompt_v2.py` joined by blank lines (8,267 characters)
D88_PROMPT_SHA = "a993e1ca7bd91c68cab06cebac38d173c5a8854f8fd9bf7c5ec30bf53b6e2465"
MANIFEST_SHA = "baa741e8d5c7425c28e1d3ed650a25b2f7cacd40f006f51f60211e084fa11af0"
RUN3 = RunSpec(
    name="run-3",
    recordings=16,
    manifest_sha=MANIFEST_SHA,
    prompt_sha=D88_PROMPT_SHA,
    prompt_chars=8_267,
    purposes={"memo.writer": 11, "memo.writer_retry": 5},
    attempts=16,
    tokens=303_259,
    dollars=Decimal("0.82863400"),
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


# The 16 calls in the order they were made, typed from the run's output (D89).
CALLS = (
    Call("5ddc21fe189d", 9_350, 3_118, 0, "0.05891250", "0.17806400", 14_516, 12_963, 1_553),
    Call("ea26c5d46a38", 12_274, 239, 0, "0.02729930", "0.19092800", 17_732, 15_887, 1_845),
    Call("eb989719dd41", 13_482, 2_093, 0, "0.04825530", "0.19624400", 19_061, 17_095, 1_966),
    Call("b67ee2e4612a", 11_458, 244, 0, "0.02571730", "0.18734000", 16_835, 15_071, 1_764),
    Call("ecb6362d0e15", 12_692, 5_825, 871, "0.08399530", "0.19276800", 18_192, 16_305, 1_887),
    Call("ee51a2da849d", 8_873, 2_548, 0, "0.04358730", "0.17596400", 13_991, 12_486, 1_505),
    Call("74a4ea10c90b", 7_800, 2_492, 0, "0.04088130", "0.17124400", 12_811, 11_413, 1_398),
    Call("6870a4cb0590", 10_307, 3_627, 0, "0.05724530", "0.18227200", 15_568, 13_920, 1_648),
    Call("2532d9ad63ff", 11_836, 3_838, 0, "0.06241330", "0.18900000", 17_250, 15_449, 1_801),
    Call("c04958e6ac8e", 21_270, 242, 0, "0.04532130", "0.23051200", 27_628, 24_883, 2_745),
    Call("0552046ed9ac", 23_176, 8_892, 1_229, "0.13563330", "0.23889600", 29_724, 26_789, 2_935),
    Call("f88cac5f7576", 22_016, 2_931, 0, "0.07370330", "0.23379200", 28_448, 25_629, 2_819),
    Call("a2a2ffdc597d", 8_768, 381, 0, "0.02170730", "0.17550400", 13_876, 12_381, 1_495),
    Call("f8d40dd7dfe8", 9_458, 1_201, 0, "0.03128730", "0.17854000", 14_635, 13_071, 1_564),
    Call("e594460cc412", 10_580, 421, 0, "0.02573130", "0.18347600", 15_869, 14_193, 1_676),
    Call("0dfc7a79b8c8", 11_701, 2_318, 0, "0.04694330", "0.18840800", 17_102, 15_314, 1_788),
)
# The draft each call answers (a draft's second call is its retry) and what the checker finds on
# its answer, as the run printed it: a first attempt's rules, agmh.one's rules after its retry,
# and none on a retry that passed.
PUF = "primary_fact_unreferenced"
ANSWERS = (
    ("aacg.one", "none"),
    ("agmh.one", f"{PUF}:21"),
    ("agmh.one", "quantity_word:1"),
    ("aixi.one", f"malformed_placeholder:1,{PUF}:21"),
    ("aixi.one", "none"),
    ("credit_suisse.one", "none"),
    ("ge.one", "none"),
    ("luckin.one", "none"),
    ("trans_american.one", "none"),
    ("aixi.three", f"malformed_placeholder:1,{PUF}:37"),
    ("aixi.three", "none"),
    ("trans_american.three", "none"),
    ("coinbase.one", f"{PUF}:8"),
    ("coinbase.one", "none"),
    ("lotus.one", f"malformed_placeholder:1,{PUF}:15"),
    ("lotus.one", "none"),
)
DRAFTS = tuple(draft for draft, _ in ANSWERS)
RULES = tuple(rules for _, rules in ANSWERS)
SECTION = "section_without_claim"
RUN3_RULES = frozenset(RULE_ORDER_V2) - {SECTION}  # the 26 rules run 3 was checked under
LATER = ("standards", "not_measured", "exchange_status", "filings", "verdict")
# What the empty-section rule (D90) finds today, by fingerprint: nine sections on each company-only
# first attempt, and the sections after findings on four more (trans_american.three's first has no
# exchange_status fact).
STUBS = ("ea26c5d46a38", "b67ee2e4612a", "c04958e6ac8e", "a2a2ffdc597d", "e594460cc412")
EMPTY_TODAY = {
    **dict.fromkeys(STUBS, SECTIONS_V2[1:]),
    **dict.fromkeys(("eb989719dd41", "f8d40dd7dfe8", "0dfc7a79b8c8"), LATER),
    "f88cac5f7576": tuple(s for s in LATER if s != "exchange_status"),
}
CACHED_PREFIX = 3_613
# The five first attempts that were retried: their company claims, and how the first one ends.
COMPANY_ONLY = {"agmh.one": 1, "aixi.one": 1, "aixi.three": 1, "coinbase.one": 2, "lotus.one": 3}
LEAKED = {
    "agmh.one": ".basis",
    "aixi.one": ".','basis':[]}",
    "aixi.three": ".','basis':[]}",
    "lotus.one": ".}",
}


def recordings_in_order() -> list[Recording]:
    return sorted(check_prompt(RUN3), key=lambda r: (r.recorded_at, r.request.purpose))


def view_of(recording: Recording) -> tuple[str, WriterView]:
    """The scenario draft whose facts (ids and kinds, in order) the recording was shown."""
    wanted = recorded_pairs(recording)
    (name,) = [name for name, view in VIEWS.items() if pairs(view) == wanted]
    return name, VIEWS[name]


def rules_of(recording: Recording) -> str:
    """What the checker finds under run 3's 26 rules, as the run printed it."""
    _, view = view_of(recording)
    findings = parse_draft(recording.response.text, view, form=V2_FORMAT)[1]
    counts = sorted(Counter(f.rule for f in findings if f.rule in RUN3_RULES).items())
    return ",".join(f"{rule}:{count}" for rule, count in counts) or "none"


def answer_of(recording: Recording) -> dict[str, dict[str, list[dict[str, str]]]]:
    loaded: dict[str, dict[str, list[dict[str, str]]]] = json.loads(recording.response.text)
    return loaded


def test_run_3_is_16_recordings_and_a_manifest_and_nothing_else() -> None:
    check_folder(RUN3)


def test_every_recording_loads_and_the_manifest_matches_each_file_byte_for_byte() -> None:
    check_manifest(RUN3)


def test_every_recording_carries_the_v2_prompt_of_d88_and_nothing_else_as_its_system_text() -> None:
    for recording in check_prompt(RUN3):
        user = recording.request.messages[0].text
        assert user.startswith("FACTS\n")
        assert user.endswith("\nEND OF PRIMARY FACTS\nWrite the narrative.")


def test_run_3_is_eleven_first_attempts_and_five_retries_each_one_a_completed_answer() -> None:
    check_requests(RUN3)
    made = recordings_in_order()
    for before, recording in pairwise(made):
        if recording.request.purpose == "memo.writer_retry":  # it sends the first draft back
            first, draft, findings = recording.request.messages
            assert before.request.purpose == "memo.writer" and len(before.request.messages) == 1
            assert first == before.request.messages[0] and draft.role == "assistant"
            assert draft.text == before.response.text and findings.role == "user"


def test_the_16_files_are_the_calls_in_the_order_they_were_made() -> None:
    made = recordings_in_order()
    seen: set[str] = set()
    files = []
    for call, draft in zip(CALLS, DRAFTS, strict=True):
        files.append(f"memo.writer{'_retry' if draft in seen else ''}-{call.fingerprint}.json")
        seen.add(draft)
    assert [f"{r.request.purpose}-{r.fingerprint[:12]}.json" for r in made] == files
    assert [p.name for p in recording_files(RUN3)] == sorted(files)
    assert [view_of(r)[0] for r in made] == list(DRAFTS)
    assert made[0].recorded_at == "2026-12-17T23:16:09+00:00"
    assert made[-1].recorded_at == "2026-12-17T23:19:54+00:00"
    retried = [i for i, r in enumerate(made) if r.request.purpose == "memo.writer_retry"]
    assert retried == [2, 4, 10, 13, 15]  # each in the recorded second of its first attempt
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
    assert [r.response.usage.cache_write_5m_tokens for r in made] == [CACHED_PREFIX] + [0] * 15
    assert [r.response.usage.cache_read_tokens for r in made] == [0] + [CACHED_PREFIX] * 15
    assert max(c.output for c in CALLS) == 8_892 < 12_000
    assert [c.thinking for c in CALLS if c.thinking] == [871, 1_229]
    assert (min(c.margin for c in CALLS), max(c.margin for c in CALLS)) == (1_398, 2_935)


def test_the_run_replays_through_the_fake_client_and_the_meter_with_the_figures_it_printed() -> (
    None
):
    totals, recordings = replay(RUN3)
    assert (totals.attempts, totals.tokens, totals.dollars) == (16, 303_259, Decimal("0.828634"))
    prices = load_price_table().prices_for("claude-sonnet-5-5")
    made = sorted(recordings, key=lambda r: (r.recorded_at, r.request.purpose))
    costs = [str(price_usage(r.response.usage, prices).total) for r in made]
    assert costs == [c.cost for c in CALLS]
    worst = [str(worst_case_cost(prices, input_bound=r.bound, max_tokens=12_000)) for r in made]
    assert worst == [c.worst_case for c in CALLS]


def test_today_the_checker_finds_on_each_answer_what_the_run_printed() -> None:
    assert [rules_of(r) for r in recordings_in_order()] == list(RULES)
    firsts = [rule for rule, draft in zip(RULES, DRAFTS, strict=True) if draft not in COMPANY_ONLY]
    assert firsts == ["none"] * 6


def test_today_the_empty_section_rule_finds_nine_answers_and_two_retries_still_pass() -> None:
    found: dict[str, tuple[str | None, ...]] = {}
    passing: list[str] = []
    for recording in recordings_in_order():
        findings = parse_draft(recording.response.text, view_of(recording)[1], form=V2_FORMAT)[1]
        if sections := tuple(f.section for f in findings if f.rule == SECTION):
            found[recording.fingerprint[:12]] = sections
        passing += [] if findings else [f"{recording.request.purpose}:{view_of(recording)[0]}"]
    assert found == EMPTY_TODAY and len(RUN3_RULES) == 26
    assert sum(len(sections) for sections in found.values()) == 64 and len(passing) == 7
    assert [p.split(":")[1] for p in passing if "retry" in p] == ["aixi.one", "aixi.three"]


def test_the_five_retried_first_attempts_hold_only_company_claims() -> None:
    """Four end their first claim in leaked JSON, and malformed_placeholder fires on three of
    them. agmh.one's ends ".basis", which no rule finds."""
    made = recordings_in_order()
    firsts = {
        view_of(r)[0]: r
        for r in made
        if r.request.purpose == "memo.writer" and view_of(r)[0] in COMPANY_ONLY
    }
    for name, recording in firsts.items():
        answer = answer_of(recording)
        held = {section: len(body["claims"]) for section, body in answer.items() if body["claims"]}
        assert held == {"company": COMPANY_ONLY[name]}, name
        texts = [claim["text"] for claim in answer["company"]["claims"]]
        if name in LEAKED:
            assert texts[0].endswith(LEAKED[name]), name
        else:
            assert texts[0].endswith("}."), name  # coinbase.one's ends at its placeholder
        assert all("basis" not in text for text in texts[1:]), name
    outputs = sorted(r.response.usage.output_tokens for r in firsts.values())
    assert outputs == [239, 242, 244, 381, 421]


def test_agmh_ones_retry_fails_on_one_quantity_word_in_the_second_claim_of_red_flags() -> None:
    """The rejection is pinned here since D90 retired the command's replay of it (D89)."""
    (retry,) = [r for r in recordings_in_order() if r.fingerprint.startswith("eb989719dd41")]
    _, view = view_of(retry)
    narrative, findings = parse_draft(retry.response.text, view, form=V2_FORMAT)
    assert narrative is not None  # it parses: one word, and today the sections after findings
    assert [(f.rule, f.section, f.claim_index) for f in findings] == [
        ("quantity_word", "red_flags", 1),
        *((SECTION, section, None) for section in LATER),
    ]
    second = answer_of(retry)["red_flags"]["claims"][1]["text"]
    assert second.startswith("Two missed annual report flags are dated")


def test_every_recorded_answer_of_runs_2_and_3_writes_its_sections_and_claim_fields_in_order() -> (
    None
):
    """Alphabetical order, as a fact about the 25 recorded answers only (D89)."""
    claims = 0
    for spec, sections in ((RUN2, 7), (RUN3, 10)):
        for recording in load_recordings(run_dir(spec)):
            answer = answer_of(recording)
            assert list(answer) == sorted(answer) and len(answer) == sections
            for body in answer.values():
                assert all(
                    list(claim) == ["basis", "kind", "refs", "text"] for claim in body["claims"]
                )
                claims += len(body["claims"])
    assert claims == 468
