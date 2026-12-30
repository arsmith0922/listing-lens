"""The summary's words and the check of its answer (D99): which of the 18 recorded summaries the
model is asked about, that the search misses nothing the checks would act on, that each of the ten
hand answers is confirmed and no other answer on its quote is, and that the summary's check changes
a silence and nothing else. The sentences of the third case are made up. No model is called."""

from __future__ import annotations

from collections.abc import Sequence
from functools import cache

import pytest

from listinglens.domain.reading import Confirmed, FactNotRead, NotStated, Unconfirmed, VieFact
from listinglens.domain.statement import SectionKind
from listinglens.reader import fact_words as w
from listinglens.reader.fact_forms import VieForm
from listinglens.reader.quote_search import Source, one_space, searchable
from listinglens.reader.quotes import Where, verify_passage
from listinglens.reader.sections import section_text
from listinglens.reader.vie_checks import check_summary, check_vie
from listinglens.tools.statement_step import StatementRead
from tests.reading_scenario import THE_13, THE_FIVE, recorded_document
from tests.reading_support import DENIES, NAMES_ONE, SPEAKS, WARNS
from tests.summary_oracles import SUMMARIES, TOO_LONG, WORDS
from tests.test_reading_rules_2 import REAL_ENDS
from tests.test_vie_checks import WHERE

BOXES = {"uses_one": "control_quote", "ended": "ended_quote", "has_none": "none_quote"}
FILES = {
    **{name: f"whole_{document}.xz" for name, document in THE_13.items()},
    **{name: f"fresh_{document}.xz" for name, document in THE_FIVE.items()},
}
ASKED_ONLY = [  # the third case: each is asked about, and a silence about it is taken
    "We operate through a VIE structure.",
    "We conduct our business in China through a variable interest entity structure with Beijing "
    "Example.",
    "Our corporate structure involves a VIE structure.",
    "The PRC government has recently enhanced supervision over China-based companies listed "
    "overseas using a variable interest entity structure.",
]
OF_OTHERS = "The new rules also apply to China-based companies without a VIE structure."
THE_END = "The former VIE structure gave us its profits."  # a word of an end, and nothing speaks
UNNAMED = [  # what is not sent
    "We are offering our ordinary shares.",
    "We control our subsidiaries through equity ownership.",
    "We rely on a series of agreements with Beijing Example and its shareholders.",  # slips through
    "The agreement was terminated in 2023.",
    "Our views on the vied title, and an entity with a variable interest rate.",
]


@cache
def _text(name: str, kind: SectionKind) -> str | None:
    read = recorded_document(FILES[name])
    held = [each for each in read.sections.sections if each.kind == kind]
    assert len(held) <= 1
    return section_text(read.body, held[0]) if held else None


def _form(answer: str, **quotes: str) -> VieForm:
    return VieForm.model_validate({**dict.fromkeys(BOXES.values()), **quotes, "answer": answer})


def _source(read: StatementRead) -> Source:
    (own,) = (each for each in read.sections.sections if each.kind == "summary")
    held = read.sections
    where = Where(held.cik, held.accession_no, held.document_name)
    return Source(where, own.label, (own.byte_start, own.byte_end))


def _real(name: str, answer: str, **quotes: str) -> VieFact:
    text = _text(name, "summary")
    assert text is not None
    source = _source(recorded_document(FILES[name]))
    return check_summary(_form(answer, **quotes), searchable(text), source)


def _made(text: str, answer: str, **quotes: str) -> VieFact:
    source = Source(WHERE, "Summary", (0, len(text)))
    return check_summary(_form(answer, **quotes), searchable(text), source)


def _acted_on(sentences: Sequence[str]) -> bool:
    """Whether the checks would break a silence, take a denial or see an end in any of these."""
    return w.speaks(sentences) or w.says(sentences, w.OVER) or any(map(w.clean_denial, sentences))


@pytest.mark.parametrize("name", list(WORDS))
def test_each_recorded_summary_is_asked_about_or_not_as_written_by_hand(name: str) -> None:
    text = _text(name, "summary")
    assert text is not None and (len(text) > 120_000) == (name in TOO_LONG)
    sentences = w.sentences_of(text)
    denied = any(w.clean_denial(s) and not w.about_others(s) for s in sentences)
    found = "speaks" if w.speaks(sentences) else "denies" if denied else "no_words"
    assert found == WORDS[name] and w.names_it(text) == (found != "no_words")
    if found != "no_words":
        assert _real(name, "not_stated") == FactNotRead(reason="not_silent")


def test_twelve_are_asked_about_and_ten_of_them_fit() -> None:
    asked = [name for name, found in WORDS.items() if found != "no_words"]
    assert len(WORDS) == 18 and len(asked) == 12
    assert set(asked) - set(TOO_LONG) == set(SUMMARIES) and len(SUMMARIES) == 10


def test_the_search_misses_no_text_that_the_checks_would_act_on() -> None:
    kinds: tuple[SectionKind, ...] = ("cover", "corporate_structure", "summary")
    texts = [text for name in FILES for kind in kinds if (text := _text(name, kind)) is not None]
    made = [*SPEAKS, *DENIES, *WARNS, *NAMES_ONE, *(words for words, _ in REAL_ENDS), *ASKED_ONLY,
            OF_OTHERS, THE_END, *UNNAMED]  # fmt: skip
    seen = acted = 0
    for text in (*texts, *made):
        sentences = w.sentences_of(text)
        for whole, held in ((text, sentences), *((one, (one,)) for one in sentences)):
            seen += 1
            if _acted_on(held):
                acted += 1
                assert w.names_it(whole), whole[:200]
    assert len(texts) == 18 + 14 + 18 and seen > 18_000 and acted > 600


@pytest.mark.parametrize("words", [*SPEAKS, *DENIES, *WARNS, *NAMES_ONE, *ASKED_ONLY, OF_OTHERS,
                                   THE_END, "Alder is the primary\nbeneficiary of it.",
                                   "They hold a variable\n  interest entity."])  # fmt: skip
def test_any_name_or_word_of_control_is_found_whoever_the_sentence_is_about(words: str) -> None:
    assert w.names_it(words) and w.names_it(f"We sell tea.\n{words}\nWe sell cake.")


@pytest.mark.parametrize("words", UNNAMED)
def test_a_text_with_none_of_them_is_not_asked_about(words: str) -> None:
    assert not w.names_it(words)


@pytest.mark.parametrize("name", list(SUMMARIES))
def test_each_hand_answer_is_confirmed_and_no_other_answer_on_its_quote(name: str) -> None:
    answer, quote = SUMMARIES[name]
    fact = _real(name, answer, **{BOXES[answer]: quote})
    assert isinstance(fact, Confirmed) and fact.answer == answer
    (place,) = fact.citations
    read = recorded_document(FILES[name])
    assert one_space(place.anchor_text) == quote and verify_passage(read.body, place)
    (own,) = (each for each in read.sections.sections if each.kind == "summary")
    assert (place.section_label, place.byte_start, place.byte_end) == (
        own.label, own.byte_start, own.byte_end
    )  # fmt: skip
    for other in set(BOXES) - {answer}:
        for box in (BOXES[answer], BOXES[other]):
            assert isinstance(_real(name, other, **{box: quote}), Unconfirmed), (other, box)


@pytest.mark.parametrize("words", ASKED_ONLY)
def test_in_the_third_case_a_silence_is_taken_and_uses_one_is_not_confirmed(words: str) -> None:
    text = f"We sell tea.\n{words}"
    assert w.names_it(text) and _made(text, "not_stated") == NotStated()
    fact = _made(text, "uses_one", control_quote=words)
    assert fact == Unconfirmed(claimed="uses_one", reason="words_missing")


def test_a_denial_breaks_a_silence_only_when_it_is_about_this_company() -> None:
    assert w.clean_denial(OF_OTHERS) and w.about_others(OF_OTHERS)
    assert _made(OF_OTHERS, "not_stated") == NotStated()
    for words in DENIES:
        for text in (words, f"{OF_OTHERS}\n{words}"):
            assert _made(text, "not_stated") == FactNotRead(reason="not_silent")
        alone = check_vie(_form("not_stated"), searchable(words), Source(WHERE, "Cover", (0, 9)))
        assert alone == NotStated()  # what the cover's own check still takes


@pytest.mark.parametrize("words", [*SPEAKS, *WARNS, *NAMES_ONE, THE_END])
def test_words_of_the_structure_or_of_its_end_break_a_silence(words: str) -> None:
    assert _made(words, "not_stated") == FactNotRead(reason="not_silent")


def test_the_summary_s_check_changes_a_silence_and_nothing_else() -> None:
    changed = 0
    for words in (*SPEAKS, *DENIES, *WARNS, *NAMES_ONE, *ASKED_ONLY, OF_OTHERS, THE_END):
        held, source = searchable(words), Source(WHERE, "Summary", (0, len(words)))
        for answer in (*BOXES, "not_stated"):
            for quotes in ({}, *({box: words} for box in BOXES.values())):
                form = _form(answer, **quotes)
                plain, own = check_vie(form, held, source), check_summary(form, held, source)
                if plain != own:
                    changed += 1
                    assert (answer, plain) == ("not_stated", NotStated()) and words in DENIES
                    assert own == FactNotRead(reason="not_silent")
    assert changed == len(DENIES) and w.READING_RULES == "2"
