"""The older-figure rule of a v2 draft (D88, commit 4): a claim that places the amount of a figure
the writer was shown as older places that same figure's period too. It reads the view: ATA's 2021
income from continuing operations is marked older, its 2025 figures are not. v1 never has the
rule."""

from __future__ import annotations

from functools import cache

from listinglens.memo.build import build_fact_set_v2
from listinglens.memo.checker import check_narrative
from listinglens.memo.narrative import Claim
from listinglens.memo.view import WriterView, build_writer_view
from tests.memo_drafts import narrative_of
from tests.memo_results_v2 import results_v2
from tests.memo_v2_draft import fact
from tests.memo_v2_draft import narrative_v2_of as v2_of

OLDER = "fig.income_from_continuing_operations.2021-12-31"
LATEST = "fig.net_income.2025-12-31"
BUILT = "fig.x"


@cache
def aacg_view() -> WriterView:
    return build_writer_view(build_fact_set_v2(results_v2("aacg")).facts)


def claim_rules(text: str, *refs: str) -> list[str]:
    """The rules one claim in reported_financials fires over ATA's v2 view (the primary facts the
    lone claim leaves unreferenced aside)."""
    draft = v2_of({"reported_financials": [fact(text, *refs)]})
    return [f.rule for f in check_narrative(draft, aacg_view()) if f.claim_index is not None]


def test_the_view_shows_one_older_figure_and_it_carries_older() -> None:
    view = aacg_view()
    older = [fact_id for fact_id, keys in view.carried.items() if "older" in keys]
    assert older == [OLDER]
    assert view.kinds[OLDER] == "figure" and "period" in view.carried[OLDER]
    assert "older" not in view.carried[LATEST]


def test_an_older_amount_alone_is_refused_and_with_its_period_passes() -> None:
    assert claim_rules(f"It reported {{{OLDER}:amount}}.", OLDER) == ["older_figure_without_period"]
    assert claim_rules(f"It reported {{{OLDER}:amount}} for {{{OLDER}:period}}.", OLDER) == []
    assert claim_rules(f"The period {{{OLDER}:period}} is older.", OLDER) == []


def test_another_figures_period_does_not_place_the_older_figures() -> None:
    text = f"It reported {{{OLDER}:amount}} and {{{LATEST}:amount}} for {{{LATEST}:period}}."
    assert claim_rules(text, OLDER, LATEST) == ["older_figure_without_period"]


def test_a_figure_not_marked_older_may_place_its_amount_alone() -> None:
    assert claim_rules(f"It reported {{{LATEST}:amount}}.", LATEST) == []


def test_the_rule_is_reported_after_the_field_rules_and_before_the_text_rules() -> None:
    text = f"It reported {{{OLDER}:amount}} {{{OLDER}:concept}} twice."
    assert claim_rules(text, OLDER) == [
        "field_not_allowed",
        "older_figure_without_period",
        "quantity_word",
    ]


def test_v1_never_has_the_older_figure_rule() -> None:
    row = '{"id":"fig.x","kind":"figure","value":{"amount":"1","older":true,"period":"p"}}'
    view = WriterView(
        text=row,
        kinds={BUILT: "figure"},
        primary=(),
        carried={BUILT: ("amount", "older", "period")},
    )
    claim = Claim(kind="fact", text=f"It reported {{{BUILT}:amount}}.", refs=(BUILT,), basis=())
    assert check_narrative(narrative_of({"reported_financials": [claim]}), view) == ()
    v2_rules = [f.rule for f in check_narrative(v2_of({"reported_financials": [claim]}), view)]
    assert v2_rules == ["older_figure_without_period", "section_without_claim"]
