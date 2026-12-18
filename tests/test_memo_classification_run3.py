"""Run 3's classification (D90), recomputed. Today's checker over the 16 recorded answers, held to
the 26 rules run 3 was checked under, gives exactly the rows of the table. The facts each grouped
primary row stands for are the recorded primary block less the answer's refs, read with plain json
from the recorded turns and sorted into sections by their ids, as the prompt's tables place them.
Each leak, the quantity word and the readings of the ten passing answers are what the recorded
answers hold. Run 1's classification (D69) is its own table and test."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Callable
from functools import cache

from listinglens.llm import Recording
from listinglens.memo.checker_rules import RULE_ORDER_V2
from listinglens.memo.placeholders import parse_text
from listinglens.memo.rules_text import quantity_words_in
from listinglens.workflow.writer import V2_FORMAT, parse_draft
from tests import memo_classification_run3 as table
from tests.memo_classification_run3 import ROWS, Place, Row
from tests.test_llm_recordings_run3 import recordings_in_order, view_of

RUN3_RULES = frozenset(RULE_ORDER_V2) - {"section_without_claim"}  # run 3's 26 rules
ROWS_DIGEST = "73925b6be28d56ec72ec062d7f56c170fcb24bedd2e0c7251df138ec77434a1d"
ARTICLE = re.compile(r"\b(a|an|A|An) \{([^{}:]+):([a-z_]+)\}")
Key = tuple[str, str, str, int]
Answer = dict[str, dict[str, list[dict[str, object]]]]


@cache
def by_file() -> dict[str, Recording]:
    """The 16 recordings by file name, in the order the run made them."""
    return {f"{r.request.purpose}-{r.fingerprint[:12]}.json": r for r in recordings_in_order()}


def key(row: Row) -> Key:
    return (row.file, row.rule, row.section, row.claim)


@cache
def findings_today() -> Counter[Key]:
    """Today's findings under run 3's rules, a claim counted from one and 0 for the draft."""
    found: Counter[Key] = Counter()
    for file, recording in by_file().items():
        for f in parse_draft(recording.response.text, view_of(recording)[1], form=V2_FORMAT)[1]:
            if f.rule in RUN3_RULES:
                assert f.section is not None
                found[
                    (file, f.rule, f.section, 0 if f.claim_index is None else f.claim_index + 1)
                ] += 1
    return found


def claims_of(recording: Recording) -> list[tuple[str, int, dict[str, object]]]:
    """Every claim of the recorded answer with its section and its place, counted from one."""
    answer: Answer = json.loads(recording.response.text)
    return [
        (section, index, claim)
        for section, body in answer.items()
        for index, claim in enumerate(body["claims"], 1)
    ]


def text_of(place: Place) -> str:
    claims = {(s, i): c for s, i, c in claims_of(by_file()[place.file])}
    return str(claims[(place.section, place.claim)]["text"])


def ids(claim: dict[str, object], field: str) -> list[str]:
    value = claim[field]
    assert isinstance(value, list)
    return [str(item) for item in value]


def shown(recording: Recording) -> dict[str, dict[str, object]]:
    """The value of every fact the writer was shown, by id, from the recorded first user turn."""
    block = recording.request.messages[0].text.split("\nEND OF FACTS\n")[0]
    rows = [json.loads(line) for line in block.removeprefix("FACTS\n").split("\n")]
    values: dict[str, dict[str, object]] = {str(row["id"]): row["value"] for row in rows}
    return values


def primary_block(recording: Recording) -> list[str]:
    text = recording.request.messages[0].text
    return text.split("\nPRIMARY FACTS\n")[1].split("\nEND OF PRIMARY FACTS\n")[0].split("\n")


def section_by_hand(fact_id: str) -> str:
    """The section a primary fact of run 3 belongs to, read from its id as the prompt places it."""
    if fact_id.startswith("issuer."):
        return "company"
    if fact_id in ("route", "route.question") or fact_id.startswith("lookup.classify_pathway."):
        return "route"
    if fact_id.startswith(("flag.", "flags.", "search.", "count.flags.", "lookup.list_red_flags.")):
        return "red_flags"
    if fact_id.endswith((".reported_financials", ".financial_caveat")):
        return table.RF
    if fact_id.startswith("find.") or fact_id.endswith(".findings_breached"):
        return "findings"
    raise AssertionError(fact_id)


def test_today_the_checker_finds_on_run_3_exactly_the_rows_of_the_table() -> None:
    assert len(RUN3_RULES) == 26
    assert findings_today() == Counter({key(row): row.findings for row in ROWS})
    assert sum(findings_today().values()) == 106


def test_each_grouped_row_is_the_recorded_primary_block_less_the_answers_refs() -> None:
    oracle: Counter[tuple[str, str]] = Counter()
    missing: set[tuple[str, str]] = set()
    for file, recording in by_file().items():
        referenced = {ref for _, _, claim in claims_of(recording) for ref in ids(claim, "refs")}
        for fact_id in primary_block(recording):
            if fact_id not in referenced:
                oracle[(file, section_by_hand(fact_id))] += 1
                missing.add((file, fact_id))
    assert oracle == Counter({(r.file, r.section): r.findings for r in ROWS if r.rule == table.PUF})
    assert sum(oracle.values()) == 102
    checker = {
        (file, f.fact_id)
        for file, recording in by_file().items()
        for f in parse_draft(recording.response.text, view_of(recording)[1], form=V2_FORMAT)[1]
        if f.rule == table.PUF and f.fact_id is not None
    }
    assert checker == missing


def test_the_table_is_pinned_by_its_counts_and_its_digest() -> None:
    assert len(ROWS) == 27 and len({key(r) for r in ROWS}) == 27

    def weighted(field: Callable[[Row], str]) -> Counter[str]:
        totals: Counter[str] = Counter()
        for row in ROWS:
            totals[field(row)] += row.findings
        return totals

    assert weighted(lambda r: r.call) == {"stub": 102, "true_catch": 4}
    assert weighted(lambda r: r.cause) == {"format_order": 105, "writer": 1}
    assert weighted(lambda r: r.rule) == {table.PUF: 102, table.MALFORMED: 3, "quantity_word": 1}
    assert Counter(r.file for r in ROWS) == {
        table.AGMH: 5,
        table.AGMH_RETRY: 1,
        table.AIXI: 6,
        table.AIXI_THREE: 6,
        table.COINBASE: 4,
        table.LOTUS: 5,
    }
    shown_rows = json.dumps([list(r) for r in ROWS], sort_keys=True, separators=(",", ":"))
    assert hashlib.sha256(shown_rows.encode()).hexdigest() == ROWS_DIGEST


def test_four_first_claims_end_in_a_leak_and_only_the_braces_are_found() -> None:
    """A basis key written after the text: malformed_placeholder finds the three with a brace, and
    agmh.one's ".basis" is found by no rule. coinbase.one's stub ends at its placeholder."""
    for place in table.LEAKS:
        assert text_of(place).endswith(place.text), place
        rules = {
            rule
            for file, rule, section, claim in findings_today()
            if (file, section, claim) == (place.file, place.section, place.claim)
        }
        assert rules == (set() if place in table.MISSES else {table.MALFORMED}), place
    assert [(m.file, m.section, m.claim, m.text) for m in table.MISSES] == [
        (table.AGMH, "company", 1, ".basis")
    ]
    coinbase = [c for s, _, c in claims_of(by_file()[table.COINBASE]) if s == "company"]
    assert len(coinbase) == 2 and str(coinbase[0]["text"]).endswith("}.")


def test_the_quantity_word_is_a_count_the_writer_could_have_placed() -> None:
    (row,) = [r for r in ROWS if r.rule == "quantity_word"]
    recording = by_file()[row.file]
    text = text_of(Place(row.file, row.section, row.claim, ""))
    assert text.startswith("Two missed annual report flags are dated")
    assert quantity_words_in(parse_text(text).prose) == row.entries
    assert shown(recording)[table.QUANTITY_ROUTE] == {
        "count": 2,
        "flag": "missed_annual_report",
        "name": "flags.window.kind.missed_annual_report",
    }
    assert all(table.QUANTITY_ROUTE not in ids(c, "refs") for _, _, c in claims_of(recording))


def test_the_ten_passing_answers_are_the_ones_with_no_finding() -> None:
    found = {file for file, _, _, _ in findings_today()}
    assert set(by_file()) - found == set(table.PASSING) and len(table.PASSING) == 10
    assert sum(len(claims_of(by_file()[file])) for file in table.PASSING) == 246


def test_six_articles_before_a_form_read_wrong_in_three_of_the_passing_answers() -> None:
    """Of the 24 times a or an stands before a placeholder, six put a before a form spoken with a
    vowel sound (8-K, NT 10-Q), and the one an stands before a word that begins with a vowel."""
    found: list[tuple[str, str, int, str, str]] = []
    for file in table.PASSING:
        values = shown(by_file()[file])
        for section, claim, body in claims_of(by_file()[file]):
            for match in ARTICLE.finditer(str(body["text"])):
                value = str(values[match.group(2)][match.group(3)])
                found.append((file, section, claim, match.group(1).lower(), value))
    assert len(found) == 24
    wrong = [
        Place(f, s, c, v) for f, s, c, a, v in found if a == "a" and v.startswith(("8", "NT "))
    ]
    assert sorted(wrong) == sorted(table.WRONG_ARTICLES)
    assert [v for _, _, _, a, v in found if a == "an"] == ["exchange_delisting_step"]
    assert len({p.file for p in table.WRONG_ARTICLES}) == 3


def test_four_passing_answers_put_the_routes_phrase_in_quotation_marks_of_their_own() -> None:
    quoted = '"{route:phrase}"'
    found = [
        Place(file, section, claim, quoted)
        for file in table.PASSING
        for section, claim, body in claims_of(by_file()[file])
        if quoted in str(body["text"])
    ]
    assert found == list(table.DOUBLED_QUOTES)


def test_no_placeholder_names_an_empty_list_and_no_answer_places_an_older_figure() -> None:
    """One placeholder in the 16 answers names a list, and it is not empty, so the empty-list word
    is never shown. The older figure is shown to aacg.one and lotus.one and named by no claim."""
    lists = 0
    for file, recording in by_file().items():
        values = shown(recording)
        for _, _, body in claims_of(recording):
            placeholders = parse_text(str(body["text"])).placeholders
            for placeholder in placeholders:
                value = values[placeholder.fact_id].get(placeholder.field)
                if isinstance(value, list):
                    lists += 1
                    assert value, (file, placeholder)
            named = {p.fact_id for p in placeholders} | {*ids(body, "refs"), *ids(body, "basis")}
            assert table.OLDER_FIGURE not in named, file
    assert lists == 1
    holding = {
        file
        for file, recording in by_file().items()
        if shown(recording).get(table.OLDER_FIGURE, {}).get("older") is True
    }
    assert holding == {
        "memo.writer-5ddc21fe189d.json",
        "memo.writer-e594460cc412.json",
        "memo.writer_retry-0dfc7a79b8c8.json",
    }


def test_the_ten_passing_answers_hold_one_inference() -> None:
    found = [
        (file, section, claim, str(body["text"]))
        for file in table.PASSING
        for section, claim, body in claims_of(by_file()[file])
        if body["kind"] == "inference"
    ]
    assert [(f, s, c) for f, s, c, _ in found] == [
        (p.file, p.section, p.claim) for p in table.INFERENCES
    ]
    assert all(
        text.startswith(p.text) for (_, _, _, text), p in zip(found, table.INFERENCES, strict=True)
    )
