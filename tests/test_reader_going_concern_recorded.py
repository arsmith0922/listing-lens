"""The going-concern reader on every recorded document the going-concern search matched (D87):
each reading equals its oracle, written from the bytes before the reader existed (R1), every quote
and alleviation verifies on the body rebuilt from the recording (ruling 6), and every recorded
sentence that holds the doubt reads as its sentence oracle, so no recorded existing doubt reads as
hypothetical or negated (ruling 5b)."""

from __future__ import annotations

from collections import Counter
from datetime import date

import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.warning import GoingConcernReading
from listinglens.reader import going_concern_words as gw
from listinglens.reader import passage_words as pw
from listinglens.reader.going_concern import read_going_concern, read_sentences
from listinglens.reader.passage_text import read_passages
from listinglens.reader.quotes import verify_passage
from tests import warning_read_support as recorded
from tests.going_concern_oracles import ORACLES, GoingConcernOracle
from tests.going_concern_sentences import SENTENCES
from tests.warning_record_support import STEMS


def read(stem: str, filing: str, document: str) -> GoingConcernReading:
    return read_going_concern(
        recorded.body(stem, filing, document),
        document,
        cik=Cik.parse(STEMS[stem]),
        accession=AccessionNumber.parse(filing),
        own_period=recorded.own_period(stem, filing),
    )


def _id(oracle: GoingConcernOracle) -> str:
    return f"{oracle.stem}-{oracle.filing[-9:]}"


def test_the_oracles_cover_every_recorded_going_concern_document_once() -> None:
    found = {(o.stem, o.filing, o.document) for o in ORACLES}
    assert len(ORACLES) == len(found) == 30
    assert found == set(recorded.recorded("going_concern"))


@pytest.mark.parametrize("oracle", ORACLES, ids=_id)
def test_each_recorded_document_reads_as_its_oracle(oracle: GoingConcernOracle) -> None:
    reading = read(oracle.stem, oracle.filing, oracle.document)
    body = recorded.body(oracle.stem, oracle.filing, oracle.document)
    quote = reading.quote
    assert quote is not None and reading.not_read is None
    assert (reading.outcome, reading.said_by) == (oracle.outcome, oracle.said_by)
    assert (quote.byte_start, quote.byte_end) == (oracle.byte_start, oracle.byte_end)
    assert (quote.char_start, quote.char_end) == (oracle.start, oracle.end)
    assert quote.anchor_text == oracle.anchor and verify_passage(body, quote)
    assert quote.section_label == gw.GOING_CONCERN_SECTION
    beside = reading.alleviation
    if oracle.alleviation is None:
        assert beside is None
    else:
        assert beside is not None and verify_passage(body, beside)
        assert (beside.byte_start, beside.byte_end, beside.char_start, beside.char_end) == (
            oracle.alleviation[:4]
        )
        assert beside.anchor_text == oracle.alleviation.anchor


def _own_period(stem: str, filing: str) -> date | None:
    return recorded.own_period(stem, filing)


def test_every_recorded_doubt_sentence_reads_as_its_sentence_oracle() -> None:
    documents = {(o.stem, o.filing): o.document for o in ORACLES}
    read_as: dict[tuple[str, str, int, int], tuple[str, str | None]] = {}
    for (stem, filing), document in documents.items():
        passages = read_passages(recorded.body(stem, filing, document), pw.GOING_CONCERN_ANCHORS)
        assert not isinstance(passages, str)
        for found in read_sentences(passages, _own_period(stem, filing)):
            key = (stem, filing, found.passage.byte_start, found.sentence[0])
            read_as[key] = (found.kind, found.said_by)
    expected = {(s.stem, s.filing, s.passage, s.start): (s.kind, s.said_by) for s in SENTENCES}
    assert read_as == expected
    kinds = Counter(kind for kind, _ in expected.values())
    assert kinds == {
        "existing": 53,
        "earlier_report": 13,
        "other": 6,
        "described": 4,
        "alleviated": 2,
        "hypothetical": 2,
        "heading": 2,
    }
    assert "negated" not in kinds  # no recorded doubt is denied (ruling 5b)
