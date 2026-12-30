"""The reading step's fifth section, the summary (D99), on hand-built documents and scripted
answers. It is asked about last, only when the cover and the corporate structure say nothing of a
VIE and only when it holds a word of one, and its outcome is then the company's answer. One with
such a word that could not be read never leaves the company at "not stated". No model is called."""

from __future__ import annotations

import logging

import pytest

from listinglens.core.errors import InputValidationError, ProviderUnavailable, RecordingMissing
from listinglens.domain.reading import (
    Confirmed,
    FactNotRead,
    NotStated,
    StatementFacts,
    SummaryNotAsked,
    Unconfirmed,
    Unread,
)
from listinglens.domain.statement import SectionKind
from listinglens.llm.models import ModelResponse
from listinglens.tools.reading_prompt import user_turn
from listinglens.tools.reading_step import SUMMARY, reading_step
from listinglens.tools.statement_step import StatementRead
from tests.llm_stub import StubClient
from tests.reading_scenario import PURPOSES
from tests.reading_support import (
    NO_VIE,
    NONE_HELD,
    RIGHT,
    Answer,
    Given,
    outcomes,
    paragraphs,
    right,
    said,
    statement,
    titled,
)
from tests.test_summary_facts import ASKED_ONLY, BOXES, OF_OTHERS, THE_END
from tests.test_tools_reading_step import ENDINGS

FOUR: tuple[SectionKind, ...] = ("cover", "corporate_structure", "underwriting", "experts")
FIVE: tuple[SectionKind, ...] = (*FOUR, "summary")
PLAIN = "This is the initial public offering of our shares."  # a section that says nothing
HELD = "We run the business of Alder through contractual arrangements."
NOTHING: Answer = {**NO_VIE, "none_quote": None, "answer": "not_stated"}
DOWN = ProviderUnavailable("timeout", None, None)
NEEDLESS, NO_WORDS = SummaryNotAsked(reason="not_needed"), SummaryNotAsked(reason="no_words")


def _form(answer: str, quote: str) -> Answer:
    return {**NOTHING, BOXES[answer]: quote, "answer": answer}


def _document(*summaries: bytes, structure: tuple[str, ...] = (PLAIN,)) -> StatementRead:
    """A cover that says nothing, then these summaries, and the three other sections behind them.
    So the order of the calls is not the document's."""
    held: list[Given] = [("summary", "Our Summary", raw) for raw in summaries]
    told: list[Given] = [("corporate_structure", "Structure", paragraphs(s)) for s in structure]
    cover: Given = ("cover", "Cover", paragraphs(PLAIN))
    return statement(cover, *held, *told, titled("underwriting"), titled("experts"))


def _silent(*more: ModelResponse | Exception) -> list[ModelResponse | Exception]:
    """The first four answers, where both VIE sections say nothing, and what follows them."""
    return [said(NOTHING), said(NOTHING), *right("underwriting", "experts"), *more]


def _run(
    read: StatementRead, script: list[ModelResponse | Exception]
) -> tuple[StatementFacts, tuple[SectionKind, ...]]:
    """The facts, and the kinds that were asked about. Every scripted answer is used."""
    client = StubClient(script)
    facts = reading_step(client, read)
    assert client.script == []
    return facts, tuple(PURPOSES[request.purpose] for request in client.requests)


def _others_are_right(facts: StatementFacts) -> bool:
    held = outcomes(facts)
    return all(held[kind] == RIGHT[kind] for kind in ("underwriting", "experts"))


def test_the_summary_is_asked_about_last_and_what_it_gives_is_the_company_s_answer() -> None:
    read = _document(paragraphs("Our Business", HELD))
    facts, asked = _run(read, _silent(said(_form("uses_one", HELD))))
    assert asked == FIVE and _others_are_right(facts)
    assert facts.cover_vie == facts.structure_vie == NotStated()
    assert isinstance(facts.vie, Confirmed) and facts.vie.answer == "uses_one"
    assert facts.vie == facts.summary_vie
    (place,), own = facts.vie.citations, read.sections.sections[1]
    assert (place.section_label, place.anchor_text) == ("Our Summary", HELD)
    assert (place.byte_start, place.byte_end) == (own.byte_start, own.byte_end)


def test_its_request_is_the_cover_s_but_for_its_text_and_its_purpose() -> None:
    client = StubClient(_silent(said(NOTHING)))
    reading_step(client, _document(paragraphs("Our Business", HELD)))
    first, last = client.requests[0], client.requests[-1]
    assert last.purpose == "reading.summary_vie" == SUMMARY.purpose
    assert last.messages[0].text == user_turn(f"Our Business\n{HELD}")
    same = {"messages": first.messages, "purpose": first.purpose}
    assert last.model_copy(update=same) == first


@pytest.mark.parametrize("structure", [(PLAIN,), ()], ids=["silent", "not listed"])
def test_an_unconfirmed_summary_is_the_company_s_answer_too(structure: tuple[str, ...]) -> None:
    script = _silent(said(_form("uses_one", "words that are not in it")))
    if not structure:
        del script[1]
    facts, asked = _run(_document(paragraphs(HELD), structure=structure), script)
    assert asked == tuple(kind for kind in FIVE if structure or kind != "corporate_structure")
    assert facts.vie == Unconfirmed(claimed="uses_one", reason="quote_not_found")
    assert facts.vie == facts.summary_vie


SPOKEN: dict[str, tuple[str, Answer]] = {
    "confirmed": (NONE_HELD, _form("has_none", NONE_HELD)),
    "unconfirmed": (PLAIN, _form("ended", "words that are not in it")),
}
SIDES = pytest.mark.parametrize("at", [0, 1], ids=["the cover", "the structure section"])


@SIDES
@pytest.mark.parametrize("how", SPOKEN)
def test_no_fifth_call_is_made_when_a_section_speaks(how: str, at: int) -> None:
    words, answer = SPOKEN[how]
    both = [paragraphs(words if n == at else PLAIN) for n in (0, 1)]
    read = statement(
        ("cover", "Cover", both[0]), ("summary", "Summary", paragraphs(HELD)),
        ("corporate_structure", "Structure", both[1]), titled("underwriting"), titled("experts"),
    )  # fmt: skip
    script = _silent()
    script[at] = said(answer)
    facts, asked = _run(read, script)
    assert asked == FOUR and facts.summary_vie == NEEDLESS
    assert facts.vie == (facts.cover_vie, facts.structure_vie)[at] and _others_are_right(facts)


@SIDES
@pytest.mark.parametrize("ending", ENDINGS)
def test_no_fifth_call_is_made_when_a_section_could_not_be_read(ending: str, at: int) -> None:
    given, reason = ENDINGS[ending]
    script = _silent()
    script[at] = given
    facts, asked = _run(_document(paragraphs(HELD)), script)
    assert asked == FOUR and facts.summary_vie == NEEDLESS
    assert facts.vie == FactNotRead(reason=reason)


def test_a_structure_section_listed_twice_might_have_spoken() -> None:
    script = _silent()
    del script[1]
    facts, asked = _run(_document(paragraphs(HELD), structure=(PLAIN, PLAIN)), script)
    assert "summary" not in asked and facts.summary_vie == NEEDLESS
    assert facts.vie == FactNotRead(reason="section_repeated")


LONG = "a" * 120_001
MARKER = "END SECTION TEXT"


@pytest.mark.parametrize("down", [False, True], ids=["provider up", "provider down"])
@pytest.mark.parametrize(
    ("lines", "reason"),
    [((), "no_summary"), (((PLAIN,),), "no_words"), (((PLAIN,), (PLAIN,)), "no_words"),
     (((PLAIN, LONG),), "no_words"), (((PLAIN, MARKER),), "no_words")],
    ids=["none listed", "one", "two", "too long", "a marker line"],
)  # fmt: skip
def test_a_summary_with_no_such_word_is_not_asked_about_whatever_else_is_true_of_it(
    lines: tuple[tuple[str, ...], ...], reason: str, down: bool
) -> None:
    script = _silent()
    if down:
        script[-1] = DOWN
    facts, asked = _run(_document(*(paragraphs(*each) for each in lines)), script)
    assert asked == FOUR and facts.summary_vie == SummaryNotAsked.model_validate({"reason": reason})
    assert facts.vie == NotStated()


UNSENT: dict[Unread, tuple[bytes, ...]] = {
    "section_too_long": (paragraphs(HELD, LONG),),
    "section_repeated": (paragraphs(HELD), paragraphs(HELD)),
    "marker_in_section": (paragraphs(HELD, MARKER),),
}


@pytest.mark.parametrize("reason", UNSENT)
def test_one_with_such_a_word_that_cannot_be_sent_is_never_not_stated(reason: Unread) -> None:
    facts, asked = _run(_document(*UNSENT[reason]), _silent())
    assert asked == FOUR
    assert facts.vie == facts.summary_vie == FactNotRead(reason=reason)


@pytest.mark.parametrize("ending", ENDINGS)
def test_a_call_that_gives_no_answer_is_the_company_s_reason(ending: str) -> None:
    given, reason = ENDINGS[ending]
    facts, asked = _run(_document(paragraphs(HELD)), _silent(given))
    assert asked == FIVE and _others_are_right(facts)
    assert facts.vie == facts.summary_vie == FactNotRead(reason=reason)


def test_nothing_is_asked_once_the_provider_is_down_and_it_is_not_a_silence() -> None:
    script = _silent()
    script[-1] = DOWN
    facts, asked = _run(_document(paragraphs(HELD)), script)
    assert asked == FOUR
    assert facts.vie == facts.summary_vie == FactNotRead(reason="provider_failed")


@pytest.mark.parametrize("words", ASKED_ONLY)
def test_in_the_third_case_each_answer_comes_out_as_the_check_gives_it(words: str) -> None:
    read = _document(paragraphs(PLAIN, words))
    facts, asked = _run(read, _silent(said(_form("uses_one", words))))
    assert asked == FIVE and facts.vie == Unconfirmed(claimed="uses_one", reason="words_missing")
    facts, asked = _run(read, _silent(said(NOTHING)))
    assert asked == FIVE and facts.vie == facts.summary_vie == NotStated()


def test_a_denial_about_other_companies_is_sent_and_its_silence_is_taken() -> None:
    facts, asked = _run(_document(paragraphs(PLAIN, OF_OTHERS)), _silent(said(NOTHING)))
    assert asked == FIVE and facts.vie == facts.summary_vie == NotStated()


@pytest.mark.parametrize("words", [HELD, THE_END, NONE_HELD], ids=["speaks", "an end", "denies"])
def test_a_silence_is_not_believed_when_the_summary_speaks(words: str) -> None:
    facts, asked = _run(_document(paragraphs(PLAIN, words)), _silent(said(NOTHING)))
    assert asked == FIVE
    assert facts.vie == facts.summary_vie == FactNotRead(reason="not_silent")


@pytest.mark.parametrize(
    ("words", "outcome"),
    [((PLAIN, PLAIN), NO_WORDS), ((PLAIN, HELD), FactNotRead(reason="section_repeated")),
     ((HELD, PLAIN), FactNotRead(reason="section_repeated")),
     ((HELD, HELD), FactNotRead(reason="section_repeated"))],
    ids=["neither", "only the second", "only the first", "both"],
)  # fmt: skip
def test_of_two_summaries_neither_is_picked(
    words: tuple[str, str], outcome: SummaryNotAsked | FactNotRead
) -> None:
    facts, asked = _run(_document(*map(paragraphs, words)), _silent())
    assert asked == FOUR and facts.summary_vie == outcome
    assert facts.vie == (NotStated() if outcome == NO_WORDS else outcome)


CANARY = "CANARY-9b1d We control Alder through contractual arrangements."


def test_no_text_of_the_summary_stands_in_an_error_a_log_or_a_printed_line(
    caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]
) -> None:
    caplog.set_level(logging.DEBUG)
    read = _document(paragraphs(CANARY))
    for given in (*(ending for ending, _ in ENDINGS.values()), said(NOTHING), DOWN):
        facts, asked = _run(read, _silent(given))
        assert asked == FIVE and "CANARY" not in f"{facts!r} {facts}"
    with pytest.raises(RecordingMissing) as raised:
        _run(read, _silent(RecordingMissing("ab" * 32, "reading.summary_vie")))
    with pytest.raises(InputValidationError) as refused:
        _run(_document(CANARY.encode() + b"\xff"), _silent())
    assert (refused.value.field, refused.value.value) == ("body", "0001234567-26-000001")
    for error in (raised.value, refused.value):
        assert "CANARY" not in f"{error!r} {error} {error.__context__}"
    assert caplog.records == [] and capsys.readouterr() == ("", "")
