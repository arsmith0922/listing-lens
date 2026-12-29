"""Version 2 of the reading rules for the underwriters and the auditor (D98). "Severally and not
jointly" denies nothing. The lines of the auditor's quote are joined, and so are those of a section
where a silence about the auditor or the underwriters is weighed, and nowhere else. Every firm here
is made up. The rules for a VIE answer are in test_reading_rules_2."""

from __future__ import annotations

import pytest

from tests.test_fact_checks import ACCOUNTANTS, _auditor, _commitment, _firms, _says

SHARED = "They are obligated, {}, to take and pay for all of the shares if any are taken."


@pytest.mark.parametrize(
    "words", ["severally and not jointly", "severally, and not jointly", "several and not joint"]
)
def test_a_promise_that_is_shared_is_not_denied(words: str) -> None:
    text = SHARED.format(words)  # the first as NIP Group
    assert _commitment(text, text, "firm_commitment") == "confirmed firm_commitment"
    assert _commitment(text) == "not_silent"


@pytest.mark.parametrize(
    "words",
    [
        "and not jointly",
        "severally not jointly",
        "severally and not",
        "severally and not joint",
        "severally and not jointlyx",
        "and not joint",
        "several not joint",
        "several and not",
        "several and not jointly",
        "several, and not joint",
        "unseverally and not jointly",
    ],
)
def test_a_not_outside_the_fixed_phrase_is_a_negator(words: str) -> None:
    text = SHARED.format(words)
    assert _commitment(text, text, "firm_commitment") == "words_missing"
    assert _commitment(text) == "not_stated"


@pytest.mark.parametrize(
    "text",
    [
        "They are not jointly obligated to take all of the shares if any are taken.",
        "They are not obligated, severally and not jointly, to take all of the shares if any are.",
        "They are obligated, severally and not jointly, and never to take all of it if any.",
    ],
)
def test_the_phrase_hides_no_other_negator(text: str) -> None:
    assert _commitment(text, text, "firm_commitment") == "words_missing"


LINES = f"The report of\nAlder LLP (which has\na note), an independent\n{ACCOUNTANTS[12:]}."


def _named(text: str, name: str = "Alder LLP") -> object:
    return _says(_auditor(text, text, name).auditor)


def test_an_auditor_is_read_over_the_printed_lines_of_its_quote() -> None:
    assert _named(LINES) == "confirmed Alder LLP"  # as SpaceX
    assert _named(
        f"Our accounts were audited\nby Alder\nBirch LLP, an {ACCOUNTANTS}.", "Alder Birch LLP"
    ) == ("confirmed Alder Birch LLP")
    for word in ("independent", "registered", "public", "accounting", "firm"):
        assert _named(LINES.replace(word, "")) == "words_missing"
    assert _named("Our accounts were audited by\nBirch LLP.\nAlder LLP is our lawyer.") == (
        "words_missing"
    )  # a sentence still ends at its full stop


def test_a_silence_is_weighed_with_the_lines_joined() -> None:
    assert _says(_auditor(LINES).auditor) == "not_silent"
    assert _says(_auditor("The accounts were audited\nby Alder LLP.").auditor) == "not_silent"
    assert _says(_auditor("The accounts were kept\nby Alder LLP.").auditor) == "not_stated"
    assert _firms("Alder LLC acts as\nrepresentative here.") == "not_silent"
    assert _firms("We sell the shares\nourselves.") == "not_stated"


def test_the_lines_are_joined_for_nothing_else() -> None:
    text = "Alder LLC keeps the money\nBirch LLC acts as representative\n"
    assert _firms(text, ("Alder LLC", "Alder LLC")) == ["not_shown_as_underwriter"]
    text = "They purchase all of the shares\nif any are taken."
    assert _commitment(text) == "not_stated"
    assert _commitment(text, text, "firm_commitment") == "words_missing"
