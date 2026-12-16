"""The writer's v2 prompt and user turn (D88, ruling 9, commit 4): the system text pinned word for
word against an independent copy and measured paragraph by paragraph, its form, and every table it
states (the fields, the sections, the section table, the limits) held to the v2 layout. The v1
prompt and user turn are unchanged. Nothing here calls a model."""

from __future__ import annotations

import re

from listinglens.memo import narrative as n
from listinglens.memo import rules_text as rt
from listinglens.memo.build import build_fact_set_v2
from listinglens.memo.layouts import V2
from listinglens.memo.narrative_v2 import SECTION_KINDS_V2, SECTIONS_V2, sections_of_count_v2
from listinglens.memo.placeholders import FIELDS, FIELDS_V2
from listinglens.memo.prompt import SYSTEM_PROMPT, user_turn
from listinglens.memo.prompt_v2 import SYSTEM_PROMPT_V2, user_turn_v2
from listinglens.memo.rules_accusation import ACCUSATION_PHRASES
from listinglens.memo.values_v2 import (
    AuditorNoteValue,
    BusinessAddressValue,
    DeadlinesValue,
    FilerCategoryValue,
    FilerFormsValue,
    FlagValue,
    FlagWindowValue,
    IncorporationValue,
    LookupValue,
    RouteQuestionValue,
    RouteValue,
    SearchValue,
)
from listinglens.memo.view import WriterView
from tests.memo_prompt_text import EXPECTED_PARAGRAPHS
from tests.memo_prompt_text_v2 import (
    EXPECTED_LENGTHS_V2,
    EXPECTED_PARAGRAPHS_V2,
    EXPECTED_PROMPT_V2,
)
from tests.memo_results_v2 import COMPANIES, results_v2
from tests.memo_v2_draft import agmh_view

PARAGRAPHS = SYSTEM_PROMPT_V2.split("\n\n")
SEMICOLON = "\x3b"
FORM_SENTENCE = (
    "Name a form of filing only through a form_type placeholder, never in your own words."
)
OLDER_SENTENCE = (
    "A figure marked older is from before the latest fiscal year, so a claim that places its "
    "amount places its period too."
)
V2_VALUES = (
    IncorporationValue,
    BusinessAddressValue,
    FilerFormsValue,
    FilerCategoryValue,
    RouteValue,
    RouteQuestionValue,
    LookupValue,
    FlagWindowValue,
    FlagValue,
    DeadlinesValue,
    SearchValue,
    AuditorNoteValue,
)


def paragraph(start: str) -> str:
    (found,) = [p for p in PARAGRAPHS if p.startswith(start)]
    return found


def test_the_v2_prompt_is_the_approved_text_word_for_word() -> None:
    assert SYSTEM_PROMPT_V2 == EXPECTED_PROMPT_V2
    assert tuple(PARAGRAPHS) == EXPECTED_PARAGRAPHS_V2


def test_each_paragraph_and_the_whole_have_the_measured_lengths() -> None:
    assert tuple(len(p) for p in PARAGRAPHS) == EXPECTED_LENGTHS_V2
    assert len(PARAGRAPHS[5]) == 1_545 and len(SYSTEM_PROMPT_V2) == 8_267
    assert len(OLDER_SENTENCE) == 117


def test_the_v2_prompt_has_the_form_it_was_approved_in() -> None:
    assert SYSTEM_PROMPT_V2.isascii() and "\r" not in SYSTEM_PROMPT_V2
    assert "\t" not in SYSTEM_PROMPT_V2 and SEMICOLON not in SYSTEM_PROMPT_V2
    assert chr(0x2014) not in SYSTEM_PROMPT_V2 and chr(0x2013) not in SYSTEM_PROMPT_V2
    assert all("\n" not in text and text == text.strip() for text in PARAGRAPHS)
    assert [p.split(".")[0] for p in PARAGRAPHS][1:] == [
        "THE FACTS",
        "WHAT YOU RETURN",
        "WHICH FACTS GO WHERE",
        "NO NUMBERS IN YOUR TEXT",
        "Fields: company: text",
        "NO ADVICE, NO PREDICTION AND NO ACCUSATION",
        "LIMITS",
        "STYLE",
        "SECTIONS",
    ]
    digits = re.findall(r"\S*\d\S*", SYSTEM_PROMPT_V2)
    assert digits == ["400", "12", "30", "30", "30", "100", "24,000"]


def test_v1s_limits_and_style_are_kept_and_the_older_sentence_follows_the_form_sentence() -> None:
    assert PARAGRAPHS[7:9] == list(EXPECTED_PARAGRAPHS[7:9])
    assert PARAGRAPHS[4] == EXPECTED_PARAGRAPHS[4].replace(
        "a name, a ticker", "a name, a place, a ticker"
    )
    assert FORM_SENTENCE + " " + OLDER_SENTENCE in PARAGRAPHS[5]


def test_the_fields_the_v2_prompt_lists_are_the_v2_placeholder_allowlist() -> None:
    """Ruling 16: each kind's list is exactly the fields a placeholder may name, in order."""
    listing = (
        paragraph("Fields: ").removeprefix("Fields: ").split(" Facts of kind financial_caveat")
    )
    found: dict[str, tuple[str, ...]] = {}
    for part in listing[0].rstrip(".").split(". "):
        kind, fields = part.split(": ")
        found[kind] = tuple(fields.split(", "))
    assert found == FIELDS_V2 and list(found) == list(FIELDS_V2)
    assert FIELDS_V2 is V2.fields


def test_each_v2_field_is_a_field_of_its_value_and_v1s_kinds_keep_v1s_fields() -> None:
    for model in V2_VALUES:
        kind = model.model_fields["type"].default
        assert set(FIELDS_V2[kind]) <= set(model.model_fields) - {"type"}, kind
    kept = {kind: fields for kind, fields in FIELDS_V2.items() if kind in FIELDS}
    assert kept == {**FIELDS, "count": (*FIELDS["count"], "flag")}
    assert len(FIELDS_V2) == len(FIELDS) + 12


def test_the_sections_the_v2_prompt_names_are_the_layouts_in_order() -> None:
    found = re.search(r"with the sections ([a-z_, ]+), in that order\.", paragraph("WHAT YOU"))
    assert found is not None
    assert tuple(re.split(r", | and ", found.group(1))) == SECTIONS_V2


def test_the_section_table_of_the_v2_prompt_is_the_one_the_checker_enforces() -> None:
    text = paragraph("WHICH FACTS GO WHERE. ").split(" belong to its section. ", 1)[1]
    text = text.split(" Facts of kind company may go in any section")[0]
    kinds: dict[str, set[str]] = {}
    counts: dict[str, str] = {}
    for piece in re.split(r"(?<=\.) (?=[a-z_]+: facts of kind)", text):
        name, rest = piece.split(": facts of kind ", 1)
        kind_part, _, counts[name] = rest.rstrip(".").partition(", and the counts ")
        kind_part = kind_part.partition(", the count ")[0]
        kinds[name] = set(re.split(r", | and ", kind_part))
    assert tuple(kinds) == SECTIONS_V2
    assert {name: found | {"company"} for name, found in kinds.items()} == {
        name: set(found) for name, found in SECTION_KINDS_V2.items()
    }
    assert counts["company"] == "" == counts["route"]
    assert counts["red_flags"] == "whose ids begin with count.flags or count.context"


def test_every_count_of_the_nine_v2_sets_goes_where_the_v2_prompt_says() -> None:
    for label in COMPANIES:
        for item in build_fact_set_v2(results_v2(label)).facts.facts:
            if item.kind != "count":
                continue
            name = item.id.removeprefix("count.")
            sections = sections_of_count_v2(name)
            assert sections, item.id
            if name.startswith(("flags.", "context.")):
                assert sections == ("red_flags",), item.id
            else:
                assert sections == n.sections_of_count(name), item.id


def test_the_v2_user_turn_is_the_facts_then_the_primary_block_then_the_instruction() -> None:
    rows = '{"id":"a","kind":"count","value":{}}\n{"id":"b"}'
    view = WriterView(text=rows, kinds={}, primary=("a", "b"), carried={})
    assert user_turn_v2(view) == (
        "FACTS\n" + rows + "\nEND OF FACTS\nPRIMARY FACTS\na\nb\nEND OF PRIMARY FACTS\n"
        "Write the narrative."
    )
    lines = user_turn_v2(agmh_view()).split("\n")
    rows_count = len(agmh_view().text.split("\n"))
    assert lines[rows_count + 1 : rows_count + 3] == ["END OF FACTS", "PRIMARY FACTS"]
    assert tuple(lines[rows_count + 3 : -2]) == agmh_view().primary
    assert len(agmh_view().primary) == 23
    assert lines[-2:] == ["END OF PRIMARY FACTS", "Write the narrative."]
    assert len(user_turn_v2(agmh_view())) == 26_749


def test_the_v1_prompt_and_user_turn_are_unchanged() -> None:
    assert "\n\n".join(EXPECTED_PARAGRAPHS) == SYSTEM_PROMPT and len(SYSTEM_PROMPT) == 6_063
    assert "PRIMARY FACTS" not in user_turn(agmh_view())


def test_the_prose_the_v2_prompt_asks_for_passes_the_v2_text_rules() -> None:
    examples = re.findall(r'"([^"]+)"', paragraph("WHAT YOU RETURN. "))
    assert examples == ["this may suggest", "a possible reading is"]
    for text in (paragraph("SECTIONS. "), *examples, paragraph("STYLE. ")):
        assert not rt.has_number(text) and rt.quantity_words_in(text) == ()
        assert rt.recommendation_in(text) == () and rt.prediction_in(text) == ()
        assert rt.phrases_in(text, ACCUSATION_PHRASES) == ()


def test_every_word_the_v2_prompt_forbids_is_one_the_accusation_rule_catches() -> None:
    sentence = re.search(r"words such as ([a-z, ]+) or ([a-z]+)\. A flag", paragraph("NO ADVICE"))
    assert sentence is not None
    forbidden = [*sentence.group(1).split(", "), sentence.group(2)]
    assert forbidden == ["fraud", "misconduct", "scam"]
    for word in (*forbidden, "wrongdoing"):
        assert rt.phrases_in(f"It was {word}.", ACCUSATION_PHRASES) == (word,)
