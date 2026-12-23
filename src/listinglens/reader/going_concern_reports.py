from __future__ import annotations

from bisect import bisect_left, bisect_right
from datetime import date
from typing import NamedTuple

from listinglens.reader import going_concern_words as w
from listinglens.reader.notice_words import MONTHS
from listinglens.reader.passage_text import Passage

# The auditors' reports in a passage (D87, ruling 5c): each runs from its opinion sentence, one
# that opens "In our opinion" and says the statements present fairly, to its tenure sentence
# ("served as the Company's auditor"), or for want of one REPORT_REACH characters, and never past
# the next opinion. A doubt sentence inside a report is the auditor's; any other is the company's.
# A report's period is the first date after "as of" in its opinion, else after "ended". The reports
# are in order and never overlap, and so are the sentences, so each is found by bisection.


class Report(NamedTuple):
    start: int  # the opinion sentence, in the passage's text
    end: int  # the tenure sentence, else the reach, never past the next opinion
    period: date | None


def _period(sentence: str) -> date | None:
    found = w.AS_OF.search(sentence) or w.ENDED.search(sentence)
    if found is None:
        return None
    try:
        return date(int(found.group(3)), MONTHS.index(found.group(1)) + 1, int(found.group(2)))
    except ValueError:
        return None


def reports(passage: Passage) -> tuple[Report, ...]:
    """The passage's auditors' reports, in order."""
    text = passage.text
    opinions = [
        (a, z)
        for a, z in passage.sentences
        if w.OPINION.match(text, a) and w.FAIRLY.search(text, a, z)
    ]
    tenures = [a for a, z in passage.sentences if w.TENURE.search(text, a, z)]
    found: list[Report] = []
    for at, (start, end) in enumerate(opinions):
        bound = opinions[at + 1][0] if at + 1 < len(opinions) else len(text)
        after = bisect_right(tenures, start)
        tenure = tenures[after] if after < len(tenures) else bound
        stop = tenure if tenure < bound else min(start + w.REPORT_REACH + 1, bound)
        found.append(Report(start, stop, _period(text[start:end])))
    return tuple(found)


def report_of(found: tuple[Report, ...], at: int) -> Report | None:
    """The report a sentence starting at this character lies in, if any."""
    before = bisect_left(found, at, key=lambda report: report.start)
    return found[before - 1] if before and at < found[before - 1].end else None


def earlier(report: Report, own_period: date | None) -> bool:
    """Whether the report is of a period more than the slack before the filing's own: an earlier
    report reprinted. A 6-K has no own period, and an unreadable period counts as the own."""
    if own_period is None or report.period is None:
        return False
    return (own_period - report.period).days > w.PERIOD_SLACK_DAYS


def quoted_report(text: str, at: int) -> bool:
    """Whether an outgoing auditor's report is described within the reach before the phrase."""
    return w.ITEM_304.search(text, max(at - w.ITEM_304_REACH, 0), at) is not None
