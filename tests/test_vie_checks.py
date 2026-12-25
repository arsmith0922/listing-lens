"""The checks on a section's VIE answer (D98): its own quote must pass, no other part may be given,
the section may not say the opposite, a sentence about other companies says nothing of this one,
and "not stated" is taken only from a section that is silent. Every sentence here is made up. The
real sections are in test_facts_recorded."""

from __future__ import annotations

import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.reading import Confirmed, FactNotRead, Unconfirmed
from listinglens.reader.fact_forms import VieForm
from listinglens.reader.quote_search import Source, searchable
from listinglens.reader.quotes import Where
from listinglens.reader.vie_checks import check_vie

WHERE = Where(Cik.parse(1), AccessionNumber.parse("0001234567-26-000002"), "f1.htm")
CONTROL = "We run the business of Alder through contractual arrangements."
ENDED = "In May 2024 all such contractual arrangements were terminated."
NONE = "We do not have a variable interest entity structure."
ONLY_ENDED = "We hold no contractual arrangements but they were terminated in May."
OTHER = "The new rules cover many firms and their annual reports."


def _vie(
    text: str,
    answer: str,
    control: str | None = None,
    ended: str | None = None,
    none: str | None = None,
) -> str:
    form = VieForm.model_validate(
        {"control_quote": control, "ended_quote": ended, "none_quote": none, "answer": answer}
    )
    fact = check_vie(form, searchable(text), Source(WHERE, "Cover", (0, len(text))))
    if isinstance(fact, Confirmed):
        assert fact.answer == answer and len(fact.citations) == 1
        return "confirmed"
    if isinstance(fact, Unconfirmed):
        assert fact.claimed == answer
    return fact.reason if isinstance(fact, Unconfirmed | FactNotRead) else fact.status


@pytest.mark.parametrize(
    "words",
    [
        CONTROL,
        "We hold it under one contractual arrangement with Alder.",
        "The VIE Agreements give us its profits.",
        "Alder is a variable interest entity of ours.",
        "Both firms are variable interest entities of ours.",
        "We are the primary beneficiary of Alder.",
        "We control the VIE from our office.",
        "We hold effective control over our VIE today.",
        "We control and receive the profits of the VIEs today.",
        "We do not own its shares but control the VIE.",
        "The structures are a variable interest entity (Alder) and a branch.",
    ],
)
def test_each_way_to_say_control_confirms_and_breaks_a_silence(words: str) -> None:
    assert _vie(f"{OTHER} {words}", "uses_one", control=words) == "confirmed"
    assert _vie(f"{OTHER} {words}", "not_stated") == "not_silent"


@pytest.mark.parametrize(
    "words",
    [
        "Some firms use a variable interest entity structure.",
        "Some firms use variable interest entity structures.",
        "Some firms use a variable interest entity (\u201cVIE\u201d) structure.",
        'Some firms use variable interest entity ("VIE") structures.',
        "We control a video business through our own subsidiary.",
        "We are not the primary beneficiary of Alder.",
        "We never had control over any VIE.",
    ],
)
def test_other_words_say_nothing_of_control(words: str) -> None:
    assert _vie(words, "uses_one", control=words) == "words_missing"
    assert _vie(words, "not_stated") == "not_stated"


@pytest.mark.parametrize(
    "others",
    [
        "The rules cover companies listed overseas",
        "The rules cover companies based in China",
        "The rules cover China-based companies",
        "The rules cover companies with contractual arrangements",
    ],
)
def test_a_sentence_about_other_companies_never_counts(others: str) -> None:
    control = f"{others} that hold a variable interest entity."
    ended = f"{others} whose contractual arrangements were terminated."
    none = f"{others} with no variable interest entity."
    assert _vie(control, "uses_one", control=control) == "words_missing"
    assert _vie(ended, "ended", ended=ended) == "words_missing"
    assert _vie(none, "has_none", none=none) == "words_missing"
    assert _vie(f"{control} {ended} {none}", "not_stated") == "not_stated"
    assert _vie(f"{control} {ended} {NONE}", "has_none", none=NONE) == "confirmed"


def test_a_quote_cut_from_a_sentence_about_other_companies_never_counts() -> None:
    text = f"The rules cover companies listed overseas with no variable interest entity. {CONTROL}"
    assert _vie(text, "has_none", none="with no variable interest entity") == "words_missing"
    text = f"China-based companies may hold a variable interest entity. {CONTROL}"
    cut = "hold a variable interest entity"
    assert _vie(text, "uses_one", control=cut) == "words_missing"
    assert _vie(text, "uses_one", control=CONTROL) == "confirmed"  # the next sentence is its own
    text = f"{CONTROL} China-based companies may do so."
    assert _vie(text, "uses_one", control=CONTROL) == "confirmed"  # and so is the one before


@pytest.mark.parametrize("verb", ["was", "were", "have been"])
def test_an_end_is_confirmed_by_the_end_of_the_contracts(verb: str) -> None:
    for contracts in ("The contractual arrangement", "The VIE Agreement"):
        words = f"{contracts} {verb} terminated in May."
        assert _vie(f"{CONTROL} {words}", "ended", ended=words) == "confirmed"
        assert _vie(words, "not_stated") == "not_silent"


@pytest.mark.parametrize(
    "words",
    [
        "The lease of our office was terminated.",
        "Our contractual arrangements were not terminated.",
        "We have contractual arrangements. The lease was terminated.",
        "The contractual arrangements may be terminated by either side.",
    ],
)
def test_other_words_say_nothing_of_an_end(words: str) -> None:
    assert _vie(words, "ended", ended=words) == "words_missing"


def test_a_quote_cut_behind_its_negator_is_refused() -> None:
    cut = "the contractual arrangements were terminated."
    assert _vie(f"None of {cut}", "ended", ended=cut) == "section_disagrees"
    cut = "the primary beneficiary of Alder."
    assert _vie(f"We are not {cut}", "uses_one", control=cut) == "section_disagrees"


def test_an_end_anywhere_in_the_section_refuses_uses_one() -> None:
    for text in (f"{CONTROL} {ENDED}", f"{ENDED} {CONTROL}"):
        assert _vie(text, "uses_one", control=CONTROL) == "section_disagrees"
        assert _vie(text, "ended", ended=ENDED) == "confirmed"


@pytest.mark.parametrize(
    "words",
    [
        NONE,
        "We have never had a VIE of any kind.",
        "There is no variable interest entity or other arrangement.",
        "We operate without contractual arrangements with any firm.",
        "We hold neither a VIE nor a branch there.",
        "We own it all, nor would we want a VIE there.",
        "We cannot hold a VIE under our own rules.",
        "None of us holds a VIE in any place.",
    ],
)
def test_having_none_is_confirmed_by_a_denial(words: str) -> None:
    assert _vie(f"{OTHER} {words}", "has_none", none=words) == "confirmed"


@pytest.mark.parametrize(
    "words",
    [
        "We hold our subsidiaries directly and own all of them.",
        "We do not own any shares in the VIE itself.",
        "We do not own any shares in our VIE itself.",
        "We do not own any shares in our consolidated VIE.",
        "The law does not speak of its VIE, or of each VIE.",
        "The law does not speak of such VIE, or of these contractual arrangements.",
        "Some firms use a VIE structure and we do not.",
        "We have no office there. A VIE structure is common.",
    ],
)
def test_other_words_are_no_denial(words: str) -> None:
    assert _vie(words, "has_none", none=words) == "words_missing"


SPEAKS = [  # as VIE companies write it, each with a negator that denies something else
    "As a holding company with no material operations of its own, Example conducts a substantial "
    "majority of its operations through a variable interest entity, or the VIE, in China.",
    "As a holding company with no material operations of our own, we conduct our business through "
    "contractual arrangements with a variable interest entity.",
    "We are not a Chinese operating company, and our operations are conducted through a variable "
    "interest entity.",
    "Because we do not own any equity in it, we control the VIE through a series of contractual "
    "arrangements.",
    "Without owning any equity, we receive the economic benefits of a VIE through contractual "
    "arrangements.",
    "Example, a holding company with no material operations, conducts its business through a "
    "variable interest entity.",
    "We are a holding company with no operations of our own and conduct our business through "
    "contractual arrangements with an operating company.",
    "We do not hold any equity interests in it and control it only through contractual "
    "arrangements.",
    "We are not a Chinese operating company but a Cayman Islands holding company with operations "
    "conducted through contractual arrangements with a variable interest entity.",
]
DENIES = [
    "We do not conduct any of our operations through contractual arrangements with a variable "
    "interest entity.",
    "We do not have, nor have we ever had, a variable interest entity (\u201cVIE\u201d) structure.",
    "We conduct our business through our subsidiaries, and we do not have a VIE.",
    "There is no variable interest entity or other arrangement of that kind.",
    "Neither we nor any of our subsidiaries has entered into contractual arrangements with a "
    "variable interest entity.",
    "We have never controlled a VIE through contractual arrangements.",
]


@pytest.mark.parametrize("words", SPEAKS)
def test_a_negator_that_denies_something_else_leaves_control_said(words: str) -> None:
    assert _vie(words, "uses_one", control=words) == "confirmed"
    assert _vie(words, "has_none", none=words) in ("words_missing", "section_disagrees")
    assert _vie(words, "not_stated") == "not_silent"


@pytest.mark.parametrize("words", DENIES)
def test_a_denial_of_the_structure_is_never_control(words: str) -> None:
    assert _vie(words, "has_none", none=words) == "confirmed"
    assert _vie(words, "uses_one", control=words) == "words_missing"


def test_having_none_is_refused_when_the_section_speaks_of_contracts() -> None:
    assert _vie(f"{NONE} {CONTROL}", "has_none", none=NONE) == "section_disagrees"
    assert _vie(f"{NONE} {ONLY_ENDED}", "has_none", none=NONE) == "section_disagrees"


@pytest.mark.parametrize("answer", ["uses_one", "ended", "has_none"])
def test_a_second_part_leaves_any_answer_unconfirmed(answer: str) -> None:
    own = {"uses_one": "control", "ended": "ended", "has_none": "none"}[answer]
    text = {"uses_one": CONTROL, "ended": f"{CONTROL} {ENDED}", "has_none": NONE}[answer]
    quotes = {"control": CONTROL, "ended": ENDED, "none": NONE}
    assert _vie(text, answer, **{own: quotes[own]}) == "confirmed"
    for other in quotes.keys() - {own}:
        assert _vie(text, answer, **{own: quotes[own], other: quotes[other]}) == "parts_disagree"


def test_an_answer_with_no_quote_or_one_not_found_is_unconfirmed() -> None:
    assert _vie(CONTROL, "uses_one") == "no_quote"
    assert _vie(CONTROL, "uses_one", control="We run the business of Birch") == "quote_not_found"
    assert (
        _vie(CONTROL, "uses_one", control="through contractual arrangements") == "quote_too_short"
    )


def test_an_end_alone_breaks_a_silence() -> None:
    assert _vie(ONLY_ENDED, "uses_one", control=ONLY_ENDED) == "words_missing"  # no plain control
    assert _vie(ONLY_ENDED, "not_stated") == "not_silent"


@pytest.mark.parametrize("part", ["control", "ended", "none"])
def test_not_stated_with_a_quote_is_not_silent(part: str) -> None:
    assert _vie(OTHER, "not_stated") == "not_stated"
    assert _vie(OTHER, "not_stated", **{part: OTHER}) == "not_silent"
