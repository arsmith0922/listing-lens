from __future__ import annotations

from listinglens.margin.states import NotEvaluableKind
from listinglens.standards.quantities import InputKind
from listinglens.tools.models_brief import (
    FindingBriefView,
    MissingRulesView,
    RuleWordingView,
    StandardBriefView,
    TierBriefView,
)
from listinglens.tools.models_rule import FindingView, NotMeasuredView
from listinglens.tools.models_tier import RequirementView, TierView

# A full tier to its brief form (D85): a rearrangement of the full view, never the engine, so the
# two can never disagree. Each finding is copied field by field, with its rule cited by section,
# URL and wording; each standard keeps its value and signal and lists its rules in tree order;
# the rules not measured are grouped by what each is missing, the groups in the order of their
# first rule and each group's rules in rule order.

GroupKey = tuple[NotEvaluableKind, str, tuple[InputKind, ...]]


def _rules(requirements: tuple[RequirementView, ...]) -> tuple[str, ...]:
    return tuple(rule for item in requirements for b in item.branches for rule in b.rule_ids)


def _finding(view: FindingView) -> FindingBriefView:
    cited = view.rule_citation
    return FindingBriefView(
        rule_id=view.rule_id,
        rule_section=view.rule_section,
        standard_id=view.standard_id,
        standard_name=view.standard_name,
        requirement=view.requirement,
        branch=view.branch,
        measures_kind=view.measures_kind,
        measures=view.measures,
        measured=view.measured,
        unit=view.unit,
        threshold=view.threshold,
        comparison=view.comparison,
        window=view.window,
        state=view.state,
        headroom=view.headroom,
        headroom_ratio=view.headroom_ratio,
        cushion_ratio=view.cushion_ratio,
        figure_citation=view.figure_citation,
        rule_citation=RuleWordingView(
            section=cited.section, url=cited.url, quoted_text=cited.quoted_text
        ),
        rule_verified=view.rule_verified,
        translations=view.translations,
    )


def _groups(missing: tuple[NotMeasuredView, ...]) -> tuple[MissingRulesView, ...]:
    groups: dict[GroupKey, list[str]] = {}
    for item in missing:
        key = (item.primary, item.measures, item.missing_inputs)
        groups.setdefault(key, []).append(item.rule_id)
    return tuple(
        MissingRulesView(
            primary=primary, measures=measures, missing_inputs=inputs, rule_ids=tuple(rules)
        )
        for (primary, measures, inputs), rules in groups.items()
    )


def brief_of(view: TierView) -> TierBriefView:
    """The brief form of a full tier."""
    return TierBriefView(
        tier=view.tier,
        selected_by_tickers=view.selected_by_tickers,
        rules_in_force=view.rules_in_force,
        note=view.note,
        reported_financials=view.reported_financials,
        reported_financials_caveat=view.reported_financials_caveat,
        findings=tuple(_finding(item) for item in view.findings),
        common_rule_ids=_rules(view.common),
        standards=tuple(
            StandardBriefView(
                standard_id=standard.standard_id,
                name=standard.name,
                value=standard.value,
                thin=standard.thin,
                reported_financials=standard.reported_financials,
                rule_ids=_rules(standard.requirements),
            )
            for standard in view.standards
        ),
        not_measured=_groups(view.not_measured),
        verdict=view.verdict,
    )
