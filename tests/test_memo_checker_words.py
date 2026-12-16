"""The accusation rule of a v2 draft (D88, rulings 9 and 21, commit 4): the 67 provisional entries,
each matched as whole words with D67's normalize on the writer's prose only, never on a placeholder
or a fact value, and never in a v1 draft. None of them is in any recorded narrative."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from listinglens.llm import load_recordings
from listinglens.memo import rules_text as rt
from listinglens.memo.checker import check_narrative
from listinglens.memo.placeholders import parse_text
from listinglens.memo.rules_accusation import ACCUSATION_PHRASES
from listinglens.memo.view import WriterView
from tests.memo_drafts import FILING, aixi_view, fact, with_claim
from tests.memo_v2_draft import agmh_sections, agmh_view
from tests.memo_v2_draft import narrative_v2_of as v2_of

FIXTURES = Path(__file__).parent / "fixtures"
RUNS = (FIXTURES / "llm" / "live_writer" / "run-1", FIXTURES / "llm" / "live_writer" / "run-2")
LIVE = FIXTURES / "memos" / "agmh-live-1" / "record.json"
EXPECTED = (
    "fraud",
    "frauds",
    "fraudulent",
    "fraudulently",
    "defraud",
    "defrauded",
    "defrauding",
    "wrongdoing",
    "misconduct",
    "scam",
    "scams",
    "scammer",
    "swindle",
    "swindled",
    "embezzle",
    "embezzled",
    "embezzlement",
    "misappropriate",
    "misappropriated",
    "misappropriation",
    "ponzi",
    "crook",
    "crooked",
    "criminal",
    "crime",
    "crimes",
    "illegal",
    "illegally",
    "unlawful",
    "unlawfully",
    "deceive",
    "deceived",
    "deceptive",
    "deceit",
    "cheat",
    "cheated",
    "cheating",
    "dishonest",
    "shady",
    "sham",
    "bribe",
    "bribery",
    "launder",
    "laundering",
    "cooked the books",
    "cook the books",
    "cover up",
    "covered up",
    "lied",
    "lying",
    "liar",
    "guilty",
    "manipulate",
    "manipulated",
    "manipulation",
    "falsify",
    "falsified",
    "falsification",
    "fabricate",
    "fabricated",
    "forged",
    "forgery",
    "mislead",
    "misled",
    "misleading",
    "irregularity",
    "irregularities",
)
WHOLE_WORDS_ONLY = (
    "The company applied the rule and relied on the underlying figures it supplied, as is familiar."
)
TICKER = "company.ticker.scam"


def rules_in(text: str) -> list[str]:
    sections = agmh_sections()
    sections["red_flags"] = [*sections["red_flags"], fact(text, "flags.window")]
    return [f.rule for f in check_narrative(v2_of(sections), agmh_view())]


def recorded_prose() -> list[str]:
    """The prose of every claim of runs 1 and 2 (first attempts and retries) and of agmh-live-1."""
    bodies = [json.loads(r.response.text) for run in RUNS for r in load_recordings(run)]
    bodies.append(json.loads(LIVE.read_text(encoding="utf-8"))["narrative"])
    return [
        parse_text(claim["text"]).prose
        for body in bodies
        for section in body.values()
        for claim in section["claims"]
    ]


def test_the_entries_are_the_67_of_ruling_21() -> None:
    assert ACCUSATION_PHRASES == EXPECTED
    assert len(ACCUSATION_PHRASES) == len(set(ACCUSATION_PHRASES)) == 67
    assert [entry for entry in ACCUSATION_PHRASES if " " in entry] == [
        "cooked the books",
        "cook the books",
        "cover up",
        "covered up",
    ]


@pytest.mark.parametrize("entry", EXPECTED)
def test_each_entry_in_the_prose_is_refused_in_v2(entry: str) -> None:
    assert rules_in(f"The filing reports {entry} in passing.") == ["accusation_phrase"]


def test_an_entry_is_found_through_case_hyphens_and_marks() -> None:
    assert rules_in("The filing describes a Cover-Up.") == ["accusation_phrase"]
    assert rules_in("It says the books were cooked, not that anyone cooked the books.") == [
        "accusation_phrase"
    ]
    assert rules_in("The filing calls it (fraudulent).") == ["accusation_phrase"]


def test_an_entry_inside_a_longer_word_is_not_an_entry() -> None:
    assert rules_in(WHOLE_WORDS_ONLY) == []


def test_the_rule_reads_the_prose_and_never_a_placeholder_or_a_fact_value() -> None:
    row = json.dumps(
        {"id": TICKER, "kind": "company", "value": {"field": "ticker", "text": "SCAM"}},
        separators=(",", ":"),
    )
    view = WriterView(text=row, kinds={TICKER: "company"}, primary=(), carried={TICKER: ("text",)})
    placed = v2_of({"company": [fact(f"The ticker is {{{TICKER}:text}}.", TICKER)]})
    assert check_narrative(placed, view) == ()
    written = v2_of({"company": [fact(f"The ticker {{{TICKER}:text}} is a scam.", TICKER)]})
    assert [f.rule for f in check_narrative(written, view)] == ["accusation_phrase"]


def test_a_v1_draft_never_has_the_accusation_rule() -> None:
    text = "A filing reports fraud, a cover-up and misleading statements."
    assert check_narrative(with_claim("filings", fact(text, FILING)), aixi_view()) == ()
    assert rules_in(text) == ["accusation_phrase"]


def test_no_recorded_narrative_holds_an_entry_and_only_supplied_holds_one_inside() -> None:
    prose = recorded_prose()
    assert len(prose) == 623 + 25
    assert [text for text in prose if rt.phrases_in(text, ACCUSATION_PHRASES)] == []
    inside = [text for text in prose if any(entry in text.lower() for entry in ACCUSATION_PHRASES)]
    assert len(inside) == 7 and all("supplied" in text for text in inside)
