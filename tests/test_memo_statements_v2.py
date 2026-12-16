"""The statements of a v2 memo (D88, rulings 9 and 17, commit 4): the fixed list of six in its
order, the four new texts pinned against an independent copy and measured, the auditor note held
equal to the tools' own note, and the flags note a template whose only fields are the window's two
days. v1's three statements are unchanged."""

from __future__ import annotations

import re
from string import Formatter

from listinglens.memo import statements as v1
from listinglens.memo import statements_v2 as s
from listinglens.memo.build import build_fact_set_v2
from listinglens.memo.render_fmt import format_date
from listinglens.memo.values_v2 import FlagWindowValue
from listinglens.tools.echo import SCOPE_NOTE
from listinglens.tools.warnings_text import NOTE_TEXT
from tests.memo_results_v2 import results_v2

SEMICOLON = "\x3b"
AI_COPY = (
    "A program took every figure from the company's SEC filings and measured each against "
    "the Nasdaq rules, read the exchange's own directory, applied fixed rules to the company's "
    "own filings to find its route to market and its warnings, and cited every fact. An AI "
    "model wrote the sentences below from those facts alone, without seeing any filing text. "
    "The program checked every sentence, put in every value, attached every source and placed "
    "every quote. Passages marked Reading are the model's interpretation, not facts."
)
COMPANY_COPY = (
    "These facts are as the SEC's record stood on the day of this memo. A company's "
    "address, place of incorporation or filer category may have been different at an "
    "earlier date, such as when it came to market."
)
FLAGS_COPY = (
    "Fixed rules looked for warnings in the company's own SEC filing record from "
    "{first_day} to {last_day}, and counted any older ones. A flag is a cited filing worth "
    "reading, not a finding of wrongdoing, and finding none does not mean the company is "
    "sound. Flags do not feed the listing standards verdict."
)
AUDITOR_COPY = (
    "The SEC's record shows the facts listed here: a business address in China or Hong "
    "Kong, or foreign-issuer forms with the filer category Non-accelerated filer, a category "
    "that covers smaller companies, newly public ones and companies with no public float. For "
    "such an issuer an auditor change can be a warning sign, worth reading closely for who "
    "ended the engagement and why. This note changes no severity, count or score."
)
AGMH_FLAGS_NOTE = (
    "Fixed rules looked for warnings in the company's own SEC filing record from November 1, "
    "2023 to October 31, 2026, and counted any older ones. A flag is a cited filing worth "
    "reading, not a finding of wrongdoing, and finding none does not mean the company is "
    "sound. Flags do not feed the listing standards verdict."
)


def test_the_list_is_the_six_ids_in_the_ruled_order() -> None:
    assert s.STATEMENT_IDS_V2 == (
        "scope_note_v1",
        "ai_disclosure_v2",
        "exchange_note_v1",
        "company_note_v1",
        "flags_note_v1",
        "auditor_note_v1",
    )
    assert list(s.STATEMENT_TEXTS_V2) == list(s.STATEMENT_IDS_V2)
    assert all(re.fullmatch(r"[a-z]+(_[a-z]+)*_v[0-9]+", i) for i in s.STATEMENT_IDS_V2)


def test_the_four_new_texts_are_pinned_against_an_independent_copy_and_measured() -> None:
    texts = (s.AI_DISCLOSURE_V2, s.COMPANY_NOTE, s.FLAGS_NOTE, s.AUDITOR_NOTE)
    assert texts == (AI_COPY, COMPANY_COPY, FLAGS_COPY, AUDITOR_COPY)
    assert tuple(len(text) for text in texts) == (517, 204, 301, 421)


def test_the_auditor_note_is_the_tools_note_and_the_old_two_are_v1s_own() -> None:
    assert s.AUDITOR_NOTE == NOTE_TEXT
    assert s.STATEMENT_TEXTS_V2["scope_note_v1"] is SCOPE_NOTE
    assert s.STATEMENT_TEXTS_V2["exchange_note_v1"] is v1.EXCHANGE_NOTE


def test_every_v2_text_is_one_plain_ascii_paragraph() -> None:
    for text in s.STATEMENT_TEXTS_V2.values():
        assert text.isascii() and "\n" not in text and text == text.strip()
        assert SEMICOLON not in text and chr(0x2014) not in text
    assert "Passages marked Reading are the model's interpretation, not facts." in AI_COPY


def test_the_flags_note_is_a_template_of_the_windows_two_days() -> None:
    fields = [field for _, field, _, _ in Formatter().parse(s.FLAGS_NOTE) if field is not None]
    assert fields == ["first_day", "last_day"]
    facts = build_fact_set_v2(results_v2("agmh")).facts.facts
    (window,) = [fact.value for fact in facts if isinstance(fact.value, FlagWindowValue)]
    filled = s.FLAGS_NOTE.format(
        first_day=format_date(window.first_day), last_day=format_date(window.last_day)
    )
    assert filled == AGMH_FLAGS_NOTE and len(filled) == 312


def test_v1s_three_statements_are_unchanged() -> None:
    assert v1.STATEMENT_IDS == ("scope_note_v1", "ai_disclosure_v1", "exchange_note_v1")
    assert set(v1.STATEMENT_IDS) - set(s.STATEMENT_IDS_V2) == {"ai_disclosure_v1"}
