"""The plain text of a rendered v2 memo (D88, commit 5a): v1's form with each section's notes first,
then the sources, then the Quotes section, which lists every quote of the record in the fact set's
flag order under its flag's line, folded and indented four spaces and followed by its document's
address (commit 5c), with the fold line once, directly under the heading, only when a quote was
folded, and no section at all for an empty quote table.
A missed annual report's line says when it was due. ASCII only, LF, one final newline."""

from __future__ import annotations

import hashlib

import pytest

from listinglens.core.errors import RenderRefused
from listinglens.memo.render_fill_v2 import flag_line, render_memo_v2
from listinglens.memo.render_fold import fold
from listinglens.memo.render_text_v2 import flag_words, to_text_v2
from listinglens.memo.statements import EXCHANGE_NOTE
from listinglens.memo.statements_v2 import AI_DISCLOSURE_V2, AUDITOR_NOTE, COMPANY_NOTE
from listinglens.tools.echo import SCOPE_NOTE
from tests import memo_render_v2_copy as copy
from tests.memo_v2_draft import agmh_draft
from tests.record_support_v2 import edited_facts
from tests.render_v2_support import LABELS, agmh_memo, agmh_text, facts_v2, memo_of, text_of

INDENT = "    "
DIGEST = "792740103bf4976cda6e2514b190328a937fa9b5f382ed31fa6d6c369783c059"
FIRST = (
    "exchange deficiency notice, October 13, 2026. Form 6-K, filed October 13, 2026, accession "
    "0001185185-26-004716"
)


def lines_of(text: str) -> list[str]:
    assert text.endswith("\n") and not text.endswith("\n\n")
    return text[:-1].split("\n")


def test_the_text_opens_with_the_two_statements_and_shows_each_sections_notes_first() -> None:
    lines = lines_of(agmh_text())
    assert lines[:7] == [SCOPE_NOTE, "", AI_DISCLOSURE_V2, "", "Company", COMPANY_NOTE, ""]
    red = lines.index("Red flags")
    assert lines[red + 1 : red + 5] == [copy.AGMH_FLAGS_NOTE, "", AUDITOR_NOTE, ""]
    assert lines[red + 5].startswith("Warnings were looked for from November 1, 2023")
    exchange = lines.index("Exchange status")
    assert lines[exchange + 1 : exchange + 3] == [EXCHANGE_NOTE, ""]
    shown = [line for line in lines if line in dict(copy.HEADINGS).values()]
    assert shown == [heading for _, heading in copy.HEADINGS]
    assert copy.V1_VERDICT not in lines


def test_the_quotes_follow_the_sources_with_the_fold_line_once_under_the_heading() -> None:
    lines = lines_of(agmh_text())
    heading = lines.index(copy.QUOTES)
    assert lines.index("Sources") < heading and lines[heading - 1] == ""
    assert lines[heading + 1] == copy.FOLD_LINE
    assert agmh_text().count(copy.FOLD_LINE) == 1
    assert len(lines) - heading - 2 == 3 * 16


def test_each_quote_is_its_flag_line_then_the_folded_quote_in_the_flag_order() -> None:
    memo = agmh_memo()
    assert tuple(entry.flag.fact_id for entry in memo.quotes) == copy.AGMH_QUOTED
    lines = lines_of(agmh_text())
    entries = lines[lines.index(copy.QUOTES) + 2 :]
    assert entries[0] == FIRST
    for place, entry in enumerate(memo.quotes):
        line = entry.flag
        assert entries[3 * place] == flag_words(line, line.kind.text, line.filing)
        assert entries[3 * place + 1] == INDENT + fold(entry.quote)
        assert entries[3 * place + 2] == INDENT + entry.document
    claims = agmh_text()[: agmh_text().index("\nSources\n")]
    assert all(fold(entry.quote)[:40] not in claims for entry in memo.quotes)


def test_the_text_of_the_agmh_draft_is_pinned_by_digest_and_size() -> None:
    text = agmh_text()
    assert (hashlib.sha256(text.encode("ascii")).hexdigest(), len(text)) == (DIGEST, 20_224)
    assert text.count("\n") == 222


def test_no_fold_line_when_no_quote_is_folded() -> None:
    lines = lines_of(text_of("trans_american"))
    heading = lines.index(copy.QUOTES)
    assert copy.FOLD_LINE not in lines and len(lines) - heading - 1 == 3 * 2


@pytest.mark.parametrize("label", ["ge", "credit_suisse", "coinbase"])
def test_an_empty_quote_table_leaves_no_quotes_heading_and_no_fold_line(label: str) -> None:
    assert memo_of(label).quotes == ()
    lines = lines_of(text_of(label))
    assert copy.QUOTES not in lines and copy.FOLD_LINE not in lines
    assert lines[-1].startswith(INDENT + "https://")


@pytest.mark.parametrize(
    ("label", "flag", "words"),
    [
        ("aacg", "exchange deficiency notice, May 14, 2020. ", "(China) -- ATA Creativity Global"),
        ("aixi", "exchange deficiency notice, December 23, 2025. ", "2025 -- Xiao-I Corporation"),
    ],
)
def test_the_dash_in_atas_and_xiao_is_quotes_is_two_hyphens(
    label: str, flag: str, words: str
) -> None:
    lines = lines_of(text_of(label))
    (quote,) = [line for line in lines if words in line]
    assert quote.startswith(INDENT)
    assert lines[lines.index(quote) - 1].startswith(flag + "Form 6-K, filed ")


def test_a_built_character_above_ffff_shows_its_code_after_two_hyphens() -> None:
    text = to_text_v2(render_memo_v2(agmh_draft(), edited_facts()))
    lines = lines_of(text)
    quote = lines[lines.index(FIRST) + 1]
    assert quote.startswith(INDENT) and quote.endswith("--[U+1F600]")
    assert text.isascii()


@pytest.mark.parametrize("label", ["agmh", "credit_suisse"])
def test_the_line_of_a_missed_annual_report_says_when_it_was_due(label: str) -> None:
    facts = facts_v2(label)
    by_id = {fact.id: fact for fact in facts.facts}
    for fact_id, wanted in copy.MISSED_LINES[label].items():
        line = flag_line(by_id[fact_id], facts)
        assert line.due and flag_words(line, line.kind.text, line.filing) == wanted


def test_any_other_flag_has_the_plain_line() -> None:
    entry = agmh_memo().quotes[0]
    assert not entry.flag.due
    assert flag_words(entry.flag, entry.flag.kind.text, entry.flag.filing) == FIRST


@pytest.mark.parametrize("label", LABELS)
def test_every_text_is_ascii_with_lf_endings_and_one_final_newline(label: str) -> None:
    text = text_of(label)
    assert text.isascii() and "\r" not in text and text.endswith("\n")
    assert not text.endswith("\n\n")


def test_the_text_refuses_a_character_it_cannot_write() -> None:
    memo = agmh_memo()
    first = memo.sections[0].model_copy(update={"heading": "Caf" + chr(0xE9)})
    odd = memo.model_copy(update={"sections": (first, *memo.sections[1:])})
    with pytest.raises(RenderRefused):
        to_text_v2(odd)
