"""D92's two typographic rules for a v2 claim, set when it is rendered (render_typeset_v2): the
article directly before a value, read as a careful reader says the value, and the writer's two
quotation marks dropped around a value the renderer quotes itself. The article is held to an oracle
typed here by hand: the 35 SEC forms of the kickoff, the other form types of the eleven drafts' fact
sets, the other values that stand after "a" or "an" in runs 3 and 4 (tests/test_memo_typeset_runs.py
holds the oracle to cover both), and the rule's edges. v1 never reaches the rules."""

from __future__ import annotations

import ast
from pathlib import Path

from listinglens.memo.render_model import Segment, Term, Text, Value
from listinglens.memo.render_rules_v2 import render_value_v2
from listinglens.memo.render_typeset_v2 import QUOTED, article_for, typeset
from listinglens.workflow.record import MemoRecord
from listinglens.workflow.save import memo_files

SRC = Path(__file__).resolve().parents[1] / "src" / "listinglens"
LIVE = Path(__file__).parent / "fixtures" / "memos" / "agmh-live-1" / "record.json"
KICKOFF = {
    **dict.fromkeys(("8-K", "11-K", "18-K", "S-1", "S-4", "S-8", "F-1", "F-4", "N-2"), "an"),
    **dict.fromkeys(("SD", "ARS", "NT 10-K", "NT 10-Q", "SC 13D", "SC 13G", "EFFECT"), "an"),
    "UPLOAD": "an",
    **dict.fromkeys(("10-K", "10-Q", "20-F", "40-F", "6-K", "1-A", "3", "4", "5", "144"), "a"),
    **dict.fromkeys(("424B4", "SCHEDULE 13D", "SCHEDULE 13D/A", "DEF 14A", "PRE 14A"), "a"),
    **dict.fromkeys(("POS AM", "CORRESP", "25-NSE"), "a"),
}
FACT_SET_FORMS = {
    **dict.fromkeys(("F-6 POS", "IRANNOTICE", "N-PX", "NT 20-F"), "an"),
    **dict.fromkeys(("10-Q/A", "13F-HR", "144/A", "20-F/A", "3/A", "424B2", "424B5", "D"), "a"),
    **dict.fromkeys(("SCHEDULE 13G", "SCHEDULE 13G/A"), "a"),
}
AFTER_AN_ARTICLE = {
    "exchange delisting step": "an",
    **dict.fromkeys(("traditional IPO", "foreign issuer forms", "domestic forms"), "a"),
    **dict.fromkeys(("missed annual report", "non reliance", "window mismatch"), "a"),
    **dict.fromkeys(("direct listing", "de-SPAC merger"), "a"),
}
EDGES = {
    **dict.fromkeys(("8", "11", "18", "80", "11,000", "18,500", "8.01"), "an"),
    **dict.fromkeys(("184", "1,100", "110,000,000", "1,805,926,955", "2.04"), "a"),
    **dict.fromkeys(("OTC", "NY", "E9", "H", "SC TO-T", "unavailable", "upstream error"), "an"),
    **dict.fromkeys(("USD", "TX", "D8", "unit unavailable", "United Kingdom", "Hong Kong"), "a"),
    "August": "an",
    "LKNCY": "an",  # five capitals with no vowel after the first: spelled
    # Ruled by the architect: four capitals or fewer are spelled, unless they open a name.
    **dict.fromkeys(("NYSE", "LOT", "SLVO", "AGMH", "AIXI"), "an"),
    **dict.fromkeys(("USA", "USOI", "NEW YORK", "SPAC IPO", "HONG KONG"), "a"),
    # One value for each clause no other value holds (the architect's review): the letters I, M,
    # R and X named with a vowel, the "you"-sound starts use, usu, uti and eu, and a name whose
    # second word is not written in capitals.
    **dict.fromkeys(("IRS", "MD&A", "RSU", "XBRL", "NYSE Arca"), "an"),
    **dict.fromkeys(("user", "usual", "utility", "European"), "a"),
}
ORACLE = {**KICKOFF, **FACT_SET_FORMS, **AFTER_AN_ARTICLE, **EDGES}
# Where careful readers differ, and what was chosen: UPLOAD read as the word "upload", H named
# "aitch", tickers of four capitals or fewer spelled out. These give the same article either way.
SAME_EITHER_WAY = ("ARS", "POS AM", "DEF 14A", "PRE 14A")
TICKERS = ("LOT", "SLVO", "USOI", "AGMH", "AIXI")
FORM = "filing.form_type"


def said(*segments: Segment) -> str:
    return "".join(segment.text for segment in typeset(segments))


def form(text: str) -> Value:
    return Value(text=text, key=FORM)


def phrase(text: str) -> Value:
    (value,) = render_value_v2("route", "phrase", text)
    assert isinstance(value, Value)
    return value


def test_every_value_of_the_oracle_takes_the_article_a_careful_reader_uses() -> None:
    assert len(KICKOFF) == 35 and len(ORACLE) == 35 + 14 + 9 + 46
    assert {value: article_for(value) for value in ORACLE} == ORACLE


def test_where_careful_readers_differ_the_choice_is_the_one_marked() -> None:
    spelled_vowel, word_vowel = set("AEFHILMNORSX"), set("AEIOU")
    assert all((v[0] in spelled_vowel) == (v[0] in word_vowel) for v in SAME_EITHER_WAY)
    assert {v: ORACLE[v] for v in SAME_EITHER_WAY} == {"ARS": "an"} | dict.fromkeys(
        SAME_EITHER_WAY[1:], "a"
    )
    assert (ORACLE["UPLOAD"], ORACLE["H"]) == ("an", "an")
    assert [article_for(t) for t in TICKERS] == ["an", "an", "a", "an", "an"]


def test_a_value_that_starts_with_neither_a_letter_nor_a_digit_keeps_the_writers_article() -> None:
    assert [article_for(v) for v in ('"this"', "-8,000", "", " 8-K")] == [None] * 4
    amount = Value(text="-8,000,000", key="figure.amount")
    assert said(Text(text="It reported an "), amount) == "It reported an -8,000,000"
    assert said(Text(text="by a "), phrase("a phrase")) == 'by a "a phrase"'


def test_the_article_is_set_both_ways_and_keeps_its_capital() -> None:
    assert said(Text(text="It filed a "), form("8-K"), Text(text=".")) == "It filed an 8-K."
    assert said(Text(text="It filed an "), form("10-K"), Text(text=".")) == "It filed a 10-K."
    assert said(Text(text="A "), form("8-K"), Text(text=" was filed.")) == "An 8-K was filed."
    assert said(Text(text="An "), form("10-K"), Text(text=" was filed.")) == "A 10-K was filed."
    assert said(Text(text="then a "), form("6-K")) == "then a 6-K"
    assert said(Text(text="then an "), form("EFFECT")) == "then an EFFECT"
    step = Term(text="exchange delisting step", member="exchange_delisting_step", key="flag.flag")
    assert said(Text(text="It shows a "), step) == "It shows an exchange delisting step"


def test_only_the_word_directly_before_the_value_by_one_space_is_set() -> None:
    for prose in ("a recent ", "a  ", "data ", "Visa ", "a\n", "a", "AN "):
        assert said(Text(text=prose), form("8-K")) == prose + "8-K", prose
    words = said(Text(text="a 6-K and a "), form("8-K"))
    assert words == "a 6-K and an 8-K"
    assert said(form("6-K"), Text(text=" or a "), form("8-K")) == "6-K or an 8-K"


def test_the_writers_two_marks_around_a_quoted_value_are_dropped() -> None:
    words = said(Text(text='settled by the phrase "'), phrase("x y"), Text(text='".'))
    assert words == 'settled by the phrase "x y".'
    marked = (form("6-K"), Text(text='"'), phrase("x"), Text(text='"'), form("8-K"))
    assert typeset(marked) == (form("6-K"), phrase("x"), form("8-K"))
    assert all(segment.text for segment in typeset(marked))


def test_a_mark_on_one_side_only_or_around_a_value_not_quoted_is_kept() -> None:
    one = (Text(text='the phrase "'), phrase("x"), Text(text="."))
    assert said(*one) == 'the phrase ""x".'
    other = (Text(text="the phrase "), phrase("x"), Text(text='".'))
    assert said(*other) == 'the phrase "x"".'
    assert said(Text(text='the form "'), form("8-K"), Text(text='".')) == 'the form "8-K".'
    category = Value(text="Large accelerated filer", key="filer_category.category")
    assert said(Text(text='"'), category, Text(text='"')) == '"Large accelerated filer"'


def test_the_quoted_fields_are_the_renderers_own_today_the_routes_phrase() -> None:
    assert frozenset({"route.phrase"}) == QUOTED
    assert phrase("this is an initial public offering").text.count('"') == 2


def test_v1_cannot_reach_the_rules() -> None:
    """render_fill_v2 is the only module that imports them, and agmh-live-1's kept v1 page keeps
    the article its writer put before NT 20-F, as the page was shown at the time."""
    importers = []
    for path in sorted(SRC.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text("utf-8"))):
            if (
                isinstance(node, ast.ImportFrom)
                and node.module == "listinglens.memo.render_typeset_v2"
            ):
                importers.append(path.relative_to(SRC).as_posix())
    assert importers == ["memo/render_fill_v2.py"]
    record = MemoRecord.model_validate_json(LIVE.read_bytes())
    line = "It followed a NT 20-F filed on April 30, 2026."
    assert memo_files(record)["memo.txt"].count(line) == 1
    assert (LIVE.parent / "memo.txt").read_text("ascii").count(line) == 1
