"""The auditor-change rules on built documents (D87): each word, ruling 4's ratification, the
retelling window of 90 days (ruling 2), who ended the engagement from the deciding sentence, a
letter in an exhibit never deciding while a cover's change does (ruling 3), an exhibit that never
announces, headings, the recorded traps, the unread reasons, and a filing read on past a cover that
only points at its exhibit (ruling 1)."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.warning import AuditorReading, filing_auditor
from listinglens.reader import passage_words as pw
from listinglens.reader.auditor import Role, read_auditor_change

CIK = Cik.parse(1808110)
FILING = AccessionNumber.parse("0001213900-24-085560")
FILED = date(2024, 10, 4)
FIRM = "independent registered public accounting firm"


def _body(*paragraphs: str) -> bytes:
    return ("<html><body>" + "".join(f"<p>{p}</p>" for p in paragraphs) + "</body></html>").encode()


def read(
    *paragraphs: str, role: Role = "cover", filed: date = FILED, name: str = "x6k.htm"
) -> AuditorReading:
    body = _body(*paragraphs)
    return read_auditor_change(body, name, cik=CIK, accession=FILING, filed=filed, role=role)


def said(reading: AuditorReading) -> tuple[str | None, str | None]:
    return reading.outcome, reading.ended_by


def _on(days: int) -> str:
    told = FILED - timedelta(days=days)
    return f"On {told:%B} {told.day}, {told.year}"


@pytest.mark.parametrize(
    ("sentence", "expected"),
    [
        (f"The shareholders ratified the appointment of Enrome LLP as the Company's {FIRM} "
         "to replace Marcum Asia.", ("ratification", None)),
        (f"The shareholders ratified the appointment of Enrome LLP as the Company's {FIRM}, "
         "and the Company dismissed Marcum Asia.", ("change", "dismissed")),
        (f"The Company dismissed its {FIRM}.", ("change", "dismissed")),
        ("The Company's auditor resigned on its own initiative.", ("change", "resigned")),
        ("The Company accepted the resignation of its auditor.", ("change", "resigned")),
        ("Our auditor will decline to stand for re-appointment.", ("change", "resigned")),
        ("HTL declined to stand for re-election as the Company's auditor.", ("change", "resigned")),
        ("Prouden LLP succeeded HTL LLP as the Company's auditor.", ("change", "not_stated")),
        ("BDO succeeds CZD, the Company's previous auditor.", ("change", "not_stated")),
        ("The Company replaced its independent accountants with X LLP.", ("change", "not_stated")),
        ("The auditor resigned after the Company dismissed it.", ("change", "not_stated")),
        ("Shareholders approved the re-appointment of X LLP as auditor.", ("ratification", None)),
        ("The Board may dismiss the Company's auditor at any time.", ("conditional", None)),
        ("If the shareholders vote against it, the Company dismisses its auditor.",
         ("conditional", None)),
        (f"As previously disclosed, the Company dismissed its {FIRM}.", ("retelling", None)),
        (f"{_on(90)}, the Company dismissed its {FIRM}.", ("change", "dismissed")),
        (f"{_on(91)}, the Company dismissed its {FIRM}.", ("retelling", None)),
        ("The auditor's report is not attached.", ("no_change", None)),
        (f"{_on(5)}, X LLP notified the Company of its decision not to stand for re-appointment "
         f"as the Company's {FIRM}.", ("change", "resigned")),
        (f"{_on(5)}, the Company announced that X LLP will not seek re-election as the Company's "
         "auditor.", ("change", "resigned")),
        (f"{_on(5)}, X LLP informed the Company that it decided not to seek reappointment as the "
         "Company's auditor.", ("change", "resigned")),
        (f"{_on(5)}, the Board resolved not to re-appoint X LLP as the Company's auditor and "
         "appointed Y LLP.", ("change", "dismissed")),
        (f"{_on(5)}, the shareholders resolved not to re-elect X LLP as the Company's auditor.",
         ("change", "dismissed")),
        (f"{_on(5)}, the Company announced that X LLP will not be re-appointed as the Company's "
         "auditor.", ("change", "dismissed")),
        (f"{_on(5)}, X LLP was not re-elected as the Company's auditor.", ("change", "dismissed")),
        (f"{_on(5)}, the shareholders voted to re-appoint X LLP as the Company's auditor.",
         ("ratification", None)),
    ],
    ids=[
        "ruling4_ratify_replace", "ruling4_with_dismissed", "dismissed", "resigned",
        "resignation", "decline_to_stand", "declined_to_stand", "succeeded", "succeeds",
        "replaced_independent_accountants", "both_groups", "re_appointment", "may",
        "if", "previously_disclosed", "90_days", "91_days", "no_change",
        "r8_not_to_stand_for", "r8_not_seek_re_election", "r8_not_seek_re_appointment",
        "r8_not_to_re_appoint", "r8_not_to_re_elect", "r8_not_be_re_appointed",
        "r8_not_re_elected", "r8_voted_to_re_appoint",
    ],
)  # fmt: skip
def test_each_word_and_rule_reads_as_built(
    sentence: str, expected: tuple[str | None, str | None]
) -> None:
    assert said(read(sentence)) == expected


RETOLD, OWN = "January 2, 2024", "October 1, 2024"


@pytest.mark.parametrize(
    ("dates", "outcome"),
    [
        (f"dated {RETOLD}", "change"),  # no "on" before it
        (f"dated {RETOLD}, on {OWN},", "change"),
        (f"dated {OWN}, on {RETOLD},", "retelling"),
        (f"upon {RETOLD}", "change"),
        (f"upon {OWN} and on {RETOLD}", "retelling"),
        (f"on {OWN} and on {RETOLD}", "change"),  # the first of two
        (f"on {RETOLD} and on {OWN}", "retelling"),
        (f"on September 31, 2024 and on {RETOLD}", "change"),  # one that cannot be ends the search
    ],
)
def test_the_event_date_is_the_first_that_on_stands_right_before(dates: str, outcome: str) -> None:
    assert read(f"The Company, by a letter {dates} dismissed its {FIRM}.").outcome == outcome


def test_who_ended_it_comes_from_the_deciding_sentence_alone() -> None:
    reading = read(
        f"(i) {_on(14)}, X LLP, the {FIRM}, notified the Company of its decision to resign as "
        "the Company's auditor.",
        "(iv) Through that date, the date of dismissal, there were no disagreements with the "
        "auditor on any matter.",
    )
    assert said(reading) == ("change", "resigned")
    assert reading.quote is not None and "decision to resign" in reading.quote.anchor_text


def test_a_ratification_outranks_a_change_retold_beside_it() -> None:
    """AGM Group's proxies: a dismissal of 184 days before restated beside the ratification."""
    reading = read(
        f"{_on(184)}, the Company dismissed its {FIRM}, MaloneBailey, LLP.",
        f"The ratification of the appointment of JLKZ CPA LLP as the Company's {FIRM} is "
        "considered a routine matter.",
        role="release",
    )
    assert said(reading) == ("ratification", None)


def test_a_letter_decides_nothing_in_an_exhibit_and_a_cover_s_change_still_decides() -> None:
    """Ruling 3: the letter reading is an exhibit's alone."""
    paragraphs = (
        f"{_on(0)}, the Company dismissed its {FIRM}, X LLP.",
        "We have read the Company's statements and we agree with such statements.",
    )
    assert said(read(*paragraphs, role="cover")) == ("change", "dismissed")
    letter = read(*paragraphs, role="release")
    assert said(letter) == ("letter", None)
    assert letter.quote is not None and "we agree with such statements" in letter.quote.anchor_text


def test_an_exhibit_that_is_neither_the_cover_nor_a_release_never_announces() -> None:
    reading = read(f"The Company dismissed its {FIRM}.", role="other", name="ex10-4.htm")
    assert said(reading) == ("not_announcing", None)


ATTACHED = "The auditor's report is attached."


@pytest.mark.parametrize(
    ("sentence", "quoted"),
    [
        ("Dismissal of Independent Registered Public Accounting Firm", ATTACHED),
        ("Mr. Tao, an accountant, resigned as a director.", ATTACHED),
        ("The defendants filed a motion to dismiss the complaint.", ATTACHED),
        (
            "The claims against the auditor remain undismissed.",
            "The claims against the auditor remain undismissed.",
        ),
    ],
    ids=["heading", "an_accountant", "motion_to_dismiss", "undismissed"],
)
def test_a_heading_and_the_recorded_traps_are_no_change(sentence: str, quoted: str) -> None:
    """A heading never counts, a bare accountant is a person, and neither "motion to dismiss"
    nor "undismissed" names an auditor's dismissal."""
    reading = read(sentence, ATTACHED)
    assert said(reading) == ("no_change", None)
    assert reading.quote is not None and reading.quote.anchor_text == quoted


def test_a_document_that_cannot_be_read_says_why() -> None:
    assert read(f"The Company dismissed its {FIRM}.", name="x.pdf").not_read == "not_text"
    assert read("Nothing about the books.").not_read == "no_phrase"
    assert read("Mr. Tao, an accountant, resigned.").not_read == "no_phrase"
    body = b"<p>The Company dismissed its auditor, Caf\xe9 LLP.</p>"
    found = read_auditor_change(body, "x.htm", cik=CIK, accession=FILING, filed=FILED, role="cover")
    assert found.not_read == "not_utf8"
    gap = (b"<i></i>" + b" " * 993) * 21
    many = (b"<p>auditor</p>" + gap) * (pw.MAX_PASSAGES + 1)
    found = read_auditor_change(many, "x.htm", cik=CIK, accession=FILING, filed=FILED, role="cover")
    assert found.not_read == "too_many_passages"


def test_a_change_that_says_who_ended_it_is_quoted_before_one_that_does_not() -> None:
    reading = read(
        f"Firm B succeeds Firm A as the Company's {FIRM}.",
        f"{_on(3)}, the Company dismissed Firm A as its {FIRM}.",
    )
    assert said(reading) == ("change", "dismissed")
    assert reading.quote is not None and "dismissed Firm A" in reading.quote.anchor_text


def test_a_filing_reads_on_past_a_cover_that_only_points_at_its_exhibit() -> None:
    """Ruling 1, both documents read by the reader: the cover's only reference to the change is
    a sentence pointing at its EX-99.1, and the release, read next in rank order, decides."""
    cover = read("See Exhibit 99.1, a press release about the Company's auditor.")
    release = read(
        f"{_on(3)}, the Company dismissed its {FIRM}, X LLP.", role="release", name="x99-1.htm"
    )
    assert said(cover) == ("no_change", None) and said(release) == ("change", "dismissed")
    decided = filing_auditor([cover, release])
    assert decided == release and said(decided) == ("change", "dismissed")
