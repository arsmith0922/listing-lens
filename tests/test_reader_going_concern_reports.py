"""Whose words a doubt is in, and whether it is an earlier report (D87, ruling 5c): a doubt inside
an auditor's report, from its opinion to its tenure sentence or for want of one REPORT_REACH
characters (ruling 7), is the auditor's; any other is the company's, a management "present fairly"
starting no report. A report of a period more than 7 days before the filing's own is earlier,
a 6-K's own report never; and an outgoing auditor's report described within 2,000 characters
before the doubt is an earlier report."""

from __future__ import annotations

from datetime import date

import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.warning import GoingConcernReading
from listinglens.reader import going_concern_words as w
from listinglens.reader.going_concern import read_going_concern
from listinglens.reader.going_concern_reports import Report, report_of, reports
from listinglens.reader.passage_text import Passage
from listinglens.reader.quotes import passage_text
from listinglens.reader.sentences import sentence_spans

CIK = Cik.parse(1990446)
FILING = AccessionNumber.parse("0001683168-25-005173")
OWN = date(2024, 12, 31)
DOUBT = "These conditions raise substantial doubt about the Company's ability to continue as a "
DOUBT += "going concern."
TENURE = "We have served as the Company's auditor since 2021."
FILLER = "Management believes the statements present fairly the matters "


def opinion(period: str = "December 31, 2024") -> str:
    return (
        "In our opinion, the financial statements present fairly, in all material respects, the "
        f"financial position of the Company as of {period}, in conformity with accounting "
        "principles generally accepted in the United States of America."
    )


def _body(*paragraphs: str) -> bytes:
    return ("<html><body>" + "".join(f"<p>{p}</p>" for p in paragraphs) + "</body></html>").encode()


def read(*paragraphs: str, own_period: date | None = OWN) -> GoingConcernReading:
    body = _body(*paragraphs)
    return read_going_concern(body, "x10k.htm", cik=CIK, accession=FILING, own_period=own_period)


def said(reading: GoingConcernReading) -> tuple[str | None, str | None]:
    return reading.outcome, reading.said_by


def test_a_doubt_inside_a_report_is_the_auditor_s_and_after_its_tenure_the_company_s() -> None:
    assert said(read(opinion(), DOUBT, TENURE)) == ("existing", "auditor_report")
    assert said(read(opinion(), TENURE, f"Note 2. {DOUBT}")) == ("existing", "company")
    assert said(read(opinion(), f"Note 2. {DOUBT}")) == ("existing", "auditor_report")
    partnership = "We have served as the Partnership's auditors since 2019."
    assert said(read(opinion(), partnership, f"Note 2. {DOUBT}")) == ("existing", "company")


def test_a_management_present_fairly_starts_no_report() -> None:
    management = "Management believes that the financial statements present fairly our position."
    assert said(read(management, DOUBT)) == ("existing", "company")


def _spaced(distance: int) -> list[str]:
    """An opinion, fillers that keep one passage, and a doubt starting distance characters after
    the opinion starts, with no tenure sentence."""
    head = opinion()
    fillers = [FILLER + "x" * 900 + "."] * ((distance - len(head)) // 1000 - 1)
    used = len(head) + 1 + sum(len(f) + 1 for f in fillers)
    last = distance - used - 1
    fillers.append(FILLER + "x" * (last - len(FILLER) - 1) + ".")
    return [head, *fillers, DOUBT]


@pytest.mark.parametrize(
    ("distance", "who"), [(10_999, "auditor_report"), (11_001, "company")], ids=["in", "out"]
)
def test_a_report_with_no_tenure_runs_report_reach_characters(distance: int, who: str) -> None:
    paragraphs = _spaced(distance)
    body = _body(*paragraphs)
    text = passage_text(body, 0, len(body))
    assert text is not None and text.index("These conditions") - text.index("In our") == distance
    assert w.REPORT_REACH == 11_000
    assert said(read(*paragraphs)) == ("existing", who)


@pytest.mark.parametrize(
    ("period", "outcome"),
    [("December 24, 2024", "existing"), ("December 23, 2024", "earlier_report"),
     ("December 31, 2023", "earlier_report"), ("February 30, 2024", "existing")],
    ids=["7_days", "8_days", "a_year", "unreadable"],
)  # fmt: skip
def test_a_report_of_an_earlier_period_is_an_earlier_report(period: str, outcome: str) -> None:
    assert read(opinion(period), DOUBT, TENURE).outcome == outcome


def test_the_period_is_read_after_ended_when_no_as_of_date_is_given() -> None:
    ended = (
        "In our opinion, the financial statements present fairly, in all material respects, the "
        "results of its operations for the year ended December 31, 2022."
    )
    assert read(ended, DOUBT, TENURE).outcome == "earlier_report"


def test_a_6k_s_own_report_is_never_earlier_by_period() -> None:
    reading = read(opinion("December 31, 2020"), DOUBT, TENURE, own_period=None)
    assert said(reading) == ("existing", "auditor_report")


def test_a_doubt_belongs_to_the_report_it_lies_in() -> None:
    """A predecessor's report with the doubt, then the own report without one: earlier."""
    paragraphs = (
        opinion("December 31, 2023"), DOUBT, "We have served as the Company's auditor since 2019.",
        opinion(), TENURE,
    )  # fmt: skip
    assert read(*paragraphs).outcome == "earlier_report"
    own_doubt = (opinion("December 31, 2023"), TENURE, opinion(), DOUBT, TENURE)
    assert said(read(*own_doubt)) == ("existing", "auditor_report")


def test_a_sentence_that_is_opinion_and_tenure_ends_no_report_of_its_own() -> None:
    """The first tenure sentence after the opinion ends its report, never the opinion itself."""
    both = f"{opinion()[:-1]}, and we have served as the Company's auditor since 2021."
    assert said(read(both, DOUBT, TENURE)) == ("existing", "auditor_report")
    assert said(read(both, TENURE, DOUBT)) == ("existing", "company")


FIRST, SECOND, THIRD = (Report(a, z, None) for a, z in ((10, 20), (20, 30), (40, 50)))


@pytest.mark.parametrize(
    ("at", "report"),
    [
        (0, None), (9, None),  # before the first opinion
        (10, None),  # the opinion itself
        (11, FIRST), (15, FIRST), (19, FIRST),  # inside, to its last character
        (20, None),  # its end, where the next opinion starts
        (21, SECOND), (29, SECOND), (30, None), (35, None), (40, None),
        (41, THIRD), (49, THIRD), (50, None), (99, None),  # and past the last
    ],
)  # fmt: skip
def test_a_place_is_in_the_report_it_lies_inside_and_no_other(
    at: int, report: Report | None
) -> None:
    assert report_of((FIRST, SECOND, THIRD), at) == report
    assert report_of((), at) is None


def _ends(*lines: str) -> list[int]:
    """Where each report of these lines ends: the number of the line that starts there, or the
    number of lines for the text's end."""
    text = "\n".join(lines)
    starts = [sum(len(line) + 1 for line in lines[:at]) for at in range(len(lines))]
    found = reports(Passage(0, len(text), text, tuple(sentence_spans(text))))
    assert [report.start for report in found] == [
        start for start, line in zip(starts, lines, strict=True) if line == opinion()
    ]
    return [[*starts, len(text)].index(report.end) for report in found]


def test_a_report_ends_at_the_first_tenure_sentence_after_its_opinion_and_before_the_next() -> None:
    own, note = opinion(), "Note 2 follows."
    assert _ends(own, note, TENURE, note) == [2]
    assert _ends(own, TENURE, note, TENURE) == [1]  # the first of two
    assert _ends(TENURE, own, note) == [3]  # one before the opinion ends nothing
    assert _ends(own, note, own, TENURE) == [2, 3]  # nor does one after the next opinion
    assert _ends(TENURE, own, TENURE, note, own, note, TENURE, TENURE) == [2, 6]
    assert _ends(TENURE, TENURE, note) == []


def _described(distance: int) -> list[str]:
    head = "KPMG's report did not contain any adverse opinion or disclaimer of opinion."
    gap = distance - (len(head) - head.index("adverse")) - 1 - 1 - DOUBT.index("substantial")
    return [head, "x" * gap, DOUBT]


@pytest.mark.parametrize(
    ("distance", "outcome"), [(2_000, "earlier_report"), (2_001, "existing")], ids=["in", "out"]
)
def test_an_outgoing_auditor_s_report_described_before_the_doubt_is_earlier(
    distance: int, outcome: str
) -> None:
    paragraphs = _described(distance)
    body = _body(*paragraphs)
    text = passage_text(body, 0, len(body))
    assert text is not None and text.index("substantial") - text.index("adverse") == distance
    assert w.ITEM_304_REACH == 2_000
    assert read(*paragraphs, own_period=None).outcome == outcome
