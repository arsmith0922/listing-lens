"""The drafting script's budget for run 3 (D88, commit 6a): 22 attempts, 600,000 tokens and 2.50
dollars, and every one of the eleven drafts sure of its first attempt. Each first prompt is
estimated by the fit on run 2's counted bounds, 2,809 tokens plus one for each 2.13 characters of
the user turn (held here against run 2's nine recordings), plus the v2 system text's added
characters at 3.32 a token and the v2 schema's at 2.13. The bound and the price are the Meter's
own: the count plus a tenth plus 256, at the highest input-side rate of its band, with the whole
output limit. The largest retry carries its first turn, the draft at the whole output limit and
2,000 tokens for the retry turn. Run 3's first bounds give the exact counts."""

from __future__ import annotations

from decimal import Decimal
from typing import Final

from listinglens.llm import load_price_table
from listinglens.llm.anthropic_client import BOUND_MARGIN_PERCENT, BOUND_PAD_TOKENS
from listinglens.llm.cost import worst_case_cost
from listinglens.llm.projector import project_model
from listinglens.memo.narrative import Narrative
from listinglens.memo.narrative_v2 import NarrativeV2
from listinglens.memo.prompt import SYSTEM_PROMPT
from listinglens.memo.prompt_v2 import SYSTEM_PROMPT_V2, user_turn_v2
from tests.draft_memos_support import load_script
from tests.record_support import recordings

draft = load_script()
VIEWS = {d.name: d.view for d in draft.scenario()}
OUTPUT: Final = 12_000
RETRY_TURN: Final = 2_000
# Each draft's estimated first prompt, in tokens, typed from D88's measurements.
ESTIMATES: Final = {
    "aacg.one": 13_109,
    "agmh.one": 16_100,
    "aixi.one": 15_206,
    "credit_suisse.one": 12_667,
    "ge.one": 11_591,
    "luckin.one": 14_110,
    "trans_american.one": 15_604,
    "aixi.three": 25_028,
    "trans_american.three": 25_779,
    "coinbase.one": 12_596,
    "lotus.one": 14_359,
}


def ceil_div(numerator: int, denominator: int) -> int:
    return -(-numerator // denominator)


def bound(count: int) -> int:
    return ceil_div(count * (100 + BOUND_MARGIN_PERCENT), 100) + BOUND_PAD_TOKENS


def fit(user_characters: int) -> int:
    """Run 2's fit: 2,809 tokens and one for each 2.13 characters of the user turn."""
    return 2_809 + ceil_div(user_characters * 100, 213)


def growth() -> int:
    """The tokens v2 adds beside the user turn: its system text's added characters at 3.32 a
    token and its schema's at 2.13."""
    system = len(SYSTEM_PROMPT_V2) - len(SYSTEM_PROMPT)
    schema = len(project_model(NarrativeV2).schema_text) - len(project_model(Narrative).schema_text)
    assert (system, schema) == (2_204, 143)
    return ceil_div(system * 100, 332) + ceil_div(schema * 100, 213)


def worst(count: int) -> Decimal:
    prices = load_price_table().prices_for("claude-sonnet-5-5")
    return worst_case_cost(prices, input_bound=bound(count), max_tokens=OUTPUT)


def test_the_fit_holds_on_run_2s_nine_counted_bounds() -> None:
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


def test_each_drafts_first_prompt_is_estimated_on_its_measured_v2_turn() -> None:
    assert growth() == 732
    assert {name: fit(len(user_turn_v2(v))) + growth() for name, v in VIEWS.items()} == ESTIMATES


def test_the_eleven_first_attempts_and_the_largest_retry_stay_under_the_dollar_cap() -> None:
    firsts = sum((worst(count) for count in ESTIMATES.values()), Decimal(0))
    largest = max(ESTIMATES.values())
    retry = worst(largest + OUTPUT + RETRY_TURN)
    assert (firsts, largest, bound(largest + OUTPUT + RETRY_TURN)) == (
        Decimal("2.10633200"),
        25_779,
        44_013,
    )
    assert retry == Decimal("0.29605200")
    assert firsts + retry == Decimal("2.40238400") <= draft.BUDGET.max_dollars
    assert draft.BUDGET.max_dollars - (firsts + retry) == Decimal("0.09761600")


def test_the_tokens_and_attempts_leave_room_for_every_draft_and_one_retry_each() -> None:
    firsts = sum(count + OUTPUT for count in ESTIMATES.values())
    retry = bound(max(ESTIMATES.values()) + OUTPUT + RETRY_TURN) + OUTPUT
    assert firsts + retry == 364_162 <= draft.BUDGET.max_tokens
    assert draft.BUDGET.max_attempts == 2 * len(ESTIMATES)


def test_the_budget_is_run_3s() -> None:
    budget = draft.BUDGET
    assert (budget.max_attempts, budget.max_tokens, budget.max_dollars) == (
        22,
        600_000,
        Decimal("2.50"),
    )
    assert draft.RUN == "run-3"
