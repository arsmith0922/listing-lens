"""The rendered v2 memo (D88, commit 5a): the ten sections in order under their approved headings,
each section's notes before its claims (the flags note filled with the window's dates in words,
the auditor note exactly when its fact exists), the header's two statements, the checker run
first, the writer's prose copied byte for byte (D92's two rules changing nothing in the hand-built
draft), and the sources numbered and described by v1's own code with the three approved words for
the v2 company citations, which no v1 fact cites."""

from __future__ import annotations

import pytest

from listinglens.core.errors import RenderRefused
from listinglens.memo.citations import SecRecordCite
from listinglens.memo.narrative import Claim
from listinglens.memo.narrative_v2 import SECTIONS_V2
from listinglens.memo.placeholders import PLACEHOLDER
from listinglens.memo.render_fill_v2 import render_memo_v2
from listinglens.memo.render_model import HEADINGS
from listinglens.memo.render_sources import SUBMISSION_FIELD_WORDS, number_citations
from listinglens.memo.render_words_v2 import (
    EMPTY_LIST,
    FLAG_LINE,
    FOLD_LINE,
    HEADINGS_V2,
    MISSED_LINE,
    QUOTES_HEADING,
)
from listinglens.memo.statements import EXCHANGE_NOTE
from listinglens.memo.statements_v2 import AI_DISCLOSURE_V2, AUDITOR_NOTE, COMPANY_NOTE
from listinglens.tools.echo import SCOPE_NOTE
from tests import memo_render_v2_copy as copy
from tests.memo_v2_draft import agmh_draft, agmh_sections, narrative_v2_of
from tests.record_support_v2 import agmh_built
from tests.render_support import every_fact_set
from tests.render_v2_support import LABELS, agmh_memo, facts_v2, memo_of

NOTED = {"agmh", "aacg", "aixi", "luckin", "lotus"}  # the sets that hold flags.auditor_note


def test_the_ten_sections_come_in_order_under_their_approved_headings() -> None:
    memo = agmh_memo()
    assert tuple((s.name, s.heading) for s in memo.sections) == copy.HEADINGS
    assert tuple(s.name for s in memo.sections) == SECTIONS_V2
    assert {name: HEADINGS_V2[name] for name in SECTIONS_V2} == dict(copy.HEADINGS)
    assert HEADINGS["verdict"] == copy.V1_VERDICT


def test_the_new_words_are_the_approved_ones_to_the_character() -> None:
    assert (QUOTES_HEADING, EMPTY_LIST) == (copy.QUOTES, copy.NONE)
    assert FOLD_LINE == copy.FOLD_LINE and len(FOLD_LINE) == 113
    assert FLAG_LINE == copy.FLAG_LINE and len(FLAG_LINE) == 30
    assert MISSED_LINE == copy.MISSED_LINE and len(MISSED_LINE) == 83
    words = {field: SUBMISSION_FIELD_WORDS[field] for field in copy.SOURCE_WORDS}
    assert words == copy.SOURCE_WORDS


def test_each_section_shows_its_notes_first_the_flags_note_then_the_auditor_note() -> None:
    notes = {s.name: tuple(n.id for n in s.notes) for s in agmh_memo().sections}
    assert notes == {
        "company": ("company_note_v1",),
        "route": (),
        "red_flags": ("flags_note_v1", "auditor_note_v1"),
        "reported_financials": (),
        "findings": (),
        "standards": (),
        "not_measured": (),
        "exchange_status": ("exchange_note_v1",),
        "filings": (),
        "verdict": (),
    }
    texts = {n.id: n.text for s in agmh_memo().sections for n in s.notes}
    assert texts["company_note_v1"] == COMPANY_NOTE
    assert texts["auditor_note_v1"] == AUDITOR_NOTE
    assert texts["exchange_note_v1"] == EXCHANGE_NOTE


def test_the_flags_note_is_filled_with_the_windows_dates_in_words() -> None:
    (red,) = [s for s in agmh_memo().sections if s.name == "red_flags"]
    assert red.notes[0].text == copy.AGMH_FLAGS_NOTE
    assert len(copy.AGMH_FLAGS_NOTE) == 312


@pytest.mark.parametrize("label", LABELS)
def test_the_auditor_note_shows_exactly_when_its_fact_exists(label: str) -> None:
    held = any(fact.kind == "auditor_note" for fact in facts_v2(label).facts)
    assert held == (label in NOTED)
    (red,) = [s for s in memo_of(label).sections if s.name == "red_flags"]
    wanted = ("flags_note_v1", "auditor_note_v1") if held else ("flags_note_v1",)
    assert tuple(note.id for note in red.notes) == wanted


def test_the_header_holds_the_scope_note_and_the_v2_disclosure() -> None:
    memo = agmh_memo()
    assert (memo.scope_note.id, memo.scope_note.text) == ("scope_note_v1", SCOPE_NOTE)
    assert (memo.ai_disclosure.id, memo.ai_disclosure.text) == (
        "ai_disclosure_v2",
        AI_DISCLOSURE_V2,
    )


def test_the_checker_runs_first_under_the_v2_layout() -> None:
    sections = agmh_sections()
    sections["company"][0] = Claim(
        kind="fact", text="The filings describe fraud.", refs=("issuer.incorporation",), basis=()
    )
    with pytest.raises(RenderRefused, match="accusation_phrase"):
        render_memo_v2(narrative_v2_of(sections), agmh_built().facts)


def test_the_writers_prose_is_copied_byte_for_byte() -> None:
    rendered = [claim for section in agmh_memo().sections for claim in section.claims]
    written = [claim for _, _, claim in agmh_draft().claims()]
    assert len(rendered) == len(written) == 26
    for claim, draft in zip(rendered, written, strict=True):
        prose = "".join(segment.text for segment in claim.segments if segment.kind == "text")
        assert prose == PLACEHOLDER.sub("", draft.text)
        assert claim.kind == draft.kind


def test_the_sources_are_numbered_and_described_by_v1s_code() -> None:
    memo = agmh_memo()
    facts = {fact.id: fact for fact in agmh_built().facts.facts}
    numbers, per_claim = number_citations(agmh_draft(), facts)
    assert [source.number for source in memo.sources] == list(range(1, 53))
    assert len(numbers) == 52
    claims = [(s.name, i, c) for s in memo.sections for i, c in enumerate(s.claims)]
    assert all(claim.sources == per_claim[(name, i)] for name, i, claim in claims)
    head = "SEC submissions record for CIK 0001705402, "
    labels = [source.label for source in memo.sources[:5]]
    assert labels[0] == head + "state of incorporation"
    assert labels[1] == head + "business address"
    assert labels[4] == head + "filer category"


def test_no_v1_fact_cites_the_three_fields_the_new_words_describe() -> None:
    for _, _, fact_set in every_fact_set():
        cited = {
            cite.field
            for cite in fact_set.citations.values()
            if isinstance(cite, SecRecordCite) and cite.field in copy.SOURCE_WORDS
        }
        assert cited == set()
