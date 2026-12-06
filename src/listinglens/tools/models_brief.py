from __future__ import annotations

from typing import Final

from pydantic import BaseModel, Field, model_validator

from listinglens.core.errors import InputValidationError
from listinglens.margin.kleene import Truth
from listinglens.margin.states import MeasuredState, NotEvaluableKind
from listinglens.margin.verdicts import FinancialSignal
from listinglens.standards.enums import Comparison, ThresholdUnit, Tier
from listinglens.standards.quantities import InputKind
from listinglens.tools.echo import TOOL_CONFIG
from listinglens.tools.models_financials import XbrlCitationView
from listinglens.tools.models_rule import (
    FindingView,
    MeasuresKind,
    RuleCitationView,
    TranslationView,
    WindowView,
)
from listinglens.tools.models_tier import (
    FinancialCaveatView,
    StandardView,
    TierView,
    VerdictView,
    check_tier,
)
from listinglens.tools.numbers import DecimalStr

# check_standards' brief tier (D85), given when no tier is named for an initial listing and
# full_detail is false, so the three tiers fit what a client shows inline. Each finding keeps its
# figure, threshold, margin, state, figure citation, translations and the rule's wording; each
# standard keeps its value and signal and lists its rules; each rule not measured is listed once,
# grouped by what it is missing. A field that mirrors a full view takes that view's own text, read
# from its model_fields, never a copy; the texts below are the brief form's own (approved).
WORDING: Final = (
    "Where the rule's text can be checked, and its wording. Name the tier for the date it was read "
    "and the SEC release."
)
TIER_BRIEF: Final = (
    "One tier in brief: each finding with its figure and citations, each standard's value and "
    "rules, and each rule not measured by what it is missing. Every rule is listed exactly once, "
    "in findings or not_measured. Name the tier for the full detail."
)
FINDINGS: Final = (
    "Every rule that was measured, with its figure, threshold, figure citation and translations, "
    "and its rule cited by section, link and wording: breached first, then at_risk, then clear, in "
    "rule order within each."
)
COMMON_RULE_IDS: Final = (
    "The rules of the requirements of the whole tier, each in findings or not_measured."
)
STANDARDS: Final = "Each standard's value, signal and rules."
NOT_MEASURED: Final = (
    "The rules that could not be measured, grouped by what each is missing, in rule order."
)
PRIMARY: Final = (
    "Why, by the first reason: concept_absent, input_required, window_mismatch or stale_figure."
)
MEASURES: Final = "The concept, input or derived quantity these rules test."
MISSING_INPUTS: Final = "The inputs ListingLens does not have that these rules need."
GROUP_RULE_IDS: Final = "The rules in this group, in rule order."
STANDARD_RULE_IDS: Final = "The rules of this standard, each in findings or not_measured."


def _text(view: type[BaseModel], name: str) -> str | None:
    """The full view's own text for a field its brief view mirrors."""
    return view.model_fields[name].description


def _f(name: str) -> str | None:
    return _text(FindingView, name)


class RuleWordingView(BaseModel):
    __doc__ = WORDING

    model_config = TOOL_CONFIG

    section: str = Field(description=_text(RuleCitationView, "section"))
    url: str = Field(description=_text(RuleCitationView, "url"))
    quoted_text: str = Field(description=_text(RuleCitationView, "quoted_text"))


class FindingBriefView(BaseModel):
    __doc__ = FindingView.__doc__

    model_config = TOOL_CONFIG

    rule_id: str = Field(description=_f("rule_id"))
    rule_section: str = Field(description=_f("rule_section"))
    standard_id: str | None = Field(description=_f("standard_id"))
    standard_name: str | None = Field(description=_f("standard_name"))
    requirement: str = Field(description=_f("requirement"))
    branch: str = Field(description=_f("branch"))
    measures_kind: MeasuresKind = Field(description=_f("measures_kind"))
    measures: str = Field(description=_f("measures"))
    measured: DecimalStr = Field(description=_f("measured"))
    unit: ThresholdUnit = Field(description=_f("unit"))
    threshold: DecimalStr = Field(description=_f("threshold"))
    comparison: Comparison = Field(description=_f("comparison"))
    window: WindowView = Field(description=_f("window"))
    state: MeasuredState = Field(description=_f("state"))
    headroom: DecimalStr = Field(description=_f("headroom"))
    headroom_ratio: DecimalStr | None = Field(description=_f("headroom_ratio"))
    cushion_ratio: DecimalStr = Field(description=_f("cushion_ratio"))
    figure_citation: XbrlCitationView | None = Field(description=_f("figure_citation"))
    rule_citation: RuleWordingView = Field(description=_f("rule_citation"))
    rule_verified: bool = Field(description=_f("rule_verified"))
    translations: tuple[TranslationView, ...] = Field(description=_f("translations"))


class MissingRulesView(BaseModel):
    model_config = TOOL_CONFIG

    primary: NotEvaluableKind = Field(description=PRIMARY)
    measures: str = Field(description=MEASURES)
    missing_inputs: tuple[InputKind, ...] = Field(description=MISSING_INPUTS)
    rule_ids: tuple[str, ...] = Field(description=GROUP_RULE_IDS)

    @model_validator(mode="after")
    def _not_empty(self) -> MissingRulesView:
        if not self.rule_ids:
            raise InputValidationError(field="not_measured", value="a group with no rule")
        return self


class StandardBriefView(BaseModel):
    __doc__ = StandardView.__doc__

    model_config = TOOL_CONFIG

    standard_id: str = Field(description=_text(StandardView, "standard_id"))
    name: str = Field(description=_text(StandardView, "name"))
    value: Truth = Field(description=_text(StandardView, "value"))
    thin: bool = Field(description=_text(StandardView, "thin"))
    reported_financials: FinancialSignal = Field(
        description=_text(StandardView, "reported_financials")
    )
    rule_ids: tuple[str, ...] = Field(description=STANDARD_RULE_IDS)


def _t(name: str) -> str | None:
    return _text(TierView, name)


class TierBriefView(BaseModel):
    __doc__ = TIER_BRIEF

    model_config = TOOL_CONFIG

    tier: Tier = Field(description=_t("tier"))
    selected_by_tickers: tuple[str, ...] = Field(description=_t("selected_by_tickers"))
    rules_in_force: bool = Field(description=_t("rules_in_force"))
    note: str | None = Field(description=_t("note"))
    reported_financials: FinancialSignal = Field(description=_t("reported_financials"))
    reported_financials_caveat: FinancialCaveatView = Field(
        description=_t("reported_financials_caveat")
    )
    findings: tuple[FindingBriefView, ...] = Field(description=FINDINGS)
    common_rule_ids: tuple[str, ...] = Field(description=COMMON_RULE_IDS)
    standards: tuple[StandardBriefView, ...] = Field(description=STANDARDS)
    not_measured: tuple[MissingRulesView, ...] = Field(description=NOT_MEASURED)
    verdict: VerdictView = Field(description=_t("verdict"))

    @model_validator(mode="after")
    def _every_rule_once(self) -> TierBriefView:
        referenced = [*self.common_rule_ids]
        referenced += [rule for standard in self.standards for rule in standard.rule_ids]
        listed = [finding.rule_id for finding in self.findings]
        listed += [rule for group in self.not_measured for rule in group.rule_ids]
        check_tier(
            referenced,
            listed,
            rules_in_force=self.rules_in_force,
            note=self.note,
            signal=self.reported_financials,
            caveat=self.reported_financials_caveat,
        )
        return self
