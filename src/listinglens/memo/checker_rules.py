from __future__ import annotations

from typing import Final, Literal

# The checker's rule table (D67, D69), moved here from checker.py (D88) so the checker stays under
# the line cap: every rule, the fixed order findings are reported in, and the one fixed message of
# each. No message holds any of a draft.
CheckRule = Literal[
    "unresolved_reference",
    "unresolved_placeholder",
    "placeholder_not_in_refs",
    "field_not_allowed",
    "field_not_carried",
    "malformed_placeholder",
    "digit_in_text",
    "quantity_word",
    "claim_without_reference",
    "inference_without_basis",
    "fact_with_basis",
    "recommendation_phrase",
    "prediction_phrase",
    "text_not_plain",
    "ref_not_for_section",
    "primary_fact_unreferenced",
    "text_too_long",
    "text_empty",
    "too_many_placeholders",
    "too_many_refs",
    "too_many_basis",
    "too_many_claims",
    "draft_too_long",
    "shape",
]
RULE_ORDER: Final[tuple[CheckRule, ...]] = (
    "unresolved_reference",
    "unresolved_placeholder",
    "placeholder_not_in_refs",
    "field_not_allowed",
    "field_not_carried",
    "malformed_placeholder",
    "digit_in_text",
    "quantity_word",
    "claim_without_reference",
    "inference_without_basis",
    "fact_with_basis",
    "recommendation_phrase",
    "prediction_phrase",
    "text_not_plain",
    "ref_not_for_section",
    "primary_fact_unreferenced",
    "text_too_long",
    "text_empty",
    "too_many_placeholders",
    "too_many_refs",
    "too_many_basis",
    "too_many_claims",
    "draft_too_long",
    "shape",
)
MESSAGES: Final[dict[CheckRule, str]] = {
    "unresolved_reference": "A reference or basis id is not the id of a fact you were given.",
    "unresolved_placeholder": "A placeholder names an id that is not a fact you were given.",
    "placeholder_not_in_refs": "A placeholder names a fact the claim does not list in refs.",
    "field_not_allowed": "A placeholder names a field that its kind of fact does not allow.",
    "field_not_carried": "A placeholder names a field that this fact has no value for.",
    "malformed_placeholder": "The text has a brace that is not part of a valid placeholder.",
    "digit_in_text": "A number appears in the text. Use a placeholder for every value.",
    "quantity_word": "A word that states a quantity appears in the text. Use a placeholder.",
    "claim_without_reference": "A claim has no reference. List the facts it is about in refs.",
    "inference_without_basis": "An inference has no basis. List the facts it rests on in basis.",
    "fact_with_basis": "A claim of kind fact has a basis. Only an inference has one.",
    "recommendation_phrase": "The text gives advice or a rating. Describe what the facts show.",
    "prediction_phrase": "The text predicts what will happen to the listing. Do not predict.",
    "text_not_plain": "The text has a character outside plain ASCII, or markup or a web address.",
    "ref_not_for_section": "A claim lists a fact that does not belong in its section.",
    "primary_fact_unreferenced": "A primary fact is not referenced by any claim.",
    "text_too_long": "The text of a claim is too long.",
    "text_empty": "The text of a claim has no prose of its own.",
    "too_many_placeholders": "A claim has too many placeholders.",
    "too_many_refs": "A claim lists too many references.",
    "too_many_basis": "A claim lists too many basis ids.",
    "too_many_claims": "A section or the draft has too many claims.",
    "draft_too_long": "The draft is too long.",
    "shape": "The draft does not have the required shape.",
}

# The three rules of a v2 draft (D88, D90), apart from v1's so that v1's table, order and messages
# stay exactly as they are: the older-figure rule reads with the placeholder rules (ruling 1 of
# commit 4), the accusation rule follows the prediction rule (ruling 9), and the empty-section rule
# follows the primary-fact rule (D90). A v1 layout never has any of them.
CheckRuleV2 = Literal["older_figure_without_period", "accusation_phrase", "section_without_claim"]
AnyRule = CheckRule | CheckRuleV2
RULE_ORDER_V2: Final[tuple[AnyRule, ...]] = (
    "unresolved_reference",
    "unresolved_placeholder",
    "placeholder_not_in_refs",
    "field_not_allowed",
    "field_not_carried",
    "older_figure_without_period",
    "malformed_placeholder",
    "digit_in_text",
    "quantity_word",
    "claim_without_reference",
    "inference_without_basis",
    "fact_with_basis",
    "recommendation_phrase",
    "prediction_phrase",
    "accusation_phrase",
    "text_not_plain",
    "ref_not_for_section",
    "primary_fact_unreferenced",
    "section_without_claim",
    "text_too_long",
    "text_empty",
    "too_many_placeholders",
    "too_many_refs",
    "too_many_basis",
    "too_many_claims",
    "draft_too_long",
    "shape",
)
MESSAGES_V2: Final[dict[CheckRuleV2, str]] = {
    "older_figure_without_period": (
        "A claim places an older figure's amount without its period. Place its period too."
    ),
    "accusation_phrase": (
        "The text accuses someone of wrongdoing. Describe what the filings report."
    ),
    "section_without_claim": (
        "A section has facts of its own but no claim. Write at least one claim in it."
    ),
}


def message_of(rule: AnyRule) -> str:
    """The one fixed message of a rule of either table."""
    if (
        rule == "older_figure_without_period"
        or rule == "accusation_phrase"
        or rule == "section_without_claim"
    ):
        return MESSAGES_V2[rule]
    return MESSAGES[rule]
