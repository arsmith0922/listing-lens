"""Version 2 of the reading rules for a VIE answer (D98). What may confirm an end is a shorter list
than what warns of one. Control over the management of a VIE is control over it. Having none now is
no word against an end, and control by owning shares is none against having no structure. Each rule
is shown with the words of the document that asked for it, made short, and with each of its own
words taken away. The other rules of version 2 are in test_reading_rules_2_firms."""

from __future__ import annotations

import pytest

from tests.test_vie_checks import CONTROL, ENDED, NONE, _vie

WE_ENDED = "In May 2023, we terminated the contractual arrangements with Alder."  # as Pony AI
REAL_ENDS = [  # and whether the sentence confirms the end as well
    (WE_ENDED, True),
    ("We have terminated the VIE Agreements.", True),
    ("By then we had terminated the VIE Agreement.", True),
    ("The VIE Agreements were terminated in 2023, and we may ask a court if it would help.", True),
    ("We controlled Alder through contractual arrangements until June 2023, when we terminated the "
     "contractual arrangements.", False),
    ("To remove any doubt as to whether we would be subject to the rules, we terminated the "
     "contractual arrangements in 2023.", False),
    ("Because regulators could disallow the structure, we terminated the contractual arrangements "
     "in 2023.", False),
    ("The Company terminated the contractual arrangements in 2023.", False),
    ("The contractual arrangements were all terminated in 2023.", False),
    ("The former VIEs were consolidated until 2023.", False),
    ("The former VIE structure gave us its profits.", False),
    ("Our former Beijing VIE is a branch today.", False),
    ("Our prior contractual arrangements gave us its profits.", False),
    ("Our prior contractual arrangement gave us its profits.", False),
    ("The previous VIE Agreements gave us its profits.", False),
    ("A former variable interest entity is a branch today.", False),
    ("The former variable interest entities are branches today.", False),
]  # fmt: skip


@pytest.mark.parametrize(("words", "confirms"), REAL_ENDS)
def test_a_real_end_refuses_every_other_answer(words: str, confirms: bool) -> None:
    for text in (f"{CONTROL} {words}", f"{words} {CONTROL}"):
        assert _vie(text, "uses_one", control=CONTROL) == "section_disagrees"
    assert _vie(f"{NONE} {words}", "has_none", none=NONE) == "section_disagrees"
    assert _vie(words, "not_stated") == "not_silent"
    assert _vie(words, "ended", ended=words) == ("confirmed" if confirms else "words_missing")


@pytest.mark.parametrize("word", ["we ", "terminated ", "contractual ", "arrangements "])
def test_an_end_by_the_company_needs_each_of_its_words(word: str) -> None:
    words = WE_ENDED.replace(word, "")
    assert words != WE_ENDED
    assert _vie(words, "ended", ended=words) == "words_missing"


ALL_OVER = "the contractual arrangements were terminated."
WE_DID = "we terminated the contractual arrangements."


@pytest.mark.parametrize(
    ("before", "cut", "reason"),
    [
        *(
            (before, cut, "section_disagrees")
            for before in (
                "We lose Alder if",
                "We keep Alder unless",
                "We keep Alder until",
                "A court will say whether",
                "It could be that",
                "It would be that",
                "It might be that",
                "Should a court say that",
                "We own less assuming",
                "We own less in case",
                "We own less in the event",
                "It may be that",
                "Our business would suffer if",
            )
            for cut in (ALL_OVER, WE_DID)
        ),
        ("The contractual arrangements may have", "been terminated by then.", "words_missing"),
        ("Our business would suffer if we", "terminated the VIE Agreements.", "words_missing"),
    ],
)
def test_a_supposed_end_confirms_nothing_and_is_still_a_warning(
    before: str, cut: str, reason: str
) -> None:
    """Whole, or cut to the words behind the one that supposes."""
    words = f"{before} {cut}"
    text = f"{CONTROL} {words}"
    assert _vie(text, "ended", ended=words) == "words_missing"
    assert _vie(text, "ended", ended=cut) == reason
    assert _vie(text, "uses_one", control=CONTROL) == "section_disagrees"


@pytest.mark.parametrize(
    "words",
    [
        "The contractual arrangements may be terminated by our WFOE.",
        "The VIE Agreements stay effective until terminated by both sides.",
        "The VIE Agreements stay effective unless terminated by both sides.",
        "The VIE Agreements give us nothing if terminated by both sides.",
        "The VIE Agreement is terminated at the discretion of our WFOE.",
        "The VIE Agreements are terminated at the discretion of our WFOE.",
        "We may lose Alder by the VIE Agreements being terminated.",
        "None of the contractual arrangements were terminated.",
        "We have not terminated the contractual arrangements.",
        "At no time had we terminated the contractual arrangements.",
        "We hold no former VIE.",
        "Prior to the contractual arrangements its founder held Alder.",
        "The lease of our former office was terminated.",
    ],
)
def test_the_terms_of_a_contract_and_a_denied_end_are_no_warning(words: str) -> None:
    for text in (f"{CONTROL} {words}", f"{words} {CONTROL}"):
        assert _vie(text, "uses_one", control=CONTROL) == "confirmed"
    assert _vie(words, "ended", ended=words) == "words_missing"


def test_an_end_of_other_companies_is_no_warning() -> None:
    words = "China-based companies terminated the contractual arrangements with their former VIEs."
    assert _vie(f"{CONTROL} {words}", "uses_one", control=CONTROL) == "confirmed"
    assert _vie(words, "not_stated") == "not_stated"


def test_an_end_is_confirmed_by_the_sentence_that_was_quoted_and_by_no_other() -> None:
    cut = "the contractual arrangements were terminated with Birch"
    text = f"We lose Birch if {cut}. {WE_ENDED}"
    assert _vie(text, "ended", ended=cut) == "section_disagrees"
    assert _vie(text, "ended", ended=WE_ENDED) == "confirmed"


MANAGED = "It has control over the management and receives the profits of the VIEs."  # as Jingrui


@pytest.mark.parametrize(
    "words",
    [
        MANAGED,
        MANAGED.replace("the VIEs", "our VIEs"),
        MANAGED.replace("the VIEs", "VIEs"),
        MANAGED.replace("the VIEs", "the VIE"),
        "It has control over the management of the VIE.",
        f"It has control over the management and {'x' * 39} of the VIE.",
    ],
)
def test_control_over_the_management_of_a_vie_is_control_over_it(words: str) -> None:
    assert _vie(words, "uses_one", control=words) == "confirmed"


@pytest.mark.parametrize(
    "words",
    [
        *(
            MANAGED.replace(word, "", 1)
            for word in ("control ", "over ", "the ", "management ", "of ", "VIEs")
        ),
        "It has no control over the management of the VIE.",
        "It has control over the management of any VIE.",
        "It has control over the management and the profits, all of the VIEs.",
        f"It has control over the management and {'x' * 40} of the VIE.",
    ],
)
def test_control_over_the_management_needs_each_of_its_words(words: str) -> None:
    assert words != MANAGED
    assert _vie(words, "uses_one", control=words) == "words_missing"


KEPT = "We control Birch through contractual arrangements that are in force."
OWNS = "We control and receive the economic benefits of Alder, if any, through equity ownership."


def test_having_none_now_is_no_word_against_an_end_and_a_kept_set_is() -> None:
    text = f"{KEPT} {ENDED} {NONE}"
    assert _vie(text, "ended", ended=ENDED, none=NONE) == "confirmed"  # as NIP Group
    assert _vie(text, "ended", ended=ENDED, control=KEPT) == "parts_disagree"
    assert _vie(text, "ended", ended=ENDED, control=KEPT, none=NONE) == "parts_disagree"
    assert _vie(f"{ENDED} {OWNS}", "ended", ended=ENDED, control=OWNS) == "parts_disagree"
    assert _vie(text, "uses_one", control=KEPT, ended=ENDED) == "parts_disagree"
    assert _vie(f"{KEPT} {NONE}", "uses_one", control=KEPT, none=NONE) == "parts_disagree"


def _beside(words: str, quote: str | None = None) -> str:
    """Having none, with these words in the section and in the control box."""
    return _vie(f"{NONE} {words}", "has_none", none=NONE, control=quote or words)


def test_control_by_shares_is_no_word_against_having_none() -> None:
    assert _beside(OWNS) == "confirmed"  # as Guitar Group
    assert _beside(f"{OWNS.removesuffix('.')}\nTotal") == "parts_disagree"
    assert _beside(f"{OWNS.removesuffix('.')}\nTotal", OWNS.removesuffix(".")) == "confirmed"
    assert _beside(OWNS, "receive the economic benefits of Alder") == "confirmed"  # a part of it
    assert _vie(f"{NONE} {OWNS}", "has_none", none=NONE, ended=OWNS) == "parts_disagree"


@pytest.mark.parametrize(
    "words",
    [
        "We direct the activities of Alder through powers of attorney given by its shareholders.",
        "We receive substantially all of the profits of Alder under a service agreement.",
        "We consolidate the results of Alder, although we own none of its shares.",
        "Alder is a variable interest entity of which we are the primary beneficiary.",
        "We control Alder through equity ownership held for us by our founder.",
        "We control Alder through equity ownership held for us by its nominee shareholders.",
        "We control Alder through equity ownership and a series of powers of attorney.",
        "Our founder holds Alder for us, and we control Birch through equity ownership.",
        "Our founder has shares, and we control Birch through equity ownership.",
        "We controlled Alder and all of its plants through equity ownership.",
        "We control Alder and all of its plants through ownership.",
        "We control Alder and all of its plants through our equity ownership.",
        *(
            f"We control Alder by {word} and through equity ownership."
            for word in ("a contract", "contracts", "an agreement", "agreements", "an arrangement",
                         "arrangements", "a nominee", "nominees", "a trust", "trusts", "a proxy",
                         "proxies", "others on our behalf", "what our founder holds for us",
                         "a VIE", "VIEs", "a variable interest", "variable interests")
        ),
    ],
)  # fmt: skip
def test_any_other_control_counts_against_having_none(words: str) -> None:
    assert _beside(words) == "parts_disagree"


def test_control_by_shares_is_read_in_every_whole_sentence_and_must_be_there() -> None:
    held = "Our founder holds Alder for us, and"
    cut = "control Birch through equity ownership."
    assert _beside(f"{held} we {cut}", cut) == "parts_disagree"
    assert _beside(f"{OWNS} It runs well.") == "parts_disagree"
    assert _beside(OWNS, OWNS.replace("Alder", "Birch")) == "parts_disagree"  # stands nowhere
    assert _beside(OWNS, "through equity ownership") == "parts_disagree"  # too short to be found
