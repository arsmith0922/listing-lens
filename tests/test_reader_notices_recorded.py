"""The 6-K notice reader on the 58 recorded documents (D84): each reads as D84's oracle addendum
wrote it by hand from the bytes, its quote the text at its span and found there exactly once by a
plain search. Only a press release or the cover can announce: a contract's representation about
the exchange reads as not_a_notice even when it names Nasdaq."""

from __future__ import annotations

from datetime import date

import pytest

from listinglens.domain.identifiers import AccessionNumber
from listinglens.domain.notice import NoticeReading
from listinglens.domain.search import FullTextHit
from listinglens.flags.forms import NOTICE_PHRASES
from listinglens.flags.notice_search import announces
from listinglens.reader.normalize import normalize
from listinglens.reader.notices import read_notice
from tests.conftest import EDGAR_FIXTURES_DIR
from tests.notice_oracles import AGM, NoticeOracle
from tests.notice_oracles_more import MORE
from tests.notice_record_support import COMPANIES

ORACLES = AGM + MORE
CIKS = {company.stem: company.cik for company in COMPANIES}


def body_of(oracle: NoticeOracle) -> bytes:
    name = f"notice_{oracle.stem}_{oracle.filing}_{oracle.document}"
    return (EDGAR_FIXTURES_DIR / name).read_bytes()


def read(
    oracle: NoticeOracle, body: bytes | None = None, *, can: bool | None = None
) -> NoticeReading:
    return read_notice(
        body_of(oracle) if body is None else body,
        oracle.document,
        cik=CIKS[oracle.stem],
        accession=AccessionNumber.parse(oracle.filing),
        filed=date.fromisoformat(oracle.filed),
        phrases=NOTICE_PHRASES,
        announces=oracle.announces if can is None else can,
    )


def oracle_of(filing: str, document: str) -> NoticeOracle:
    (only,) = [o for o in ORACLES if (o.filing, o.document) == (filing, document)]
    return only


def test_the_addendum_holds_every_recorded_document_once() -> None:
    assert len(ORACLES) == 58  # the 49 filings read and the 9 covers beside their exhibits
    assert len({(o.filing, o.document) for o in ORACLES}) == 58
    recorded = {p.name for p in EDGAR_FIXTURES_DIR.glob("notice_*")}
    assert recorded == {f"notice_{o.stem}_{o.filing}_{o.document}" for o in ORACLES}


@pytest.mark.parametrize("oracle", ORACLES, ids=lambda o: f"{o.stem}-{o.filing}-{o.document}")
def test_each_recorded_document_reads_as_its_oracle(oracle: NoticeOracle) -> None:
    reading = read(oracle)
    quote = reading.quote
    assert quote is not None
    assert (reading.outcome, reading.not_read) == (oracle.outcome, None)
    assert (quote.char_start, quote.char_end, quote.anchor_text) == (
        oracle.start,
        oracle.end,
        oracle.anchor,
    )
    text = normalize(body_of(oracle).decode("utf-8"), xml=False).text
    assert text.count(oracle.anchor) == 1
    assert text.find(oracle.anchor) == oracle.start
    assert (reading.text_rules, reading.reading_rules) == ("1", "1")
    assert (quote.cik, quote.accession_no.dashed, quote.document_name) == (
        CIKS[oracle.stem],
        oracle.filing,
        oracle.document,
    )
    label = "Search match" if oracle.outcome == "not_a_notice" else "Exchange notice"
    assert quote.section_label == label


def test_lotus_s_exhibit_is_the_notice_and_its_cover_only_lists_it() -> None:
    filing = "0001104659-26-121492"
    exhibit = read(oracle_of(filing, "tm2628740d1_ex99-1.htm"))
    cover = read(oracle_of(filing, "tm2628740d1_6k.htm"))
    assert (exhibit.outcome, cover.outcome) == ("deficiency", "not_a_notice")


# R4 as ruled: "may" is a marker in lower case only. In each of these seven, a date such as
# "On May 16, 2024" or "dated May 9, 2025" comes before the deficiency's words.
MAY_LETTERS = (
    ("0001185185-26-002113", "agmh6k052626.htm"),
    ("0001213900-24-046674", "ea0206717-6k_agmgroup.htm"),
    ("0001213900-23-041607", "ea178950-6k_agmgrouphold.htm"),
    ("0001104659-24-067846", "tm2416130d1_6k.htm"),
    ("0001104659-25-048600", "tm2514924d1_ex99-1.htm"),
    ("0001213900-24-045565", "ea020660401ex99-1_ddcenter.htm"),
    ("0001213900-24-045565", "ea0206604-6k_ddcenter.htm"),
)


@pytest.mark.parametrize(("filing", "document"), MAY_LETTERS)
def test_the_month_may_is_never_a_marker_in_the_seven_recorded_letters(
    filing: str, document: str
) -> None:
    oracle = oracle_of(filing, document)
    text = normalize(body_of(oracle).decode("utf-8"), xml=False).text
    assert "May " in text[: oracle.end] or "MAY " in text[: oracle.end]
    assert read(oracle).outcome == "deficiency"


def _contract_hit(file_type: str) -> FullTextHit:
    return FullTextHit(
        accession=AccessionNumber.parse("0001213900-21-064960"),
        document_name="ea152136ex10-2_agmgrouphold.htm",
        ciks=(CIKS["agmh"],),
        form="6-K",
        file_date=date(2021, 12, 13),
        file_type=file_type,
        file_description=None,
    )


def test_a_contract_naming_nasdaq_is_never_read_as_a_notice() -> None:
    """AGM's purchase agreement of 2021 (EX-10.2) says the Company has not "received notice from
    any Trading Market ... that the Company is not in compliance". With Nasdaq in its place the
    sentence has a party, an event verb and a deficiency's words; only its rank keeps it a
    mention."""
    oracle = oracle_of("0001213900-21-064960", "ea152136ex10-2_agmgrouphold.htm")
    named = body_of(oracle).replace(b"Trading Market", b"Nasdaq")
    can = announces(_contract_hit("EX-10.2"))
    assert can is False
    assert read(oracle, named, can=can).outcome == "not_a_notice"
    assert read(oracle, named, can=True).outcome == "deficiency"  # what the rank prevents
    assert announces(_contract_hit("EX-99.1")) and announces(_contract_hit("6-K"))


def test_the_contracts_chosen_at_the_third_rank_are_mentions() -> None:
    third = [o for o in ORACLES if not o.announces]
    assert [(o.filing, o.document) for o in third] == [
        ("0001185185-25-001265", "agmhex4-1.htm"),
        ("0001213900-21-064960", "ea152136ex10-2_agmgrouphold.htm"),
    ]
    assert {read(o).outcome for o in third} == {"not_a_notice"}
