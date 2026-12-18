from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ValidationError

from listinglens.memo import rules_text
from listinglens.memo.checker_rules import AnyRule, CheckRule, message_of
from listinglens.memo.layouts import Layout, layout_of
from listinglens.memo.narrative import Claim, Narrative
from listinglens.memo.narrative_v2 import NarrativeV2
from listinglens.memo.placeholders import ParsedText, parse_text
from listinglens.memo.view import WriterView
from listinglens.tools.echo import TOOL_CONFIG

# The checker (D67): what a draft must satisfy before it can be a memo. It reads a Narrative the
# model has already validated, and the view the writer was shown, and returns findings. A finding
# names a rule, a section and a claim and carries one fixed message per rule; no finding, message
# or line ever contains any of the draft, so a rejected draft can go back to the writer, and into
# a log, without carrying its text. The one id a finding may carry is a primary fact's, which
# comes from the view and not from the draft. The rules, the sections and the fields are those of
# the draft's own layout (D88): a v1 draft is checked by v1's 24 rules exactly as before, and a v2
# draft by 27, the older-figure rule, the accusation rule and the empty-section rule (D90) beyond
# v1's. A section of a v2 draft that holds facts of its own, of any kind but company, needs a claim,
# since the page leaves out a section with none and the reader would never see what is missing.


class CheckFinding(BaseModel):
    model_config = TOOL_CONFIG

    rule: AnyRule
    section: str | None
    claim_index: int | None
    fact_id: str | None = None  # only for primary_fact_unreferenced, and from the view

    @property
    def message(self) -> str:
        return message_of(self.rule)

    def line(self) -> str:
        """The finding as one fixed line for the writer: where it is, and what is wrong."""
        if self.rule == "primary_fact_unreferenced" and self.fact_id is not None:
            return f"Draft: {self.message} Fact: {self.fact_id}."
        if self.section is not None and self.claim_index is not None:
            return f"Section {self.section}, claim {self.claim_index + 1}: {self.message}"
        if self.section is not None:
            return f"Section {self.section}: {self.message}"
        return f"Draft: {self.message}"


def _is_plain(text: str) -> bool:
    return (
        all(" " <= char <= "~" for char in text)
        and not any(mark in text for mark in "<>`")
        and "http" not in text.lower()
    )


def _belongs(section: str, fact_id: str, kind: str, layout: Layout) -> bool:
    if kind == "count":
        return section in layout.sections_of_count(fact_id.removeprefix("count."))
    return kind in layout.section_kinds[section]


def _holds_facts(section: str, view: WriterView, layout: Layout) -> bool:
    """The view holds a fact that belongs in the section by its own kind. A fact of kind company
    may go in any section, so it never counts."""
    return any(
        kind != "company" and _belongs(section, fact_id, kind, layout)
        for fact_id, kind in view.kinds.items()
    )


def _older_without_period(parsed: ParsedText, view: WriterView) -> bool:
    """A claim places the amount of a figure the writer was shown as older, and not that same
    figure's period."""
    placed = {(placeholder.fact_id, placeholder.field) for placeholder in parsed.placeholders}
    return any(
        field == "amount"
        and view.kinds.get(fact_id) == "figure"
        and "older" in view.carried.get(fact_id, ())
        and (fact_id, "period") not in placed
        for fact_id, field in placed
    )


def _claim_rules(claim: Claim, section: str, view: WriterView, layout: Layout) -> set[AnyRule]:
    fired: set[AnyRule] = set()
    parsed = parse_text(claim.text)
    known = view.kinds
    if any(ref not in known for ref in (*claim.refs, *claim.basis)):
        fired.add("unresolved_reference")
    for placeholder in parsed.placeholders:
        kind = known.get(placeholder.fact_id)
        if kind is None:
            fired.add("unresolved_placeholder")
            continue
        if placeholder.fact_id not in claim.refs:
            fired.add("placeholder_not_in_refs")
        if placeholder.field not in layout.fields.get(kind, ()):
            fired.add("field_not_allowed")
        elif placeholder.field not in view.carried.get(placeholder.fact_id, ()):
            fired.add("field_not_carried")
    if _older_without_period(parsed, view):
        fired.add("older_figure_without_period")
    if parsed.malformed:
        fired.add("malformed_placeholder")
    if rules_text.has_number(parsed.prose):
        fired.add("digit_in_text")
    if rules_text.quantity_words_in(parsed.prose):
        fired.add("quantity_word")
    if not claim.refs:
        fired.add("claim_without_reference")
    if claim.kind == "inference" and not claim.basis:
        fired.add("inference_without_basis")
    if claim.kind == "fact" and claim.basis:
        fired.add("fact_with_basis")
    if rules_text.recommendation_in(parsed.prose):
        fired.add("recommendation_phrase")
    if rules_text.prediction_in(parsed.prose):
        fired.add("prediction_phrase")
    if layout.accusations and rules_text.phrases_in(parsed.prose, layout.accusations):
        fired.add("accusation_phrase")
    if not _is_plain(claim.text):
        fired.add("text_not_plain")
    if any(ref in known and not _belongs(section, ref, known[ref], layout) for ref in claim.refs):
        fired.add("ref_not_for_section")
    return fired


def check_narrative(
    narrative: Narrative | NarrativeV2, view: WriterView
) -> tuple[CheckFinding, ...]:
    """Every finding for a draft under its own layout, claim by claim in reading order and the
    rules of a claim in the layout's order, then the facts no claim references, then (v2 only) the
    sections with facts of their own and no claim. Empty means the draft passes."""
    layout = layout_of(narrative)
    findings: list[CheckFinding] = []
    referenced: set[str] = set()
    for section, index, claim in narrative.claims():
        referenced.update(claim.refs)
        fired = _claim_rules(claim, section, view, layout)
        findings += [
            CheckFinding(rule=rule, section=section, claim_index=index)
            for rule in layout.rules
            if rule in fired
        ]
    for fact_id in view.primary:
        if fact_id not in referenced:
            findings.append(
                CheckFinding(
                    rule="primary_fact_unreferenced",
                    section=layout.primary_section(view.kinds[fact_id], fact_id),
                    claim_index=None,
                    fact_id=fact_id,
                )
            )
    if "section_without_claim" in layout.rules:
        written = {section for section, _, _ in narrative.claims()}
        findings += [
            CheckFinding(rule="section_without_claim", section=section, claim_index=None)
            for section in layout.sections
            if section not in written and _holds_facts(section, view, layout)
        ]
    return tuple(findings)


_PROSE_ERRORS: Final[dict[str, CheckRule]] = {
    "the prose of a claim is too long": "text_too_long",
    "a claim needs prose besides its placeholders": "text_empty",
    "a claim has too many placeholders": "too_many_placeholders",
    "the draft has too many claims": "too_many_claims",
    "the draft is too long": "draft_too_long",
}
_BY_TYPE: Final[dict[tuple[str, str], CheckRule]] = {
    ("string_too_long", "text"): "text_too_long",
    ("string_too_short", "text"): "text_empty",
    ("too_long", "refs"): "too_many_refs",
    ("too_short", "refs"): "claim_without_reference",
    ("too_long", "basis"): "too_many_basis",
    ("too_long", "claims"): "too_many_claims",
    ("string_pattern_mismatch", "refs"): "unresolved_reference",
    ("string_pattern_mismatch", "basis"): "unresolved_reference",
}


def _rule_of(error_type: str, field: str, message: str) -> CheckRule:
    if error_type == "value_error":
        return _PROSE_ERRORS.get(message, "shape")
    return _BY_TYPE.get((error_type, field), "shape")


def findings_from_validation(error: ValidationError, *, layout: Layout) -> tuple[CheckFinding, ...]:
    """The limits and the shape of the model, as findings: where a draft that would not even
    build as its layout's narrative went wrong, by the section and claim of each error and a fixed
    rule. The layout is the caller's, with no default, since a failed draft has no model (D88).
    Nothing of the input (a value, a message of the error) is kept."""
    found: dict[tuple[CheckRule, str | None, int | None], None] = {}
    for item in error.errors():
        loc = item["loc"]
        section = str(loc[0]) if loc and loc[0] in layout.sections else None
        index = loc[2] if len(loc) > 2 and loc[1] == "claims" and isinstance(loc[2], int) else None
        names = [part for part in loc if isinstance(part, str)]
        message = str(item.get("ctx", {}).get("error", ""))
        rule = _rule_of(item["type"], names[-1] if names else "", message)
        found[(rule, section, index)] = None
    ordered = sorted(found, key=lambda key: layout.rules.index(key[0]))
    return tuple(CheckFinding(rule=r, section=s, claim_index=i) for r, s, i in ordered)
