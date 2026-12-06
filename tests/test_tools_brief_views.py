"""The brief tier's views (D85): their own texts are the approved ones, every mirrored field takes
the full view's own text, a brief finding has a full finding's fields in order, and the views are
strict. The every-rule-once check holds a brief tier as it holds a full one: each refusal below is
made from GE's brief Global tier with one thing changed, and refused by the check itself."""

from __future__ import annotations

import copy
import json
from collections.abc import Callable

import pytest
from pydantic import BaseModel, ValidationError

from listinglens.core.errors import InputValidationError
from listinglens.tools.models_brief import (
    FindingBriefView,
    MissingRulesView,
    RuleWordingView,
    StandardBriefView,
    TierBriefView,
)
from listinglens.tools.models_check import CheckStandardsResult
from listinglens.tools.models_rule import FindingView, RuleCitationView
from listinglens.tools.models_tier import StandardView, TierView
from tests.brief_texts import BRIEF_FIELDS, RULE_WORDING, TIER_BRIEF, TIERS
from tests.check_brief_literals import GE_BRIEF, Json

VIEWS: dict[str, type[BaseModel]] = {
    "TierBriefView": TierBriefView,
    "MissingRulesView": MissingRulesView,
    "StandardBriefView": StandardBriefView,
}
MIRRORS: tuple[tuple[type[BaseModel], type[BaseModel]], ...] = (
    (FindingBriefView, FindingView),
    (RuleWordingView, RuleCitationView),
    (StandardBriefView, StandardView),
    (TierBriefView, TierView),
)


def test_the_brief_form_s_own_texts_are_the_approved_ones() -> None:
    assert CheckStandardsResult.model_fields["tiers"].description == TIERS
    assert (TierBriefView.__doc__, RuleWordingView.__doc__) == (TIER_BRIEF, RULE_WORDING)
    for view, fields in BRIEF_FIELDS.items():
        for name, text in fields.items():
            assert VIEWS[view].model_fields[name].description == text, (view, name)
    texts = [
        TIERS,
        TIER_BRIEF,
        RULE_WORDING,
        *(t for f in BRIEF_FIELDS.values() for t in f.values()),
    ]
    assert all(text.isascii() and ";" not in text for text in texts)


def test_every_mirrored_field_takes_the_full_view_s_own_text() -> None:
    for brief, full in MIRRORS:
        own = BRIEF_FIELDS.get(brief.__name__, {})
        for name, field in brief.model_fields.items():
            if name not in own:
                assert field.description == full.model_fields[name].description, (brief, name)
    assert FindingBriefView.__doc__ == FindingView.__doc__
    assert StandardBriefView.__doc__ == StandardView.__doc__


def test_a_brief_finding_has_a_full_finding_s_fields_in_order() -> None:
    assert list(FindingBriefView.model_fields) == list(FindingView.model_fields)
    for name, field in FindingBriefView.model_fields.items():
        if name != "rule_citation":
            assert field.annotation == FindingView.model_fields[name].annotation, name
    assert FindingBriefView.model_fields["rule_citation"].annotation is RuleWordingView
    assert list(RuleWordingView.model_fields) == ["section", "url", "quoted_text"]


def _global() -> Json:
    tiers = GE_BRIEF["tiers"]
    assert isinstance(tiers, list)
    tier = copy.deepcopy(tiers[1])
    assert isinstance(tier, dict)
    return tier


def _validate(tier: Json) -> TierBriefView:
    return TierBriefView.model_validate_json(json.dumps(tier))


def test_the_views_are_strict() -> None:
    assert _validate(_global()).tier.value == "global"
    with pytest.raises(ValidationError):
        _validate({**_global(), "translated_figures": []})
    with pytest.raises(ValidationError):
        TierBriefView.model_validate({**_global(), "common_rule_ids": ["nasdaq-5405-g-bid-price"]})


def _groups(tier: Json) -> list[Json]:
    groups = tier["not_measured"]
    assert isinstance(groups, list)
    return groups


def _rules(item: Json) -> list[str]:
    rules = item["rule_ids"]
    assert isinstance(rules, list)
    return rules


def _left_out(tier: Json) -> None:
    _rules(_groups(tier)[-1]).pop()


def _twice(tier: Json) -> None:
    """Listed twice and referenced twice, so only the duplicate test can refuse it."""
    common = tier["common_rule_ids"]
    assert isinstance(common, list)
    common.append(common[0])
    _rules(_groups(tier)[0]).append(common[0])


def _not_in_tree(tier: Json) -> None:
    _rules(_groups(tier)[0]).append("nasdaq-5405-g-not-a-rule")


def _standard_cut(tier: Json) -> None:
    standards = tier["standards"]
    assert isinstance(standards, list)
    _rules(standards[0]).pop()


def _common_empty(tier: Json) -> None:
    tier["common_rule_ids"] = []


def _no_rules(tier: Json) -> None:
    tier["rules_in_force"] = False
    tier["note"] = "No rule is in force."


def _unexplained(tier: Json) -> None:
    tier["reported_financials"] = "clear"


REFUSALS: dict[str, tuple[Callable[[Json], None], str]] = {
    "a rule left out of its group": (_left_out, "rule_ids"),
    "a rule listed twice": (_twice, "rule_ids"),
    "a group rule not in the tree": (_not_in_tree, "rule_ids"),
    "a standard's rule cut": (_standard_cut, "rule_ids"),
    "the common rules cut": (_common_empty, "rule_ids"),
    "a tier with no rules but rule ids": (_no_rules, "rules_in_force"),
    "an unexplained signal caveat": (_unexplained, "reported_financials_caveat"),
}


@pytest.mark.parametrize("case", list(REFUSALS))
def test_the_every_rule_once_check_refuses_a_brief_tier(case: str) -> None:
    change, field = REFUSALS[case]
    tier = _global()
    change(tier)
    with pytest.raises(InputValidationError) as caught:
        _validate(tier)
    assert caught.value.field == field


def test_an_empty_group_is_refused() -> None:
    tier = _global()
    _groups(tier)[0]["rule_ids"] = []
    with pytest.raises(InputValidationError) as caught:
        _validate(tier)
    assert caught.value.field == "not_measured"
