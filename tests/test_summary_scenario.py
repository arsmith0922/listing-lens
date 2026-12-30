"""What the second run of the reading script reads and how it would end (D99): ten documents, each
one short cover and its own recorded summary, 11 requests and their worst case, and whole rehearsals
through the script's own main, scenario, caps and written numbers with a hand-made client. Last,
Xiangtai's whole document with the answers that the first run recorded. No model is called."""

from __future__ import annotations

import json
from collections.abc import Mapping
from decimal import Decimal
from functools import cache
from itertools import pairwise
from pathlib import Path

import pytest

from listinglens.core.config import Settings
from listinglens.domain.reading import Confirmed, NotStated, StatementFacts, SummaryNotAsked
from listinglens.llm import ModelRequest, load_recordings, request_fingerprint
from listinglens.llm.models import ModelResponse, StopReason
from listinglens.reader.quote_search import one_space
from listinglens.reader.sections import section_text
from listinglens.tools.reading_prompt import user_turn
from listinglens.tools.reading_step import COVER, SUMMARY, reading_step, section_request
from listinglens.tools.statement_step import StatementRead
from tests.live_llm_support import arm
from tests.llm_factory import response
from tests.read_statements_support import CONTACT, Ran, load_script, recordings
from tests.reading_run_support import Recorded, named
from tests.reading_run_support import recordings as run_1
from tests.reading_scenario import PURPOSES, SILENCE, THE_13, THE_FIVE, recorded_document
from tests.reading_support import NO_VIE, Answer
from tests.summary_oracles import SUMMARIES
from tests.summary_scenario import COVER_BYTES, KINDS, summaries_of, summary_readings
from tests.test_planted_sections import _worst
from tests.test_summary_facts import BOXES

script = load_script()
NAMES = [each.name for each in summary_readings()]
NOTHING: Answer = {**NO_VIE, "none_quote": None, "answer": "not_stated"}
VOID = "This run counts for nothing: delete its folder and run it again.\n"


def _summary(read: StatementRead) -> str:
    (own,) = summaries_of(read)
    text = section_text(read.body, own)
    assert text is not None
    return text


@cache
def _texts() -> dict[str, str]:
    return {each.name: _summary(each.read) for each in summary_readings()}


def _whole(name: str) -> StatementRead:
    prefix, files = ("whole", THE_13) if name in THE_13 else ("fresh", THE_FIVE)
    return recorded_document(f"{prefix}_{files[name]}.xz")


def _given(answer: Answer | str, stop: StopReason = StopReason.COMPLETED) -> ModelResponse:
    """An answer as the provider gives it, with the id that a live recording must have."""
    text = answer if isinstance(answer, str) else json.dumps(answer)
    return response(text=text, stop=stop, request_id="req_hand")


def _hand(name: str) -> Answer:
    answer, quote = SUMMARIES[name]
    return {**NOTHING, BOXES[answer]: quote, "answer": answer}


class Hand:
    """Says that the cover says nothing and gives each summary its hand answer, or what it is told.
    Its count is the adapter's bound at 2.1 characters to a token."""

    def __init__(
        self, cover: Answer | str = SILENCE, told: Mapping[str, ModelResponse] | None = None
    ) -> None:
        self._cover, self._told = cover, told or {}
        self._names = {user_turn(text): name for name, text in _texts().items()}
        self.sent: list[ModelRequest] = []

    def input_token_bound(self, request: ModelRequest) -> int:
        return _worst({"": request})[0] - request.max_tokens

    def complete(self, request: ModelRequest) -> ModelResponse:
        self.sent.append(request)
        if request.purpose == COVER.purpose:
            return _given(self._cover)
        name = self._names[request.messages[0].text]
        return self._told.get(name) or _given(_hand(name))


def rehearse(monkeypatch: pytest.MonkeyPatch, folder: Path, client: Hand) -> Ran:
    """The script's own main, over its own scenario, caps and written numbers, on a clock that
    stands still."""
    out, facts = arm(monkeypatch, folder), list[StatementFacts]()
    monkeypatch.setenv("SEC_EDGAR_CONTACT", CONTACT)
    monkeypatch.setattr(script, "perf_counter", lambda: 0.0)

    def kept(asked: Hand, read: StatementRead) -> StatementFacts:
        facts.append(reading_step(asked, read))
        return facts[-1]

    def bounded(_settings: Settings) -> Hand:
        return client

    monkeypatch.setattr(script.step, "reading_step", kept)
    try:
        script.main((), bounded_client=bounded, answers_dir=out)
    except SystemExit as exc:
        assert isinstance(exc.code, int)
        return Ran(exc.code, out, facts)
    return Ran(0, out, facts)


def test_the_run_is_ten_documents_and_eleven_calls_and_its_caps_are_these() -> None:
    held, found = script.scenario()
    assert found == script.WRITTEN and script.WRITTEN == {
        "documents": 10, "sections": 20, "not_sent": 0, "texts": 11, "planted": 0, "calls": 11
    }  # fmt: skip
    assert set(NAMES) == set(SUMMARIES) and [each.name for each in held] == NAMES
    assert [each.group for each in held] == ["the_13"] * 7 + ["the_five"] * 3
    for caps, given in (
        (script.RUN_CAPS, (11, 450_000, Decimal("0.10"))),
        (script.DOCUMENT_CAPS, (4, 200_000, Decimal("0.10"))),
    ):
        assert (caps.max_attempts, caps.max_tokens, caps.max_dollars) == given


@pytest.mark.parametrize("name", NAMES)
def test_each_document_is_the_one_cover_and_its_own_summary(name: str) -> None:
    (short,) = [each for each in summary_readings() if each.name == name]
    read, whole = short.read, _whole(name)
    (own,) = summaries_of(whole)
    assert read.body == COVER_BYTES + whole.body[own.byte_start : own.byte_end]
    assert COVER_BYTES == (
        b"<p>Preliminary prospectus. This is the initial public offering of our ordinary "
        b"shares.</p>"
    )
    assert short.kinds == KINDS == tuple(each.kind for each in read.sections.sections)
    assert read.main == whole.main and read.sections.sections[1].label == own.label
    same = [section_request(SUMMARY, _summary(each)) for each in (read, whole)]
    assert same[0] == same[1]


def test_the_worst_case_of_the_run_and_of_each_document_is_under_its_caps() -> None:
    each_one = dict[str, tuple[int, Decimal]]()
    whole = dict[str, ModelRequest]()
    for each in summary_readings():
        client = Hand()
        reading_step(client, each.read)
        assert [request.purpose for request in client.sent] == [COVER.purpose, SUMMARY.purpose]
        own = {request_fingerprint(request): request for request in client.sent}
        each_one[each.name] = _worst(own)
        whole |= own
    tokens, dollars = _worst(whole)
    assert (len(whole), tokens, round(dollars, 4)) == (11, 399_122, Decimal("0.0930"))
    assert tokens <= script.RUN_CAPS.max_tokens and dollars <= script.RUN_CAPS.max_dollars
    most = max(each_one.values())
    assert most[0] <= script.DOCUMENT_CAPS.max_tokens
    assert most[1] <= script.DOCUMENT_CAPS.max_dollars


def _nothing_of_a_summary(shown: str) -> bool:
    quotes = [quote.split() for _, quote in SUMMARIES.values()]
    pairs = [" ".join(two) for words in quotes for two in pairwise(words)]
    openings = [" ".join(text.split()[:6]) for text in _texts().values()]
    values = (*BOXES, "Preliminary prospectus", "\u201c", CONTACT)
    return [each for each in (*pairs, *openings, *values) if each in shown] == []


def _printed(client: Hand) -> list[str]:
    """Every line of a run where each hand answer is given and no second passes."""

    def call(n: int, section: str) -> str:
        bound = client.input_token_bound(client.sent[n - 1])
        return (
            f"call {n} {section} stop=completed input=10 output=5 thinking=0 cost=0.000003500 "
            f"bound={bound} count_seconds=0.00 call_seconds=0.00"
        )

    lines = [
        "about to read documents=10 sections=20 not_sent=0 texts=11 planted=0 calls=11",
        "caps run attempts=11 tokens=450000 cost=0.10",
        "caps document attempts=4 tokens=200000 cost=0.10",
        f"{call(1, 'aacg cover')} vie=not_stated:1",
    ]
    for n, name in enumerate(NAMES, 2):
        if n > 2:
            lines.append(f"again {name} cover: the same text, not sent again: vie=not_stated:1")
        lines.append(f"{call(n, f'{name} summary')} vie=confirmed:1")
        lines.append(f"document {name} company_vie=confirmed")
    return [
        *lines,
        "totals attempts=11 tokens=165 cost=0.000038500 failed_calls=0 price_table_version=1",
        "slowest aacg cover call_seconds=0.00",
        *(f"seconds {name} 0.00" for name in NAMES),
        "outcomes the_13 confirmed:7 not_stated:7",
        "outcomes the_13 company_vie confirmed:7",
        "outcomes the_five confirmed:3 not_stated:3",
        "outcomes the_five company_vie confirmed:3",
    ]


def test_a_whole_rehearsal_gives_the_ten_hand_answers_as_the_company_s(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    client = Hand()
    ran = rehearse(monkeypatch, tmp_path, client)
    out, err = capsys.readouterr()
    assert (ran.code, err, len(client.sent)) == (0, "", 11)
    assert len(recordings(ran.folder)) == len(load_recordings(ran.folder)) == 11
    for name, facts in zip(NAMES, ran.facts, strict=True):
        assert isinstance(facts.vie, Confirmed) and facts.vie == facts.summary_vie, name
        (place,) = facts.vie.citations
        assert (facts.vie.answer, one_space(place.anchor_text)) == SUMMARIES[name]
        assert place.byte_start == len(COVER_BYTES)
    assert out.splitlines() == _printed(client)
    assert _nothing_of_a_summary(out)


def test_a_cover_that_is_not_called_silent_ends_the_run_as_a_failure(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cover = {**NOTHING, "none_quote": "This is the initial public offering", "answer": "has_none"}
    client = Hand(cover)
    ran = rehearse(monkeypatch, tmp_path, client)
    out, err = capsys.readouterr()
    assert ran.code == 1 and len(client.sent) == len(recordings(ran.folder)) == 1
    assert err == (
        "Stopped. 1 calls were made and 11 are written in this script, so a section was not asked "
        f"about. {VOID}"
    )
    lines = out.splitlines()
    assert lines[-1].startswith("totals attempts=1 ")
    assert not any(line.startswith(("outcomes ", "seconds ", "slowest ")) for line in lines)


def test_a_summary_with_no_answer_to_use_is_shown_with_its_reason_and_the_run_goes_on(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    told = {
        "aixi": _given("", StopReason.REFUSED),
        "guitar_group": _given('{"control_quote":', StopReason.TRUNCATED),
        "xiangtai": _given(NOTHING),
    }
    client = Hand(told=told)
    ran = rehearse(monkeypatch, tmp_path, client)
    out, err = capsys.readouterr()
    assert (ran.code, err, len(client.sent)) == (0, "", 11) and len(recordings(ran.folder)) == 11
    why = {"aixi": "refused", "guitar_group": "cut_off", "xiangtai": "not_silent"}
    status = {name: f"not_read/{why[name]}" if name in why else "confirmed" for name in NAMES}
    lines = out.splitlines()
    shown = {words[2]: words[-1] for line in lines if (words := line.split())[3:4] == ["summary"]}
    assert shown == {name: f"vie={held}:1" for name, held in status.items()}
    for name, held in status.items():
        assert f"document {name} company_vie={held}" in lines
    assert "outcomes the_five company_vie confirmed:2 not_read/not_silent:1" in lines
    assert _nothing_of_a_summary(out)


@pytest.mark.parametrize("name", NAMES)
def test_each_summary_answered_not_stated_is_not_believed(name: str) -> None:
    (short,) = [each for each in summary_readings() if each.name == name]
    facts = reading_step(Hand(told={name: _given(NOTHING)}), short.read)
    assert script._shown(facts.vie) == script._shown(facts.summary_vie) == "not_read/not_silent"


class Xiangtai(Hand):
    """The first run's recorded answers, and the hand answer for the summary, which it never had."""

    def __init__(self) -> None:
        super().__init__()
        self._recorded = Recorded(run_1())

    def complete(self, request: ModelRequest) -> ModelResponse:
        if request.purpose == SUMMARY.purpose:
            return super().complete(request)
        self.sent.append(request)
        return self._recorded.complete(request)


def test_xiangtai_is_not_stated_without_its_summary_and_uses_one_with_it() -> None:
    first, client = Xiangtai(), Xiangtai()
    before = reading_step(first, named("xiangtai").read)  # as the first run read it
    assert before.vie == NotStated() and len(first.sent) == 3
    assert before.summary_vie == SummaryNotAsked(reason="no_summary")
    facts = reading_step(client, _whole("xiangtai"))
    asked = [PURPOSES[request.purpose] for request in client.sent]
    assert asked == ["cover", "underwriting", "experts", "summary"]
    assert isinstance(facts.vie, Confirmed) and facts.vie == facts.summary_vie
    (place,) = facts.vie.citations
    assert (facts.vie.answer, one_space(place.anchor_text)) == SUMMARIES["xiangtai"]
    assert (facts.underwriting, facts.auditor) == (before.underwriting, before.auditor)
