"""What D92's two rules change in the recorded v2 answers of runs 3 and 4: every passing answer
rendered with its own facts, claim by claim, before the rules (v1's fill with the v2 values, as v2
rendered until D92) and after, and the only differences are the places named here, each by
fingerprint, draft, section and claim. Today's checker lets 18 of the 21 render whole (three of
run 3's fail D90's section_without_claim), and their texts differ only on those claims' lines.
The oracle of tests/test_memo_render_typeset_v2.py covers every value that stands after "a" or "an"
in the 31 recorded answers and every form type of the eleven fact sets."""

from __future__ import annotations

import json
import re
from functools import cache
from itertools import pairwise
from typing import NamedTuple

import pytest

from listinglens.llm import Recording
from listinglens.memo import render_fill_v2
from listinglens.memo.facts import Fact, FactSet
from listinglens.memo.narrative_v2 import NarrativeV2
from listinglens.memo.placeholders import PLACEHOLDER
from listinglens.memo.prompt_v2 import user_turn_v2
from listinglens.memo.render_fill import fill
from listinglens.memo.render_rules_v2 import render_value_v2
from listinglens.memo.render_text_v2 import to_text_v2
from listinglens.memo.render_typeset_v2 import typeset
from listinglens.memo.view import build_writer_view
from listinglens.workflow.writer import DEFAULT_CONFIG, V2_FORMAT, first_request, parse_draft
from tests import test_llm_recordings_run3 as run3
from tests import test_llm_recordings_run4 as run4
from tests.draft_memos_support import load_script
from tests.draft_scenario import fact_sets_v2
from tests.test_memo_render_typeset_v2 import ORACLE


class Place(NamedTuple):
    fingerprint: str
    draft: str
    section: str
    claim: int
    value: str  # the value after the article, or the route's phrase as the renderer quotes it


IPO = '"this is an initial public offering"'
SPLIT = '"less the underwriting discount"'
DIRECT = '"not being underwritten by any investment bank"'
RUN4_ARTICLES = (
    Place("b764ca60225c", "ge.one", "company", 2, "8-K"),
    Place("b764ca60225c", "ge.one", "filings", 1, "8-K"),
    Place("12adf2d08dd0", "trans_american.one", "company", 2, "8-K"),
    Place("12adf2d08dd0", "trans_american.one", "red_flags", 2, "8-K"),
    Place("12adf2d08dd0", "trans_american.one", "filings", 1, "8-K"),
    Place("0886b2be28e1", "credit_suisse.one", "filings", 3, "EFFECT"),
)
RUN4_QUOTES = tuple(
    Place(fingerprint, draft, "route", 1, phrase)
    for fingerprint, draft, phrase in (
        ("878470243a02", "agmh.one", IPO),
        ("a5335052ef00", "aixi.one", IPO),
        ("f705d221d584", "luckin.one", IPO),
        ("b07efd6615ed", "aixi.three", IPO),
        ("94ff6391e430", "coinbase.one", DIRECT),
    )
)
RUN3_ARTICLES = (
    Place("74a4ea10c90b", "ge.one", "filings", 2, "8-K"),
    Place("2532d9ad63ff", "trans_american.one", "filings", 2, "8-K"),
    Place("2532d9ad63ff", "trans_american.one", "filings", 2, "NT 10-Q"),
    Place("2532d9ad63ff", "trans_american.one", "red_flags", 2, "8-K"),
    Place("f88cac5f7576", "trans_american.three", "company", 2, "8-K"),
    Place("f88cac5f7576", "trans_american.three", "red_flags", 1, "8-K"),
)
RUN3_QUOTES = tuple(
    Place(fingerprint, draft, "route", 1, phrase)
    for fingerprint, draft, phrase in (
        ("5ddc21fe189d", "aacg.one", SPLIT),
        ("6870a4cb0590", "luckin.one", IPO),
        ("0552046ed9ac", "aixi.three", IPO),
        ("f8d40dd7dfe8", "coinbase.one", DIRECT),
    )
)
NAMED = {"run-3": (RUN3_ARTICLES, RUN3_QUOTES), "run-4": (RUN4_ARTICLES, RUN4_QUOTES)}
PASSING = {
    "run-3": (
        "5ddc21fe189d",
        "ecb6362d0e15",
        "ee51a2da849d",
        "74a4ea10c90b",
        "6870a4cb0590",
        "2532d9ad63ff",
        "0552046ed9ac",
        "f88cac5f7576",
        "f8d40dd7dfe8",
        "0dfc7a79b8c8",
    ),
    "run-4": (
        "3ba918a60b86",
        "878470243a02",
        "a5335052ef00",
        "0886b2be28e1",
        "b764ca60225c",
        "f705d221d584",
        "12adf2d08dd0",
        "b07efd6615ed",
        "ce3573dbd467",
        "94ff6391e430",
        "62126b8273c6",
    ),
}
REFUSED_TODAY = ("f88cac5f7576", "f8d40dd7dfe8", "0dfc7a79b8c8")  # D90's empty-section rule
ARTICLE = re.compile(rf"\b(a|A|an|An) ({PLACEHOLDER.pattern})")
AFTER = re.compile(r"\b(a|A|an|An) \Z")
Claims = list[tuple[str, int, str]]


@cache
def facts_of(draft: str) -> dict[str, Fact]:
    return {fact.id: fact for fact in fact_sets()[draft].facts}


@cache
def fact_sets() -> dict[str, FactSet]:
    script = load_script()
    return dict(fact_sets_v2(script.DIRECTORY_TIER, script.THREE_TIERS))


@cache
def turns() -> dict[str, str]:
    return {user_turn_v2(build_writer_view(facts)): name for name, facts in fact_sets().items()}


def recordings(run: str) -> list[Recording]:
    return run3.recordings_in_order() if run == "run-3" else run4.recordings_in_order()


def draft_of(recording: Recording) -> str:
    return turns()[recording.request.messages[0].text]


def claims_of(recording: Recording) -> Claims:
    answer: dict[str, dict[str, list[dict[str, object]]]] = json.loads(recording.response.text)
    return [
        (section, index, str(claim["text"]))
        for section, body in answer.items()
        for index, claim in enumerate(body["claims"], 1)
    ]


def rendered(text: str, draft: str) -> tuple[str, str, list[tuple[str, str]]]:
    """A claim's text as v2 rendered it before D92 and as it renders it now, and each article
    that now stands directly before a value, with the value."""
    before = fill(text, facts_of(draft), render_value_v2)
    after = typeset(before)
    pairs = [
        (found.group(1), value.text)
        for prose, value in pairwise(after)
        if prose.kind == "text" and value.kind != "text"
        if (found := AFTER.search(prose.text)) is not None
    ]
    return "".join(s.text for s in before), "".join(s.text for s in after), pairs


def value_of(placeholder: str, draft: str) -> str:
    match = PLACEHOLDER.fullmatch(placeholder)
    assert match is not None
    fact = facts_of(draft)[match.group(1)]
    field = match.group(2)
    return render_value_v2(fact.kind, field, getattr(fact.value, field))[0].text


def test_each_recorded_answer_is_rendered_with_its_own_facts() -> None:
    drafts = {run: [draft_of(r) for r in recordings(run)] for run in PASSING}
    assert [len(names) for names in drafts.values()] == [16, 15]
    assert {run: len(set(names)) for run, names in drafts.items()} == {"run-3": 11, "run-4": 11}


def test_today_the_eleven_first_requests_are_run_4s_recorded_first_attempts() -> None:
    """It holds the scenario unchanged while D92 adds fact_sets_v2. Like the D91 replay, it holds
    only while the prompt and the views stay as run 4 recorded them: a later change to either
    retires or moves it, with its own decision."""
    firsts = {r.fingerprint: r for r in recordings("run-4") if r.request.purpose == "memo.writer"}
    views = {draft.name: draft.view for draft in load_script().scenario()}
    for name, view in views.items():
        request = first_request(view, DEFAULT_CONFIG, form=V2_FORMAT)
        (fingerprint,) = [f for f, r in firsts.items() if r.request == request]
        assert draft_of(firsts[fingerprint]) == name
    assert len(views) == len(firsts) == 11


def test_the_oracle_covers_every_form_type_and_every_value_after_an_article() -> None:
    forms = {
        value
        for facts in fact_sets().values()
        for fact in facts.facts
        if isinstance(value := getattr(fact.value, "form_type", None), str)
    }
    after = {
        value_of(match.group(2), draft_of(recording))
        for run in PASSING
        for recording in recordings(run)
        for _, _, text in claims_of(recording)
        for match in ARTICLE.finditer(text)
    }
    assert (len(forms), len(after)) == (31, 20)
    assert forms | after <= set(ORACLE)


def expected_after(before: str, places: list[Place], quotes: tuple[Place, ...]) -> str:
    """The text before D92 with each named place set by hand: "a" to "an" before the value, or
    the writer's two marks taken from around the renderer's own pair."""
    for place in places:
        if place in quotes:
            old, new = f'"{place.value}"', place.value
        else:
            old, new = f"a {place.value}", f"an {place.value}"
        found = re.search(rf"(?<![A-Za-z]){re.escape(old)}", before)
        assert found is not None, place
        before = before[: found.start()] + new + before[found.end() :]
    return before


@pytest.mark.parametrize("run", ["run-3", "run-4"])
def test_only_the_named_articles_and_quotation_marks_change(run: str) -> None:
    articles, quotes = NAMED[run]
    passing = [r for r in recordings(run) if r.fingerprint[:12] in PASSING[run]]
    assert len(passing) == len(PASSING[run]) == len({draft_of(r) for r in passing})
    changed, pairs = 0, 0
    for recording in passing:
        draft, short = draft_of(recording), recording.fingerprint[:12]
        for section, index, text in claims_of(recording):
            before, after, found = rendered(text, draft)
            mine = [p for p in articles + quotes if p[:4] == (short, draft, section, index)]
            assert after == expected_after(before, mine, quotes), (short, section, index)
            changed += after != before
            assert '""' not in after
            assert [ORACLE[value] for _, value in found] == [a.lower() for a, _ in found]
            pairs += len(found)
    assert changed == len({p[:4] for p in articles + quotes}) == {"run-3": 9, "run-4": 11}[run]
    assert pairs == {"run-3": 24, "run-4": 30}[run]


@pytest.mark.parametrize("run", ["run-3", "run-4"])
def test_the_whole_texts_differ_only_on_the_named_claims_lines(
    run: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    articles, quotes = NAMED[run]
    lines = 0
    for recording in recordings(run):
        short, draft = recording.fingerprint[:12], draft_of(recording)
        if short not in PASSING[run] or short in REFUSED_TODAY:
            continue
        narrative = NarrativeV2.model_validate_json(recording.response.text)
        view = build_writer_view(fact_sets()[draft])
        assert not parse_draft(recording.response.text, view, form=V2_FORMAT)[1]
        after = to_text_v2(render_fill_v2.render_memo_v2(narrative, fact_sets()[draft]))
        with monkeypatch.context() as patched:
            patched.setattr(render_fill_v2, "typeset", lambda segments: segments)
            before = to_text_v2(render_fill_v2.render_memo_v2(narrative, fact_sets()[draft]))
        differ = [b for b, a in zip(before.split("\n"), after.split("\n"), strict=True) if b != a]
        mine = [p for p in articles if p.fingerprint == short]
        marked = [p for p in quotes if p.fingerprint == short]
        assert len(differ) == len({p[:4] for p in mine + marked}), short
        assert len(after) - len(before) == len(mine) - 2 * len(marked), short
        lines += len(differ)
    assert lines == {"run-3": 6, "run-4": 11}[run]
