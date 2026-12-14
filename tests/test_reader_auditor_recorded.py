"""The auditor-change reader on every recorded document the auditor search matched (D87): each
reading equals its oracle, written from the bytes before the reader existed (R1), and every quote
verifies on the body rebuilt from the recording (ruling 6). A filing with a cover and an EX-99.1
is decided by its cover (ruling 1), and the dates of AGM Group's restated dismissals and of every
dated own change lie far from the retelling window on both sides (ruling 2)."""

from __future__ import annotations

from datetime import date

import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.warning import AuditorReading, filing_auditor
from listinglens.reader import auditor_words as aw
from listinglens.reader import notice_words as nw
from listinglens.reader import passage_words as pw
from listinglens.reader.auditor import read_auditor_change
from listinglens.reader.passage_text import read_passages
from listinglens.reader.quotes import verify_passage
from tests import warning_read_support as recorded
from tests.auditor_oracles import ORACLES, AuditorOracle
from tests.warning_record_support import STEMS

TWO_DOCUMENTS = (  # the filings recorded with a cover and an EX-99.1 (R2)
    ("aacg", "0001193125-23-180912"),
    ("cnfinance", "0001213900-24-106175"),
    ("cnfinance", "0001213900-26-119703"),
    ("luckin", "0001104659-22-045703"),
    ("ddc", "0001213900-24-074501"),
)
PROXIES = ("0001213900-19-018545", "0001213900-20-037881", "0001213900-21-060230",
           "0001213900-22-073203")  # fmt: skip


def read(stem: str, filing: str, document: str) -> AuditorReading:
    return read_auditor_change(
        recorded.body(stem, filing, document),
        document,
        cik=Cik.parse(STEMS[stem]),
        accession=AccessionNumber.parse(filing),
        filed=recorded.filed(stem, filing),
        role=recorded.role(stem, filing, document),
    )


def _id(oracle: AuditorOracle) -> str:
    return f"{oracle.stem}-{oracle.filing[-9:]}-{oracle.document[:14]}"


def test_the_oracles_cover_every_recorded_auditor_document_once() -> None:
    found = {(o.stem, o.filing, o.document) for o in ORACLES}
    assert len(ORACLES) == len(found) == 32
    assert found == set(recorded.recorded("auditor"))
    assert all(o.role == recorded.role(o.stem, o.filing, o.document) for o in ORACLES)


@pytest.mark.parametrize("oracle", ORACLES, ids=_id)
def test_each_recorded_document_reads_as_its_oracle(oracle: AuditorOracle) -> None:
    reading = read(oracle.stem, oracle.filing, oracle.document)
    quote = reading.quote
    assert quote is not None and reading.not_read is None
    assert (reading.outcome, reading.ended_by) == (oracle.outcome, oracle.ended_by)
    assert (quote.byte_start, quote.byte_end) == (oracle.byte_start, oracle.byte_end)
    assert (quote.char_start, quote.char_end) == (oracle.start, oracle.end)
    assert quote.anchor_text == oracle.anchor
    assert quote.section_label == aw.AUDITOR_SECTION
    assert verify_passage(recorded.body(oracle.stem, oracle.filing, oracle.document), quote)


@pytest.mark.parametrize(("stem", "filing"), TWO_DOCUMENTS, ids=[f[1] for f in TWO_DOCUMENTS])
def test_a_filing_with_a_cover_and_a_release_is_decided_by_its_cover(
    stem: str, filing: str
) -> None:
    """Ruling 1, shown on the bytes: the cover reads change, so the release is never needed; it
    is the outgoing auditor's letter, or the same change said the same way."""
    ranked = sorted(
        (o for o in ORACLES if (o.stem, o.filing) == (stem, filing)),
        key=lambda o: o.role != "cover",
    )
    readings = [read(stem, filing, o.document) for o in ranked]
    assert [o.role for o in ranked] == ["cover", "release"]
    cover, release = readings
    assert cover.outcome == "change" and filing_auditor(readings) == cover
    assert release.outcome == "letter" or (release.outcome, release.ended_by) == (
        "change",
        cover.ended_by,
    )


def _event(sentence: str) -> date | None:
    for found in nw.DATE.finditer(sentence):
        if nw.ON_BEFORE.search(sentence[: found.start()]):
            month = nw.MONTHS.index(found.group(1)) + 1
            return date(int(found.group(3)), month, int(found.group(2)))
    return None


def test_the_retelling_window_lies_far_from_both_recorded_groups() -> None:
    """Ruling 2: every dated own change is 0 to 22 days old, and the dismissals AGM Group's
    proxies restate are 184 to 973 days old, so 90 days stands far from both."""
    own = []
    for oracle in ORACLES:
        told = _event(oracle.anchor) if oracle.outcome == "change" else None
        if told is not None:
            own.append((recorded.filed(oracle.stem, oracle.filing) - told).days)
    assert sorted(own) == [0, 0, 3, 3, 3, 4, 6, 7, 9, 14, 22]
    restated = []
    for filing in PROXIES:
        document = next(o.document for o in ORACLES if o.filing == filing)
        passages = read_passages(recorded.body("agmh", filing, document), pw.AUDITOR_ANCHORS)
        assert not isinstance(passages, str)
        for passage in passages:
            for start, end in passage.sentences:
                sentence = passage.text[start:end]
                told = _event(sentence) if aw.DISMISSED.search(sentence) else None
                if told is not None and aw.AUDITOR.search(sentence):
                    restated.append((recorded.filed("agmh", filing) - told).days)
    assert restated == [184, 609, 973, 225]
    assert max(own) < aw.AUDITOR_RETELLING_DAYS == 90 < min(restated)
