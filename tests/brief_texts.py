"""The approved texts of check_standards' brief tier (D85), typed here a second time from the
rulings, so a changed word in the source fails the comparison. They are deliberately not imported
from the code under test. Every other field of the brief views takes its text from the full view it
mirrors, which tests/test_tools_brief_views.py checks against that view's model_fields."""

from __future__ import annotations

TIERS = (
    "One view per tier assessed: in full, or in brief when no tier is named for an initial "
    "listing and full_detail is false."
)
TIER_BRIEF = (
    "One tier in brief: each finding with its figure and citations, each standard's value and "
    "rules, and each rule not measured by what it is missing. Every rule is listed exactly once, "
    "in findings or not_measured. Name the tier for the full detail."
)
RULE_WORDING = (
    "Where the rule's text can be checked, and its wording. Name the tier for the date it was "
    "read and the SEC release."
)
BRIEF_FIELDS = {
    "TierBriefView": {
        "findings": (
            "Every rule that was measured, with its figure, threshold, figure citation and "
            "translations, and its rule cited by section, link and wording: breached first, then "
            "at_risk, then clear, in rule order within each."
        ),
        "common_rule_ids": (
            "The rules of the requirements of the whole tier, each in findings or not_measured."
        ),
        "standards": "Each standard's value, signal and rules.",
        "not_measured": (
            "The rules that could not be measured, grouped by what each is missing, in rule order."
        ),
    },
    "MissingRulesView": {
        "primary": (
            "Why, by the first reason: concept_absent, input_required, window_mismatch or "
            "stale_figure."
        ),
        "measures": "The concept, input or derived quantity these rules test.",
        "missing_inputs": "The inputs ListingLens does not have that these rules need.",
        "rule_ids": "The rules in this group, in rule order.",
    },
    "StandardBriefView": {
        "rule_ids": "The rules of this standard, each in findings or not_measured.",
    },
}
