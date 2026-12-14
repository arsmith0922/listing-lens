"""The going-concern rules on built sentences (D87): a negated alleviation is existing doubt
(ruling 5a), an alleviation must be stated (ruling 6), the reaches are the shortest that read
every recorded and built sentence (ruling 5b, hypothetical 8 and negation 5), a clause ends a reach
(ruling 5), the negators are their own (ruling 4), words after the phrase never count, and a doubt
counts only about the company's own going concern (R5). A heading never counts, existing doubt
wins over an alleviation kept beside it (R6), and a document that cannot be read says why."""

from __future__ import annotations

from datetime import date

import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.warning import GoingConcernReading
from listinglens.reader import going_concern_words as w
from listinglens.reader import passage_words as pw
from listinglens.reader.going_concern import read_going_concern

CIK = Cik.parse(1841024)
FILING = AccessionNumber.parse("0001104659-22-038845")
ABOUT = "about our ability to continue as a going concern."


def _body(*paragraphs: str) -> bytes:
    return ("<html><body>" + "".join(f"<p>{p}</p>" for p in paragraphs) + "</body></html>").encode()


def read(
    *paragraphs: str, own_period: date | None = None, name: str = "x99.htm"
) -> GoingConcernReading:
    body = _body(*paragraphs)
    return read_going_concern(body, name, cik=CIK, accession=FILING, own_period=own_period)


def said(reading: GoingConcernReading) -> tuple[str | None, str | None]:
    return reading.outcome, reading.said_by


def _words_back(marker: str, count: int) -> str:
    """The marker count words before the phrase: the marker, fillers, then "raise"."""
    return f"Such events {marker} " + "x " * (count - 2) + f"raise substantial doubt {ABOUT}"


@pytest.mark.parametrize(
    ("sentence", "expected"),
    [
        ("Management's plans have not alleviated the substantial doubt about the Company's "
         "ability to continue as a going concern.", ("existing", "company")),
        ("The plan does not alleviate the substantial doubt about our ability to continue as a "
         "going concern.", ("existing", "company")),
        ("The substantial doubt about our ability to continue as a going concern has not been "
         "alleviated.", ("existing", "company")),
        ("The substantial doubt about our ability to continue as a going concern has been "
         "alleviated by the sponsor's commitment.", ("alleviated", None)),
        ("There can be no assurance that management's plans will alleviate the substantial "
         f"doubt {ABOUT}", ("existing", "company")),
        ("Management's plans are intended to alleviate the substantial doubt about the "
         "Company's ability to continue as a going concern.", ("existing", "company")),
        (_words_back("could", 8), ("hypothetical", None)),
        (_words_back("could", 9), ("existing", "company")),
        ("Management did not identify conditions that raise substantial doubt about the "
         "Company's ability to continue as a going concern.", ("negated", None)),
        ("Management did not identify any conditions that raise substantial doubt about the "
         "Company's ability to continue as a going concern.", ("existing", "company")),
        (f"There is no substantial doubt {ABOUT}", ("negated", None)),
        (f"There is substantial doubt {ABOUT[:-1]}, which could affect our listing.",
         ("existing", "company")),
        (f"Without additional financing there is substantial doubt {ABOUT}",
         ("existing", "company")),
        ("The Company has no revenue, which raises substantial doubt about its ability to "
         "continue as a going concern.", ("existing", "company")),
        ("We have not generated revenue, and these conditions raise substantial doubt "
         f"{ABOUT}", ("existing", "company")),
        (f"Our losses, which may continue, raise substantial doubt {ABOUT}",
         ("existing", "company")),
        ("There has been no revenue which raises substantial doubt about its ability to "
         "continue as a going concern.", ("existing", "company")),
        (f"We may need additional capital; these conditions raise substantial doubt {ABOUT}",
         ("existing", "company")),
        (f"Our plans may not succeed: these conditions raise substantial doubt {ABOUT}",
         ("existing", "company")),
        (f"Management's plans may alleviate the substantial doubt {ABOUT}",
         ("existing", "company")),
        ("The merger, if not completed, could seriously jeopardize our financial viability and "
         f"raise substantial doubt {ABOUT}", ("hypothetical", None)),
        (f"Our losses would raise substantial doubt {ABOUT}", ("hypothetical", None)),
        (f"Our losses may raise substantial doubt {ABOUT}", ("hypothetical", None)),
        ("Substantial doubt about the Company's ability to continue as a going concern exists "
         "when conditions and events indicate that it is probable that the Company will be "
         "unable to meet its obligations.", ("described", None)),
        ("There is substantial doubt about whether we can continue as a going concern.",
         ("existing", "company")),
        ("These factors raise substantial doubt about the Company ability to continue as a "
         "going concern.", ("existing", "company")),
        ("There is substantial doubt about an entity's ability to continue as a going concern.",
         ("no_doubt", None)),
        ("There is substantial doubt about its customer's ability to pay.", ("no_doubt", None)),
        ("These conditions raise substantial doubt about the Partnership's ability to continue "
         "as a going concern.", ("existing", "company")),
        ("These conditions raise substantial doubt about the Corporation\u2019s ability to "
         "continue as a going concern.", ("existing", "company")),
        ("There is substantial doubt about the borrower's ability to continue as a going "
         "concern.", ("no_doubt", None)),
        ("Substantial Doubt about the Company's Ability to Continue as a Going Concern",
         ("no_doubt", None)),
    ],
    ids=[
        "5a_have_not_alleviated", "5a_does_not_alleviate", "5a_has_not_been_alleviated",
        "has_been_alleviated", "6_no_assurance", "6_intended_to", "marker_at_8", "marker_at_9",
        "negator_at_5", "negator_at_6", "no_substantial_doubt", "marker_after_the_phrase",
        "4_without", "5_which", "5_comma", "5_which_may", "f1_which_alone",
        "f1_semicolon_alone", "f1_colon_alone", "f2_may_alleviate", "credit_suisse", "would",
        "may", "described", "whether_we", "the_company_ability", "an_entity", "a_customer",
        "f5_partnership", "f5_corporation", "f5_lower_case_borrower", "heading",
    ],
)  # fmt: skip
def test_each_rule_reads_its_built_sentence(
    sentence: str, expected: tuple[str | None, str | None]
) -> None:
    assert said(read(sentence)) == expected


def test_the_reaches_and_negators_are_the_measured_ones() -> None:
    assert (w.HYPOTHETICAL_REACH, w.NEGATION_REACH) == (8, 5)
    assert w.NEGATORS == ("no", "not", "nor", "none", "neither", "cannot")


def test_existing_doubt_anywhere_wins_and_keeps_the_alleviation_beside_it() -> None:
    """R6, L Catterton 2021's shape: the risk factor's doubt, and the MD&A's alleviation."""
    alleviated = (
        "Management concluded that there is substantial doubt about the Company's ability to "
        "continue as a going concern, however, the sponsor's commitment is alleviating the "
        "substantial doubt."
    )
    risk = "There is substantial doubt as to our ability to continue as a going concern."
    reading = read(alleviated, risk)
    assert said(reading) == ("existing", "company")
    assert reading.quote is not None and reading.quote.anchor_text.startswith("There is")
    assert reading.alleviation is not None and "alleviating" in reading.alleviation.anchor_text
    alone = read(alleviated)
    assert said(alone) == ("alleviated", None) and alone.alleviation is None


def test_a_mention_s_reason_follows_the_precedence() -> None:
    hypothetical = f"Our losses could raise substantial doubt {ABOUT}"
    described = (
        "Substantial doubt about our ability to continue as a going concern exists when "
        "conditions indicate it."
    )
    assert said(read(described, hypothetical)) == ("hypothetical", None)
    assert said(read(f"There is no substantial doubt {ABOUT}", described)) == ("negated", None)


def test_a_document_that_cannot_be_read_says_why() -> None:
    doubt = f"There is substantial doubt {ABOUT}"
    assert read(doubt, name="x.pdf").not_read == "not_text"
    assert read("Nothing about the books.").not_read == "no_phrase"
    assert read("In our opinion, the statements present fairly our position.").not_read == (
        "no_phrase"
    )
    found = read_going_concern(
        b"<p>Caf\xe9: there is substantial doubt.</p>", "x.htm", cik=CIK, accession=FILING,
        own_period=None,
    )  # fmt: skip
    assert found.not_read == "not_utf8"
    gap = (b"<i></i>" + b" " * 993) * 21
    many = (b"<p>substantial doubt</p>" + gap) * (pw.MAX_PASSAGES + 1)
    found = read_going_concern(many, "x.htm", cik=CIK, accession=FILING, own_period=None)
    assert found.not_read == "too_many_passages"
