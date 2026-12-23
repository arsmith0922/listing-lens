"""The 6-K notice reading rules (D84, reading rules version 1) on built cases, each in the recorded
documents' own wording: the event sentence, the markers and openers, the day count, the event
date, the precedence, the Panel rule, R5's words, the reasons a document is unread, and the
quote's branches at the 300-character boundary."""

from __future__ import annotations

from datetime import date

import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.notice import NoticeReading
from listinglens.flags.forms import NOTICE_PHRASES
from listinglens.reader.notices import counted, phrase_pattern, read_notice

CIK = Cik.parse(1705402)
FILING = AccessionNumber.parse("0001234567-25-000001")
FILED = date(2025, 6, 10)
LETTER = "On June 5, 2025, the Company received a letter from Nasdaq notifying it that"
DEFICIENT = "it is not in compliance with the minimum bid price requirement"
NOTICE = f"{LETTER} {DEFICIENT}."
STEP = "On June 6, 2025, the Staff notified the Company that the Staff has determined to delist it."
REGAINED = (
    "On June 7, 2025, Nasdaq confirmed that the Company has regained compliance with the Rule."
)


def body(*sentences: str) -> bytes:
    return "".join(f"<p>{sentence}</p>" for sentence in sentences).encode()


def read(
    *sentences: str, filed: date = FILED, can: bool = True, name: str = "n.htm"
) -> NoticeReading:
    return read_notice(
        body(*sentences),
        name,
        cik=CIK,
        accession=FILING,
        filed=filed,
        phrases=NOTICE_PHRASES,
        announces=can,
    )


def outcome(*sentences: str, filed: date = FILED) -> str | None:
    return read(*sentences, filed=filed).outcome


MARKERS = (
    "if", "If", "unless", "until", "in the event", "should", "provided that", "may", "could",
    "would", "will provide", "there can be no assurance",
)  # fmt: skip


@pytest.mark.parametrize("marker", MARKERS)
def test_a_marker_before_the_decisive_words_makes_them_conditional(marker: str) -> None:
    assert outcome(f"{LETTER} {marker} {DEFICIENT}.") == "not_a_notice"
    assert outcome(f"{LETTER} {DEFICIENT}, {marker} it acts.") == "deficiency"


@pytest.mark.parametrize("marker", MARKERS)
def test_a_marker_that_touches_the_decisive_words_makes_them_conditional(marker: str) -> None:
    assert outcome(f"{LETTER} {marker}{DEFICIENT[6:]}.") == "not_a_notice"
    assert outcome(f"{LETTER} x{marker}{DEFICIENT[6:]}.") == "deficiency"  # no word by itself


def test_a_marker_counts_for_the_phrases_after_it_alone() -> None:
    two = "Nasdaq notified us: not in compliance, {} below compliance."
    for text, found in (
        (two.format("may be"), ["not in compliance"]),
        (two.format("May"), ["not in compliance", "below compliance"]),
        (two.replace(": not", ": ifnot"), ["below compliance"]),  # a word to the first alone
        ("If ever Nasdaq notified us: below compliance, it may act.", []),  # the first of two
        ("It may be that Nasdaq notified us: below compliance, if it acts.", []),
    ):
        assert [text[f.at : f.to] for f in counted(text, [(0, len(text))], FILED)] == found


def test_the_until_sentence_recorded_counts_its_extension() -> None:
    """AGM Group, 2020-04-01: "until" comes after the decisive words, so they count."""
    sentence = (
        "On March 26, the Company received an extension until July 29, 2020 to regain "
        "compliance with Listing Rules 5550(a)(3)."
    )
    assert outcome(sentence, "The minimum bid price is not at issue.") == "deficiency"


@pytest.mark.parametrize(
    "month",
    [
        "On May 16, 2025, the Company received a letter from Nasdaq notifying it that",
        "In May 2025 the Company received a letter from Nasdaq notifying it that",
        "NEW YORK, MAY 21, 2025 -- the Company received a letter from Nasdaq notifying it that",
    ],
)
def test_the_month_may_is_never_a_marker(month: str) -> None:
    assert outcome(f"{month} {DEFICIENT}.") == "deficiency"


@pytest.mark.parametrize(
    "opener", ["As previously disclosed", "As previously reported", "As previously announced"]
)
def test_an_opener_makes_the_sentence_a_retelling(opener: str) -> None:
    assert outcome(f"{opener}, {NOTICE[0].lower()}{NOTICE[1:]}") == "not_a_notice"


def test_an_event_dated_more_than_thirty_days_before_the_filing_is_a_retelling() -> None:
    def dated(day: str) -> str:
        return f"On {day}, the Company received a letter from Nasdaq notifying it that {DEFICIENT}."

    assert outcome(dated("May 11, 2025")) == "deficiency"  # 30 days
    assert outcome(dated("May 10, 2025")) == "not_a_notice"  # 31 days


def test_an_undated_sentence_is_never_a_retelling() -> None:
    undated = f"The Company received a letter from Nasdaq notifying it that {DEFICIENT}."
    assert outcome(undated, filed=date(2030, 1, 1)) == "deficiency"


def test_a_letter_s_own_date_after_dated_is_never_the_event_date() -> None:
    """DDC, 2025-02-19: "referenced in a NYSE letter dated April 23, 2024" is not the event."""
    sentence = (
        "The Company received a letter from Nasdaq dated January 2, 2024 notifying it that "
        f"{DEFICIENT}."
    )
    assert outcome(sentence) == "deficiency"


def test_a_date_that_cannot_be_leaves_the_sentence_undated() -> None:
    sentence = (
        f"On February 30, 2024, the Company received a letter from Nasdaq stating {DEFICIENT}."
    )
    assert outcome(sentence) == "deficiency"


def test_the_event_date_is_the_first_that_on_stands_right_before() -> None:
    old, new = "January 2, 2024", "June 5, 2025"
    retold = (f"dated {new} on {old}", f"upon {new} on {old}", f"on {old} and on {new}")
    fresh = (f"dated {old} on {new}", f"upon {old}", f"on {new} and on {old}")
    for dates in (*retold, *fresh, f"on June 31, 2025 and on {old}"):  # which cannot be
        found = outcome(f"Nasdaq notified the Company {dates} that {DEFICIENT}.")
        assert found == ("not_a_notice" if dates in retold else "deficiency"), dates


def test_the_precedence_a_step_then_a_deficiency_then_regained() -> None:
    assert outcome(NOTICE, STEP) == outcome(STEP, NOTICE) == "delisting_step"
    assert outcome(REGAINED, NOTICE) == outcome(NOTICE, REGAINED) == "deficiency"
    assert outcome(REGAINED, STEP) == "delisting_step"
    assert outcome(REGAINED, "The minimum bid price rule applies.") == "regained"


PANEL_CONDITION = (
    "Beijing, June 9, 2025 -- the Company today announced that the Nasdaq Hearings Panel issued a "
    "decision granting the Company's request for continued listing, subject to the condition "
    "that it meet the minimum bid price requirement."
)
PANEL_FOUND = (
    "The Company today announced that it received a letter from the Nasdaq advising that it has "
    "maintained compliance with the Listing Rules, as required by the decision issued by the "
    "Nasdaq Hearings Panel."
)


def test_the_panel_rule_a_condition_is_a_step_and_a_compliance_finding_is_regained() -> None:
    assert outcome(PANEL_CONDITION) == "delisting_step"  # AGM Group, 2025-06-09
    assert outcome(PANEL_FOUND, "The minimum bid price is met.") == "regained"  # 2025-10-14
    assert outcome(PANEL_FOUND.replace(".", ", subject to conditions."), "minimum bid price") == (
        "delisting_step"
    )
    no_finding = "The Hearings Panel issued a decision granting the minimum bid price request."
    assert outcome(no_finding) == "delisting_step"


def test_a_panel_condition_is_looked_for_in_every_panel_sentence() -> None:
    free = "Nasdaq said the Panel granted it time and the Hearings Panel issued a decision."
    held = free.replace(".", " subject to conditions.")
    assert outcome(free, free, REGAINED) == "regained"
    assert outcome(held, free, REGAINED) == outcome(free, held, REGAINED) == "delisting_step"


@pytest.mark.parametrize(
    "sentence",
    [
        "On June 5, 2025, Nasdaq granted the Company an extension to meet the minimum bid price.",
        "On June 5, 2025, the Company received a letter from Nasdaq notifying it that Nasdaq "
        "granted the Company an exception to meet the minimum bid price.",
        "On June 5, 2025, NYSE American notified the Company that it has accepted the Company's "
        "plan to regain compliance with its continued listing standards.",
        "However, on June 5, 2025, the Exchange approved our application to extend the date by "
        "which we must cure the minimum bid price deficiency.",
        "The Company received a letter from the NYSE notifying the Company that it is below "
        "compliance with the NYSE continued listing standard.",
        "On June 5, 2025, the Company received notice from NYSE American that the Company "
        "currently is below the Exchange's continued listing standards.",
    ],
)
def test_an_extension_an_exception_a_plan_and_the_nyse_wordings_are_deficiencies(
    sentence: str,
) -> None:
    assert outcome(sentence) == "deficiency"


def test_decisive_words_count_only_in_a_sentence_naming_an_exchange_and_an_event() -> None:
    assert outcome(f"The Company believes {DEFICIENT}.") == "not_a_notice"  # no party
    assert outcome(f"Nasdaq rules say {DEFICIENT}.") == "not_a_notice"  # no event verb


def test_only_a_document_that_can_announce_is_read_for_a_notice() -> None:
    reading = read(NOTICE, can=False)
    assert reading.outcome == "not_a_notice"
    assert reading.quote is not None and reading.quote.section_label == "Search match"


def test_the_reasons_a_document_is_unread() -> None:
    assert read("Nothing about the exchange.").not_read == "no_phrase"
    assert read(NOTICE, name="n.pdf").not_read == "not_text"
    bad = read_notice(
        b"\xff\xfe" + body(NOTICE), "n.htm", cik=CIK, accession=FILING, filed=FILED,
        phrases=NOTICE_PHRASES, announces=True,
    )  # fmt: skip
    assert (bad.not_read, bad.quote) == ("not_utf8", None)
    bom = read_notice(
        "\ufeff".encode() + body(NOTICE), "N.HTML", cik=CIK, accession=FILING, filed=FILED,
        phrases=NOTICE_PHRASES, announces=True,
    )  # fmt: skip
    assert bom.outcome == "deficiency"


def test_a_phrase_is_found_whatever_its_case_and_spacing_and_the_shortest_wins() -> None:
    reading = read("The Company met Nasdaq's Continued Listing Standards.")
    assert reading.quote is not None
    assert reading.quote.anchor_text == "The Company met Nasdaq's Continued Listing Standards."
    pattern = phrase_pattern(NOTICE_PHRASES)
    found = pattern.search("its continued listing standards")
    assert found is not None and found.group() == "continued listing standard"
    found = pattern.search("the Minimum  Bid	PRICE rule")
    assert found is not None and found.group() == "Minimum  Bid	PRICE"


FILL = "and the Company will keep working on its plans for the year ahead "  # 66 characters


def _quote(sentence: str) -> str:
    reading = read(sentence)
    assert reading.outcome == "deficiency" and reading.quote is not None
    return reading.quote.anchor_text


def test_a_sentence_of_three_hundred_characters_is_quoted_whole_and_one_more_is_not() -> None:
    head = f"{LETTER} {DEFICIENT} {FILL}".rstrip()
    whole = head + "x" * (299 - len(head)) + "."
    assert len(whole) == 300 and _quote(whole) == whole
    longer = head + "x" * (300 - len(head)) + "."
    assert len(longer) == 301 and _quote(longer) == head[: head.rindex(" ")]


def test_a_long_sentence_is_quoted_from_its_start_when_the_words_end_early() -> None:
    sentence = f"{NOTICE[:-1]}, {FILL * 5}".rstrip() + "."
    quote = _quote(sentence)
    assert sentence.startswith(quote) and 290 <= len(quote) <= 300
    assert sentence[len(quote)] == " "  # whole words


def test_a_long_sentence_is_quoted_to_its_end_when_the_words_are_in_its_last_300() -> None:
    sentence = f"{LETTER} {FILL * 4}{DEFICIENT} set forth in Nasdaq Listing Rule 5550(a)(2)."
    quote = _quote(sentence)
    assert sentence.endswith(quote) and len(quote) <= 300
    assert sentence[-len(quote) - 1] == " "  # whole words
    assert quote.endswith("Nasdaq Listing Rule 5550(a)(2).")


def test_otherwise_a_long_sentence_is_quoted_to_the_end_of_the_words() -> None:
    sentence = f"{LETTER} {FILL * 5}{DEFICIENT}, {FILL * 5}".rstrip() + "."
    quote = _quote(sentence)
    assert quote.endswith("not in compliance") and len(quote) <= 300
    start = sentence.index(quote)
    assert sentence[start - 1] == " " and sentence.count(quote) == 1


def test_a_suspension_alone_is_a_delisting_step() -> None:
    """Luckin's own wording of 2020-06-26, without its Form 25 clause."""
    hearing = "The Company had requested a hearing before the Nasdaq Hearings Panel."
    suspended = (
        "As a result, the Office of General Counsel of Nasdaq has notified the Company that the"
        " Company's shares will be suspended at the open of business on June 29, 2020."
    )
    assert outcome(hearing, suspended, filed=date(2020, 6, 26)) == "delisting_step"


def test_an_opener_counts_only_at_the_start_of_a_sentence() -> None:
    sentence = f"{LETTER} {DEFICIENT}, as previously announced in its share consolidation."
    assert outcome(sentence) == "deficiency"


def test_a_panel_condition_counts_in_any_case() -> None:
    heading = "Nasdaq Grants the Company Continued Listing on Nasdaq Subject to Conditions"
    assert outcome(heading, REGAINED) == "delisting_step"
