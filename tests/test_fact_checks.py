"""The checks on the underwriters, the commitment, the auditor and its location (D98). Every firm
and every sentence here is made up. The real sections are in test_facts_recorded, and what a name's
characters do is in test_fact_forms."""

from __future__ import annotations

import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.reading import (
    AuditorFacts,
    Confirmed,
    FactNotRead,
    NotStated,
    Unconfirmed,
    UnderwritingFacts,
)
from listinglens.reader.fact_checks import check_auditor, check_underwriting
from listinglens.reader.fact_forms import AuditorForm, NamedUnderwriter, UnderwritingForm
from listinglens.reader.quote_search import Source, searchable
from listinglens.reader.quotes import Where

WHERE = Where(Cik.parse(1), AccessionNumber.parse("0001234567-26-000002"), "f1.htm")
TABLE = "Alder Securities, LLC\t1,000\nBirch & Co.\t(2,500)\nTotal\t3,500\n"
FIRM = "The firms must purchase all of the shares if any are purchased."
BEST = "The firm will use its best efforts to sell the shares."
ACCOUNTANTS = "independent registered public accounting firm"


def _source(text: str) -> Source:
    return Source(WHERE, "Section", (0, len(text)))


def _underwriting(
    text: str, *firms: tuple[str, str], quote: str | None = None, commitment: str = "not_stated"
) -> UnderwritingFacts:
    form = UnderwritingForm.model_validate(
        {
            "underwriters": tuple(NamedUnderwriter(quote=q, name=n) for q, n in firms),
            "commitment_quote": quote,
            "commitment": commitment,
        }
    )
    return check_underwriting(form, searchable(text), _source(text))


def _auditor(
    text: str,
    quote: str | None = None,
    name: str | None = None,
    place_quote: str | None = None,
    place: str | None = None,
) -> AuditorFacts:
    form = AuditorForm(
        auditor_quote=quote, auditor=name, location_quote=place_quote, location=place
    )
    return check_auditor(form, searchable(text), _source(text))


def _says(fact: object) -> str | list[str]:
    """An outcome in a word: its answer, its reason or its status, and a list for each firm."""
    if isinstance(fact, tuple):
        return [str(_says(each)) for each in fact]
    if isinstance(fact, Confirmed):
        return f"confirmed {fact.answer}"
    if isinstance(fact, Unconfirmed | FactNotRead):
        return fact.reason
    assert isinstance(fact, NotStated)
    return fact.status


def _firms(text: str, *firms: tuple[str, str]) -> str | list[str]:
    return _says(_underwriting(text, *firms).underwriters)


def _commitment(text: str, quote: str | None = None, answer: str = "not_stated") -> object:
    return _says(_underwriting(text, quote=quote, commitment=answer).commitment)


def _pair(facts: AuditorFacts) -> tuple[object, object]:
    return _says(facts.auditor), _says(facts.location)


def test_a_firm_with_a_row_of_its_own_is_an_underwriter() -> None:
    first, second = "Alder Securities, LLC", "Birch & Co."
    held = _underwriting(TABLE, (first, first), (f"{second} (2,500)", second)).underwriters
    assert _says(held) == ["confirmed Alder Securities, LLC", "confirmed Birch & Co."]
    assert isinstance(held, tuple) and isinstance(held[1], Confirmed)
    assert held[1].citations[0].anchor_text == "Birch & Co.\t(2,500)"


def test_a_row_can_stand_on_two_lines_and_is_stored_with_one_space() -> None:
    name = "Alder, Birch Incorporated"
    held = _underwriting("Alder, Birch\nIncorporated\t1,000\n", (name, name)).underwriters
    assert isinstance(held, tuple) and isinstance(held[0], Confirmed)
    assert held[0].answer == name
    assert held[0].citations[0].anchor_text == "Alder, Birch\nIncorporated"


@pytest.mark.parametrize(
    "text",
    [
        "Alder Securities is our bank\n",
        "To Alder Securities 1,000\n",
        "Alder Securities2 1,000\nWe pay Alder Securities a fee.\n",
        "The money goes to Alder Securities.\nTotal\t1,000\n",
    ],
)
def test_a_name_with_other_letters_on_its_line_has_no_row(text: str) -> None:
    name = "Alder Securities"
    assert _firms(text, (name, name)) == ["not_shown_as_underwriter"]


@pytest.mark.parametrize(
    "role",
    [
        "Alder LLC is a representative of the firms.",
        "Alder LLC and Birch LLC are representatives for them.",
        "Alder LLC acts as representative.",
        "Alder LLC and Birch LLC act as the representatives.",
        "We signed an underwriting agreement with Alder LLC.",
        "Alder LLC is a joint underwriter for the offering.",
        "Alder LLC and Birch LLC are co-managers.",
        "Alder LLC is the sole book-running manager.",
        "Alder LLC is the bookrunner.",
        "Alder LLC is not a law firm but acts as representative.",
    ],
)
def test_a_firm_whose_sentence_gives_its_role_is_an_underwriter(role: str) -> None:
    assert _firms(role, ("Alder LLC", "Alder LLC")) == ["confirmed Alder LLC"]


@pytest.mark.parametrize(
    "text",
    [
        "Alder LLC does not act as representative of the firms.",
        "Alder LLC keeps the money. Birch LLC acts as representative of the firms.",
        "Alder LLC is the escrow agent.",
    ],
)
def test_a_firm_without_a_row_or_a_role_is_not_shown_as_one(text: str) -> None:
    assert _firms(text, ("Alder LLC", "Alder LLC")) == ["not_shown_as_underwriter"]


@pytest.mark.parametrize(
    ("quote", "name", "outcome"),
    [
        ("Cedar LLC", "Cedar LLC", "name_not_in_section"),
        ("Birch & Co.", "Alder Securities, LLC", "name_not_in_quote"),
        ("Alder Securities, LLC 9", "Alder Securities, LLC", "quote_not_found"),
        ("", "Alder Securities, LLC", "no_quote"),
        ("Alder Securities, LLC " * 14, "Alder Securities, LLC", "quote_too_long"),
        ("Alder Securities, LLC", "Alder Securities", "not_shown_as_underwriter"),
    ],
)
def test_a_firm_is_unconfirmed_for_one_reason(quote: str, name: str, outcome: str) -> None:
    held = _underwriting(TABLE, (quote, name)).underwriters
    assert isinstance(held, tuple) and isinstance(held[0], Unconfirmed)
    assert (held[0].claimed, held[0].reason) == (name, outcome)


def test_each_firm_is_judged_by_itself_and_keeps_its_place() -> None:
    good, bad = ("Birch & Co.", "Birch & Co."), ("Cedar LLC", "Cedar LLC")
    assert _firms(TABLE, good, bad) == ["confirmed Birch & Co.", "name_not_in_section"]
    assert _firms(TABLE, bad, good) == ["name_not_in_section", "confirmed Birch & Co."]


def test_an_empty_list_is_silence_only_when_no_role_is_named() -> None:
    assert _firms("We sell the shares ourselves.") == "not_stated"
    assert _firms("Alder LLC acts as representative.") == "not_silent"
    assert _firms("We have no underwriter for the offering.") == "not_silent"  # said, if denied


@pytest.mark.parametrize(
    ("words", "answer"),
    [
        ("We sell the shares on a firm commitment basis.", "firm_commitment"),
        ("We sell under a firm-commitment agreement now.", "firm_commitment"),
        (FIRM, "firm_commitment"),
        ("They must take and pay for all shares if they take any.", "firm_commitment"),
        ("They are not brokers but purchase all of it if any.", "firm_commitment"),
        ("If any are sold they purchase all of them if any remain.", "firm_commitment"),
        ("All of the firms purchase all of it if any.", "firm_commitment"),
        (BEST, "best_efforts"),
        ("This is a best-efforts offering of our shares.", "best_efforts"),
    ],
)
def test_a_commitment_is_confirmed_by_its_own_words(words: str, answer: str) -> None:
    assert _commitment(words, words, answer) == f"confirmed {answer}"
    other = "best_efforts" if answer == "firm_commitment" else "firm_commitment"
    assert _commitment(words, words, other) == "words_missing"


@pytest.mark.parametrize(
    "words",
    [
        "If any shares are sold, all of them must be purchased.",
        "The firm must sell the minimum number if any shares are sold.",
        "They purchase the shares if any are left after all.",
        "They do not purchase all of the shares if any are left.",
        "They purchase the shares. All are sold if any are.",
        "It is not a firm commitment of any kind.",
    ],
)
def test_other_words_are_no_firm_commitment(words: str) -> None:
    assert _commitment(words, words, "firm_commitment") == "words_missing"
    assert _commitment(words) == "not_stated"


def test_a_commitment_is_refused_when_the_section_says_the_other_one() -> None:
    both = f"{FIRM} {BEST}"
    assert _commitment(both, FIRM, "firm_commitment") == "section_disagrees"
    assert _commitment(both, BEST, "best_efforts") == "section_disagrees"


def test_a_quote_cut_behind_its_negator_is_refused() -> None:
    firm, best = "sold on a firm commitment basis.", "use their best efforts at all."
    assert _commitment(f"It is not {firm}", firm, "firm_commitment") == "section_disagrees"
    assert _commitment(f"They will not {best}", best, "best_efforts") == "section_disagrees"


def test_a_commitment_is_silent_only_when_the_section_is() -> None:
    assert _commitment("We sell the shares.") == "not_stated"
    assert _commitment(FIRM) == _commitment(BEST) == "not_silent"
    assert _commitment("We sell the shares.", "We sell the shares") == "not_silent"


@pytest.mark.parametrize(
    ("text", "outcome"),
    [
        ("Our accounts were audited by Alder LLP.", "confirmed Alder LLP"),
        (f"Alder LLP, an {ACCOUNTANTS}.", "confirmed Alder LLP"),
        (f"Alder LLP (\u201cAlder\u201d), as {ACCOUNTANTS}.", "confirmed Alder LLP"),
        (f"Alder LLP {ACCOUNTANTS}.", "confirmed Alder LLP"),
        (f"The report of Alder LLP, who is an {ACCOUNTANTS}.", "confirmed Alder LLP"),
        (f"The reports of Alder LLP, who is an {ACCOUNTANTS}.", "confirmed Alder LLP"),
        ("Our accounts were kept by Alder LLP.", "words_missing"),
        ("Our accounts were not audited by Alder LLP.", "words_missing"),
        ("The report of Alder LLP is on our oil.", "words_missing"),
        ("The report of Alder LLP is on our oil. We were audited by Birch.", "words_missing"),
        ("The accounts of Alder LLP were audited by Birch.", "words_missing"),
        ("We were not audited by Alder LLP but were audited by Birch.", "words_missing"),
        (f"Alder LLP hired an {ACCOUNTANTS}.", "words_missing"),
        ("We were audited by Alder LLP2 and Alder LLP was paid.", "words_missing"),
        (f"BigAlder LLP, an {ACCOUNTANTS}, hired Alder LLP.", "words_missing"),
        ("By Alder LLP.", "quote_too_short"),
    ],
)
def test_an_auditor_is_confirmed_by_the_words_that_say_so(text: str, outcome: str) -> None:
    assert _says(_auditor(text, text, "Alder LLP").auditor) == outcome


def test_no_auditor_is_silence_only_when_the_section_has_none_of_its_words() -> None:
    assert _says(_auditor("Birch LLP is our lawyer.").auditor) == "not_stated"
    assert _says(_auditor("It was not audited by Birch LLP.").auditor) == "not_silent"
    quoted = _auditor("Birch LLP is our lawyer.", "Birch LLP is our lawyer")
    assert _says(quoted.auditor) == "not_silent"


PLACES = (
    "Our accounts were audited by Alder LLP, Oxford, Ohio. The office of Alder LLP is in Oxford, "
    "Ohio. Its offices are in Oxford, Ohio. The address of Birch is Dover, Ohio. Cedar LLC, "
    "engineers, sits in Salem, Ohio."
)


@pytest.mark.parametrize(
    ("quote", "place", "outcome"),
    [
        ("The office of Alder LLP is in Oxford, Ohio.", "Oxford, Ohio", "confirmed Oxford, Ohio"),
        ("Its offices are in Oxford, Ohio.", "Oxford, Ohio", "confirmed Oxford, Ohio"),
        ("address of Birch is Dover, Ohio", "Dover, Ohio", "confirmed Dover, Ohio"),
        ("audited by Alder LLP, Oxford, Ohio", "Oxford, Ohio", "confirmed Oxford, Ohio"),
        ("Cedar LLC, engineers, sits in Salem, Ohio.", "Salem, Ohio", "words_missing"),
        ("Cedar LLC, engineers, sits in Salem", "Oxford, Ohio", "name_not_in_quote"),
        ("offices are in Oxford", "Oxford", "confirmed Oxford"),
        ("in Oxford, Ohio", "Oxford, Ohio", "quote_too_short"),
    ],
)
def test_a_location_needs_an_address_or_the_auditor(quote: str, place: str, outcome: str) -> None:
    facts = _auditor(PLACES, "audited by Alder LLP", "Alder LLP", quote, place)
    assert _pair(facts) == ("confirmed Alder LLP", outcome)


def test_the_name_of_an_auditor_that_is_not_confirmed_proves_no_location() -> None:
    quote = "audited by Alder LLP, Oxford, Ohio"
    facts = _auditor(PLACES, "The office of Alder LLP", "Alder LLP", quote, "Oxford, Ohio")
    assert _pair(facts) == ("words_missing", "words_missing")


def test_no_location_is_silence_only_when_the_section_has_no_address_and_no_quote() -> None:
    text = "Audited by Alder LLP."
    assert _says(_auditor(text).location) == "not_stated"
    assert _says(_auditor(text, place_quote=text).location) == "not_silent"
    for words in ("Its office is in Oxford.", "Its offices moved.", "It gave no address."):
        assert _says(_auditor(f"{text} {words}").location) == "not_silent"
