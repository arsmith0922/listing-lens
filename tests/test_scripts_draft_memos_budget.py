"""The drafting script's budget for run 4 (D90), kept for run 5 (D91): 22 attempts, 600,000 tokens
and 2.50 dollars, and every one of the eleven drafts sure of its first attempt. Each first prompt
is estimated as run 3 counted it (D89) plus what has grown since: the v2 system text's 448 added
characters at 3.32 a token, 135 tokens, and nothing for the schema, whose length is unchanged, or
the user turn, which equals run 3's byte for byte. The bound and the price are the Meter's own:
the count plus a tenth plus 256, at the highest input-side rate of its band, with the whole output
limit. The largest retry carries its first turn, the draft at the whole output limit and 2,000
tokens for the retry turn. Run 3's counts were each 135 to 215 tokens under D88's estimates, which
came from a fit on run 2's counted bounds. That history is kept below, with run 4's counts, each 6
tokens under D90's estimate: the 448 characters cost 129 tokens, not 135 (D91)."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Final

from listinglens.llm import Recording, load_price_table, load_recording
from listinglens.llm.anthropic_client import BOUND_MARGIN_PERCENT, BOUND_PAD_TOKENS
from listinglens.llm.cost import worst_case_cost
from listinglens.llm.projector import project_model
from listinglens.memo.narrative import Narrative
from listinglens.memo.prompt import SYSTEM_PROMPT
from listinglens.memo.prompt_v2 import SYSTEM_PROMPT_V2, user_turn_v2
from listinglens.workflow.writer import V2_FORMAT
from tests.draft_memos_support import load_script
from tests.record_support import recordings

draft = load_script()
VIEWS = {d.name: d.view for d in draft.scenario()}
OUTPUT: Final = 12_000
RETRY_TURN: Final = 2_000
RUN3: Final = Path(__file__).parent / "fixtures" / "llm" / "live_writer" / "run-3"
RUN4: Final = RUN3.parent / "run-4"
# Each draft's first recording in run 3 and its counted prompt (the billed prompt tokens), typed
# from the run's output (D89).
COUNTED: Final = {
    "aacg.one": ("5ddc21fe189d", 12_963),
    "agmh.one": ("ea26c5d46a38", 15_887),
    "aixi.one": ("b67ee2e4612a", 15_071),
    "credit_suisse.one": ("ee51a2da849d", 12_486),
    "ge.one": ("74a4ea10c90b", 11_413),
    "luckin.one": ("6870a4cb0590", 13_920),
    "trans_american.one": ("2532d9ad63ff", 15_449),
    "aixi.three": ("c04958e6ac8e", 24_883),
    "trans_american.three": ("f88cac5f7576", 25_629),
    "coinbase.one": ("a2a2ffdc597d", 12_381),
    "lotus.one": ("e594460cc412", 14_193),
}
# Each draft's estimated first prompt for run 4, in tokens, typed from D90's measurements.
ESTIMATES: Final = {
    "aacg.one": 13_098,
    "agmh.one": 16_022,
    "aixi.one": 15_206,
    "credit_suisse.one": 12_621,
    "ge.one": 11_548,
    "luckin.one": 14_055,
    "trans_american.one": 15_584,
    "aixi.three": 25_018,
    "trans_american.three": 25_764,
    "coinbase.one": 12_516,
    "lotus.one": 14_328,
}


def ceil_div(numerator: int, denominator: int) -> int:
    return -(-numerator // denominator)


def bound(count: int) -> int:
    return ceil_div(count * (100 + BOUND_MARGIN_PERCENT), 100) + BOUND_PAD_TOKENS


def tokens(system: int, schema: int) -> int:
    """Added characters as tokens: the system text's at 3.32 a token and the schema's at 2.13."""
    return ceil_div(system * 100, 332) + ceil_div(schema * 100, 213)


def first_of(fingerprint: str) -> Recording:
    return load_recording(RUN3 / f"memo.writer-{fingerprint}.json")


def growth() -> tuple[int, int]:
    """The characters the system text and the schema have grown since run 3's requests."""
    recorded = first_of(COUNTED["agmh.one"][0]).request
    assert recorded.response_format is not None
    system = len(SYSTEM_PROMPT_V2) - len(recorded.system)
    schema = len(V2_FORMAT.schema) - len(recorded.response_format.schema_text)
    return system, schema


def worst(count: int) -> Decimal:
    prices = load_price_table().prices_for("claude-sonnet-5-5")
    return worst_case_cost(prices, input_bound=bound(count), max_tokens=OUTPUT)


def test_each_drafts_first_prompt_is_run_3s_count_plus_the_growth_since() -> None:
    assert growth() == (448, 0) and tokens(*growth()) == 135
    for name, (fingerprint, count) in COUNTED.items():
        recording = first_of(fingerprint)
        assert recording.response.usage.prompt_tokens == count, name
        assert recording.bound == bound(count), name
        assert user_turn_v2(VIEWS[name]) == recording.request.messages[0].text, name
    assert list(VIEWS) == list(COUNTED) == list(ESTIMATES)
    assert {name: count + tokens(*growth()) for name, (_, count) in COUNTED.items()} == ESTIMATES


def test_the_eleven_first_attempts_and_the_largest_retry_stay_under_the_dollar_cap() -> None:
    firsts = sum((worst(count) for count in ESTIMATES.values()), Decimal(0))
    largest = max(ESTIMATES.values())
    retry = worst(largest + OUTPUT + RETRY_TURN)
    assert (firsts, largest, bound(largest + OUTPUT + RETRY_TURN)) == (
        Decimal("2.10462800"),
        25_764,
        43_997,
    )
    assert (bound(min(ESTIMATES.values())), bound(largest)) == (12_959, 28_597)
    assert retry == Decimal("0.29598800")
    assert firsts + retry == Decimal("2.40061600") <= draft.BUDGET.max_dollars
    assert draft.BUDGET.max_dollars - (firsts + retry) == Decimal("0.09938400")


def test_the_tokens_and_attempts_leave_room_for_every_draft_and_one_retry_each() -> None:
    firsts = sum(count + OUTPUT for count in ESTIMATES.values())
    retry = bound(max(ESTIMATES.values()) + OUTPUT + RETRY_TURN) + OUTPUT
    assert firsts + retry == 363_757 <= draft.BUDGET.max_tokens
    at_bounds = sum(bound(count) + OUTPUT for count in ESTIMATES.values()) + retry
    assert at_bounds == 384_154 <= draft.BUDGET.max_tokens
    assert draft.BUDGET.max_attempts == 2 * len(ESTIMATES)


def test_the_budget_is_run_3s_kept_for_run_4_and_run_5() -> None:
    budget = draft.BUDGET
    assert (budget.max_attempts, budget.max_tokens, budget.max_dollars) == (
        22,
        600_000,
        Decimal("2.50"),
    )
    assert draft.RUN == "run-5"


def fit(user_characters: int) -> int:
    """D88's fit on run 2: 2,809 tokens and one for each 2.13 characters of the user turn."""
    return 2_809 + ceil_div(user_characters * 100, 213)


def test_d88s_fit_held_on_run_2s_nine_counted_bounds() -> None:
    """Each recorded bound is the counted prompt plus a tenth plus 256, and exactly one count
    gives it. The fit is never more than 30 tokens under a count (aixi.one) and at most 43 over
    one (ge.one), the side that only holds more in reserve."""
    first = {k: r for k, r in recordings("run-2").items() if k[1] == "memo.writer"}
    assert len(first) == 9
    residuals = []
    for recording in first.values():
        count = (recording.bound - BOUND_PAD_TOKENS) * 100 // (100 + BOUND_MARGIN_PERCENT)
        assert bound(count) == recording.bound
        residuals.append(fit(len(recording.request.messages[0].text)) - count)
    assert (min(residuals), max(residuals)) == (-30, 43)


def test_run_3s_counted_first_prompts_were_each_under_d88s_estimate() -> None:
    """D88 estimated each first prompt by the fit plus v2's growth over v1 (2,204 characters of
    system text and 143 of schema, 732 tokens), and each of run 3's counts came in 135 tokens
    (aixi.one) to 215 (coinbase.one) under it (D89)."""
    recorded = first_of(COUNTED["agmh.one"][0]).request
    assert recorded.response_format is not None
    v1_schema = project_model(Narrative).schema_text
    v2_growth = (
        len(recorded.system) - len(SYSTEM_PROMPT),
        len(recorded.response_format.schema_text) - len(v1_schema),
    )
    assert v2_growth == (2_204, 143) and tokens(*v2_growth) == 732
    under: dict[str, int] = {}
    for name, (fingerprint, count) in COUNTED.items():
        turn = first_of(fingerprint).request.messages[0].text
        under[name] = fit(len(turn)) + tokens(*v2_growth) - count
    assert (min(under.values()), max(under.values())) == (135, 215)
    assert [name for name, gap in under.items() if gap in (135, 215)] == [
        "aixi.one",
        "coinbase.one",
    ]


# Each draft's first recording in run 4 and its counted prompt (the billed prompt tokens), typed
# from the run's output (D91).
COUNTED_RUN4: Final = {
    "aacg.one": ("3ba918a60b86", 13_092),
    "agmh.one": ("878470243a02", 16_016),
    "aixi.one": ("14f0bc784f49", 15_200),
    "credit_suisse.one": ("0886b2be28e1", 12_615),
    "ge.one": ("b764ca60225c", 11_542),
    "luckin.one": ("f705d221d584", 14_049),
    "trans_american.one": ("ef1021a58adf", 15_578),
    "aixi.three": ("bfaba6f8ba30", 25_012),
    "trans_american.three": ("ce3573dbd467", 25_758),
    "coinbase.one": ("94ff6391e430", 12_510),
    "lotus.one": ("35b22a69e153", 14_322),
}


def test_run_4s_counted_first_prompts_were_each_6_tokens_under_d90s_estimate() -> None:
    """Each of run 4's eleven first prompts is run 3's count plus 129 tokens, where D90 estimated
    135 for the system text's 448 added characters at 3.32 a token, so each came in 6 under."""
    for name, (fingerprint, count) in COUNTED_RUN4.items():
        recording = load_recording(RUN4 / f"memo.writer-{fingerprint}.json")
        assert recording.response.usage.prompt_tokens == count, name
        assert recording.bound == bound(count), name
        assert count <= ESTIMATES[name], name
    assert list(COUNTED_RUN4) == list(ESTIMATES)
    under = {name: ESTIMATES[name] - count for name, (_, count) in COUNTED_RUN4.items()}
    assert set(under.values()) == {6} and len(under) == 11
    grown = {count - COUNTED[name][1] for name, (_, count) in COUNTED_RUN4.items()}
    assert grown == {129} and growth() == (448, 0) and tokens(*growth()) == 129 + 6
