"""The notices selector (D84): for each of the eight companies, the search page the query builder
asks for and every document the plan reads (with the cover too where it matched), and CNFinance's
and DDC's records with their overflow page, as the exact bytes the SEC sent, written only after
every company is confirmed and holds a 6-K, every search fits its window, every document is HTML
or text in UTF-8, no file exists already, and the files fit the 3 MB cap. Everything is served by a
mock."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from listinglens.ingestion.endpoints import (
    company_tickers_url,
    filing_document_url,
    submissions_url,
)
from tests import notice_record_support as served_by
from tests.efts_pages import hit, page
from tests.form25_record_support import Builder, Run, harness_builder
from tests.notice_record_support import COMPANIES, WRITTEN, first_six_k, search_url

CNF, DDC, AGM = COMPANIES[6], COMPANIES[7], COMPANIES[1]


@pytest.fixture
def run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Builder:
    builder = harness_builder(tmp_path, monkeypatch)
    return lambda bodies, committed=None: builder(bodies, {} if committed is None else committed)


def _refused(harness: Run, capsys: pytest.CaptureFixture[str]) -> str:
    with pytest.raises(SystemExit) as caught:
        harness.module.main(["notices"])
    assert caught.value.code == 1
    out, err = capsys.readouterr()
    assert "confirmed" not in out and "in all" not in out
    assert harness.untouched()
    return err


def test_the_notices_selector_is_listed_and_gated_like_the_others(
    run: Builder, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = run(served_by.served())
    assert "notices" in harness.module.SELECTORS and "notices" in (harness.module.__doc__ or "")
    monkeypatch.delenv("LISTINGLENS_ALLOW_NETWORK")
    with pytest.raises(SystemExit) as caught:
        harness.module.main(["notices"])
    assert caught.value.code == 1 and harness.seen == []
    assert harness.untouched()


def test_one_run_records_each_search_document_and_new_record_as_exact_bytes(
    run: Builder, capsys: pytest.CaptureFixture[str]
) -> None:
    served = served_by.served()
    harness = run(served)
    harness.module.main(["notices"])
    for filename, url in WRITTEN:
        assert (harness.edgar / filename).read_bytes() == served[url], filename
    assert harness.held() == sorted(["manifest.json", *(name for name, _ in WRITTEN)])
    manifest = json.loads((harness.edgar / "manifest.json").read_text(encoding="utf-8"))
    assert {
        entry["file"]: entry["url"] for entry in manifest if entry["file"] in dict(WRITTEN)
    } == (dict(WRITTEN))
    out, _ = capsys.readouterr()
    assert out.count("confirmed ") == 8
    assert "cnfinance: CIK 0001733868 is 'CNFinance Holdings Ltd.', and CNF maps to it" in out
    total = sum(len(served[url]) for _, url in WRITTEN)
    assert out.rstrip().endswith(
        f"in all: {len(WRITTEN)} files, {total:,} bytes (the manifest not counted)"
    )


def test_the_run_asks_the_builder_s_search_and_never_reads_a_hit_outside_the_record(
    run: Builder,
) -> None:
    harness = run(served_by.served())
    harness.module.main(["notices"])
    asked = harness.asked()
    for company in COMPANIES:
        assert asked.count(search_url(company)) == 1, company.stem
    assert not any("0009999999" in url or "/9999999/" in url for url in asked)
    assert not any("from=" in url for url in asked)  # one page each, under the window


def test_a_filing_whose_cover_and_press_release_both_matched_keeps_both(run: Builder) -> None:
    harness = run(served_by.served())
    harness.module.main(["notices"])
    accession, cover = first_six_k(AGM)
    held = harness.held()
    assert f"notice_agmh_{accession.dashed}_ex99-1_agmh.htm" in held
    assert f"notice_agmh_{accession.dashed}_{cover}" in held


def test_a_company_the_sec_does_not_confirm_writes_nothing(
    run: Builder, capsys: pytest.CaptureFixture[str]
) -> None:
    served = served_by.served()
    served[submissions_url(CNF.cik)] = served_by.renamed(
        "submissions_aixi.json", "0001733868", "Another Name Ltd."
    )
    err = _refused(run(served), capsys)
    assert "not confirmed: cnfinance: the SEC has CIK 0001733868 as 'Another Name Ltd.'" in err


def test_a_ticker_that_maps_elsewhere_writes_nothing(
    run: Builder, capsys: pytest.CaptureFixture[str]
) -> None:
    served = served_by.served()
    served[company_tickers_url()] = json.dumps(
        {"0": {"cik_str": 1, "ticker": "DDC", "title": "x"}}
    ).encode()
    err = _refused(run(served), capsys)
    assert "not confirmed: ddc: DDC maps to CIK 0000000001" in err


def test_a_record_with_no_6_k_writes_nothing(
    run: Builder, capsys: pytest.CaptureFixture[str]
) -> None:
    served = served_by.served()
    served[submissions_url(CNF.cik)] = served_by.renamed(
        "submissions_coinbase.json", "0001733868", "CNFinance Holdings Ltd."
    )
    err = _refused(run(served), capsys)
    assert "not recorded: cnfinance: its record holds no 6-K" in err


@pytest.mark.parametrize(
    ("body", "said"),
    [(b"<p>\xff\xfe</p>", "is empty or not UTF-8"), (b"", "is empty or not UTF-8")],
)
def test_a_document_that_is_empty_or_not_utf8_writes_nothing(
    run: Builder, capsys: pytest.CaptureFixture[str], body: bytes, said: str
) -> None:
    served = served_by.served()
    accession, _ = first_six_k(AGM)
    served[filing_document_url(AGM.cik, accession, "ex99-1_agmh.htm")] = body
    err = _refused(run(served), capsys)
    assert f"agmh: ex99-1_agmh.htm {said}" in err


def test_a_document_that_is_not_html_or_text_writes_nothing(
    run: Builder, capsys: pytest.CaptureFixture[str]
) -> None:
    served = served_by.served()
    accession, _ = first_six_k(CNF)
    found = hit(1, adsh=accession.dashed, name="scan.pdf", form="6-K", file_type="EX-99.1")
    served[search_url(CNF)] = page([found], total=1)
    served[filing_document_url(CNF.cik, accession, "scan.pdf")] = b"%PDF-1.4"
    err = _refused(run(served), capsys)
    assert "cnfinance: scan.pdf is not HTML or text" in err


def test_a_document_that_is_missing_writes_nothing(
    run: Builder, capsys: pytest.CaptureFixture[str]
) -> None:
    served = served_by.served()
    accession, cover = first_six_k(DDC)
    del served[filing_document_url(DDC.cik, accession, cover)]
    err = _refused(run(served), capsys)
    assert "not recorded: ddc: FilingNotFound" in err


def test_a_search_that_fills_its_window_writes_nothing(
    run: Builder, capsys: pytest.CaptureFixture[str]
) -> None:
    served = served_by.served()
    query_url = search_url(DDC)
    for offset in (0, 100, 200):
        url = query_url if offset == 0 else f"{query_url}&from={offset}"
        served[url] = page([hit(offset + n, cik=DDC.cik.padded) for n in range(100)])
    err = _refused(run(served), capsys)
    assert "not recorded: ddc: the search fills its window" in err


def test_a_file_that_exists_already_is_never_overwritten(
    run: Builder, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = run(served_by.served(), {"efts_notices_lotus.json": b"kept"})
    with pytest.raises(SystemExit):
        harness.module.main(["notices"])
    _, err = capsys.readouterr()
    assert "efts_notices_lotus.json exists already" in err
    assert (harness.edgar / "efts_notices_lotus.json").read_bytes() == b"kept"
    assert harness.held() == ["efts_notices_lotus.json", "manifest.json"]


def test_files_over_the_cap_write_nothing_and_name_the_largest(
    run: Builder, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = run(served_by.served())
    assert harness.module.notices.CAP == 3_000_000
    monkeypatch.setattr(harness.module.notices, "CAP", 1000)
    err = _refused(harness, capsys)
    assert f"in {len(WRITTEN)} files, over 1,000; the largest:" in err


@pytest.mark.parametrize("under", [0, 1])
def test_files_that_total_exactly_the_cap_are_written_and_one_byte_over_is_not(
    run: Builder, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, under: int
) -> None:
    served = served_by.served()
    total = sum(len(served[url]) for _, url in WRITTEN)
    harness = run(served)
    monkeypatch.setattr(harness.module.notices, "CAP", total - under)
    if under == 0:
        harness.module.main(["notices"])
        assert harness.held() == sorted(["manifest.json", *(name for name, _ in WRITTEN)])
        return
    err = _refused(harness, capsys)
    assert f"{total:,} bytes in {len(WRITTEN)} files, over {total - 1:,}" in err
