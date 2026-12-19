"""Run 4's classification (D91), recomputed. Today's checker over the 15 recorded answers, under
v2's 27 rules, gives exactly the five rows of the table. The unreferenced fact is the recorded
primary block less the answer's refs, read with plain json from the recorded turns, and each
quantity row's entries are what the rule's own reading finds in its prose. The readings of the
eleven passing answers are what they hold, and readings (c) and (g) of D90 are counted the same
way in the passing answers of runs 3 and 4. Runs 1 and 3 have their own tables and tests."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Callable, Iterable
from functools import cache

from listinglens.llm import Recording
from listinglens.memo.checker_rules import RULE_ORDER_V2
from listinglens.memo.placeholders import parse_text
from listinglens.memo.rules_text import quantity_words_in
from listinglens.workflow.writer import V2_FORMAT, parse_draft
from tests import memo_classification_run4 as table
from tests import memo_frozen_accusations as frozen
from tests.memo_classification_run3 import PASSING as PASSING_RUN3
from tests.memo_classification_run3 import Place, Row
from tests.test_llm_recordings_run3 import view_of
from tests.test_llm_recordings_run4 import recordings_in_order
from tests.test_memo_classification_run3 import by_file as by_file_run3
from tests.test_memo_classification_run3 import claims_of, ids, key, primary_block, shown

ROWS_DIGEST = "3c10adc698f0ede0ea5c85e6e18d3b42af34eb50cdef210dab6060849057f260"
ARTICLE = re.compile(r"\b(a|an|A|An) \{([^{}:]+):([a-z_]+)\}")
Key = tuple[str, str, str, int]


@cache
def by_file() -> dict[str, Recording]:
    """The 15 recordings by file name, in the order the run made them."""
    return {f"{r.request.purpose}-{r.fingerprint[:12]}.json": r for r in recordings_in_order()}


@cache
def findings_today() -> Counter[Key]:
    """Today's findings under v2's 27 rules, a claim counted from one and 0 for the draft."""
    found: Counter[Key] = Counter()
    for file, recording in by_file().items():
        for f in parse_draft(recording.response.text, view_of(recording)[1], form=V2_FORMAT)[1]:
            assert f.section is not None
            found[(file, f.rule, f.section, 0 if f.claim_index is None else f.claim_index + 1)] += 1
    return found


def text_of(place: Place) -> str:
    claims = {(s, i): c for s, i, c in claims_of(by_file()[place.file])}
    return str(claims[(place.section, place.claim)]["text"])


def passing_claims(
    files: Iterable[str], recordings: dict[str, Recording]
) -> list[tuple[str, str, int, str]]:
    """Every claim of the given answers: file, section, place from one and text."""
    return [
        (file, section, claim, str(body["text"]))
        for file in files
        for section, claim, body in claims_of(recordings[file])
    ]


def test_today_the_checker_finds_on_run_4_exactly_the_rows_of_the_table() -> None:
    assert len(RULE_ORDER_V2) == 27
    assert findings_today() == Counter({key(row): row.findings for row in table.ROWS})
    assert sum(findings_today().values()) == 5


def test_the_unreferenced_fact_is_the_recorded_primary_block_less_the_answers_refs() -> None:
    missing: set[tuple[str, str]] = set()
    for file, recording in by_file().items():
        referenced = {ref for _, _, claim in claims_of(recording) for ref in ids(claim, "refs")}
        missing |= {(file, f) for f in primary_block(recording) if f not in referenced}
    assert missing == {(table.LOTUS, table.LOTUS_FACT)}
    checker = {
        (file, f.fact_id)
        for file, recording in by_file().items()
        for f in parse_draft(recording.response.text, view_of(recording)[1], form=V2_FORMAT)[1]
        if f.rule == table.PUF
    }
    assert checker == missing
    added = table.LOTUS_RETRY_CLAIM
    assert text_of(added).startswith(added.text)
    claims = {(s, i): c for s, i, c in claims_of(by_file()[added.file])}
    assert table.LOTUS_FACT in ids(claims[(added.section, added.claim)], "refs")


def test_the_table_is_pinned_by_its_counts_and_its_digest() -> None:
    assert len(table.ROWS) == 5 and len({key(r) for r in table.ROWS}) == 5

    def tally(field: Callable[[Row], str]) -> Counter[str]:
        return Counter(field(row) for row in table.ROWS for _ in range(row.findings))

    assert tally(lambda r: r.call) == {"true_catch": 5}
    assert tally(lambda r: r.cause) == {"writer": 5}
    assert tally(lambda r: r.rule) == {table.QW: 4, table.PUF: 1}
    assert Counter(e for r in table.ROWS for e in r.entries) == {"two": 4, "three": 1}
    shown_rows = json.dumps([list(r) for r in table.ROWS], sort_keys=True, separators=(",", ":"))
    assert hashlib.sha256(shown_rows.encode()).hexdigest() == ROWS_DIGEST


def test_each_quantity_word_is_the_writers_and_reads_as_the_rule_reads_it() -> None:
    """The first two take their words from a test's name, which the prompt has told the writer
    not to do since D69, and the fourth sits beside the count.gaps it places."""
    rows = [r for r in table.ROWS if r.rule == table.QW]
    for row, start in zip(rows, table.QUANTITY_TEXTS, strict=True):
        text = text_of(Place(row.file, row.section, row.claim, ""))
        assert text.startswith(start), row
        assert quantity_words_in(parse_text(text).prose) == row.entries, row
        assert table.COUNTING_WORDS in by_file()[row.file].request.system
    gaps = {(s, i): c for s, i, c in claims_of(by_file()[rows[3].file])}[(table.RF, 5)]
    assert "count.gaps" in ids(gaps, "refs")


def test_the_eleven_passing_answers_are_the_ones_with_no_finding() -> None:
    found = {file for file, _, _, _ in findings_today()}
    assert set(by_file()) - found == set(table.PASSING) and len(table.PASSING) == 11
    assert len(passing_claims(table.PASSING, by_file())) == 328


def test_six_articles_before_a_placeholder_read_wrong_in_three_of_the_passing_answers() -> None:
    """Of the 30 times a or an stands before a placeholder, all are a, and six stand before a
    value a reader says with a vowel sound: five before 8-K and one before EFFECT."""
    found: list[tuple[Place, str]] = []
    for file in table.PASSING:
        values = shown(by_file()[file])
        for section, claim, body in claims_of(by_file()[file]):
            for match in ARTICLE.finditer(str(body["text"])):
                value = str(values[match.group(2)][match.group(3)])
                found.append((Place(file, section, claim, value), match.group(1).lower()))
    assert len(found) == 30 and {article for _, article in found} == {"a"}
    wrong = [place for place, _ in found if place.text in table.SPOKEN_WITH_A_VOWEL]
    assert sorted(wrong) == sorted(table.WRONG_ARTICLES)
    assert Counter(p.text for p in wrong) == {"8-K": 5, "EFFECT": 1}
    assert len({p.file for p in table.WRONG_ARTICLES}) == 3
    assert [p for p, _ in found if p.text.startswith(("8", "NT "))] == [
        p for p in table.WRONG_ARTICLES if p.text == "8-K"
    ]


def test_five_passing_answers_put_the_routes_phrase_in_quotation_marks_of_their_own() -> None:
    quoted = '"{route:phrase}"'
    found = [
        Place(file, section, claim, quoted)
        for file, section, claim, text in passing_claims(table.PASSING, by_file())
        if quoted in text
    ]
    assert found == list(table.DOUBLED_QUOTES)


def test_the_eleven_passing_answers_hold_one_inference() -> None:
    found = [
        Place(file, section, claim, str(body["text"]))
        for file in table.PASSING
        for section, claim, body in claims_of(by_file()[file])
        if body["kind"] == "inference"
    ]
    assert [p[:3] for p in found] == [p[:3] for p in table.INFERENCES]
    assert all(f.text.startswith(p.text) for f, p in zip(found, table.INFERENCES, strict=True))


def test_no_passing_answer_writes_a_gap_as_a_figure_the_filings_lack_as_run_3s_did() -> None:
    lack = re.compile(table.FILINGS_LACK, re.IGNORECASE)
    run3 = [c[:3] for c in passing_claims(PASSING_RUN3, by_file_run3()) if lack.search(c[3])]
    assert run3 == list(table.FILINGS_LACK_RUN3)
    assert [c for c in passing_claims(table.PASSING, by_file()) if lack.search(c[3])] == []


def test_no_claim_holds_an_accusation_entry_a_known_miss_or_a_candidates_wording() -> None:
    """Over all 459 claims of the 15 answers, even inside a longer word, and one placeholder names
    a list, which is not empty."""
    texts = passing_claims(by_file(), by_file())
    assert len(texts) == 459
    lowered = [text.lower() for _, _, _, text in texts]
    assert [e for e in frozen.ACCUSATION_PHRASES for text in lowered if e in text] == []
    wordings = [*frozen.KNOWN_MISSES, *(text for text, _ in frozen.FALSE_POSITIVE_CANDIDATES)]
    assert [w for w in wordings for _, _, _, text in texts if w in text] == []
    lists: list[object] = []
    for file, recording in by_file().items():
        values = shown(recording)
        for _, _, _, text in passing_claims([file], by_file()):
            for placeholder in parse_text(text).placeholders:
                value = values[placeholder.fact_id].get(placeholder.field)
                lists += [value] if isinstance(value, list) else []
    assert len(lists) == 1 and all(lists)


def test_files_as_before_the_filer_forms_placeholder_six_times_in_run_3_and_twice_in_run_4() -> (
    None
):
    """Reading (c) of D90, "files as a foreign issuer forms filer" and its kin."""
    files_as = re.compile(table.FILES_AS)
    for files, recordings, expected in (
        (PASSING_RUN3, by_file_run3(), table.FILES_AS_RUN3),
        (table.PASSING, by_file(), table.FILES_AS_RUN4),
    ):
        found = [c[:3] for c in passing_claims(files, recordings) if files_as.search(c[3])]
        assert found == [(file, "company", 2) for file in expected]


def test_a_vocabulary_word_shown_as_a_label_18_times_in_run_3_and_20_in_run_4() -> None:
    """Reading (g) of D90, by its proxy: a placeholder whose value is one of the listed words, right
    after one of the five lead words."""
    lead = re.compile(table.LABEL_LEAD)
    for files, recordings, (count, answers), words in (
        (PASSING_RUN3, by_file_run3(), table.LABELS_RUN3, table.LABEL_WORDS_RUN3),
        (table.PASSING, by_file(), table.LABELS_RUN4, table.LABEL_WORDS_RUN4),
    ):
        found: list[tuple[str, str]] = []
        for file in files:
            values = shown(recordings[file])
            for _, _, _, text in passing_claims([file], recordings):
                for match in lead.finditer(text):
                    value = values[match.group(1)].get(match.group(2))
                    if isinstance(value, str) and value in table.LABEL_WORDS:
                        found.append((file, value))
        assert (len(found), len({file for file, _ in found})) == (count, answers)
        assert Counter(word for _, word in found) == words
