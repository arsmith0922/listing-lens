"""The reading selector's refusals the first file leaves out (D94 commit 2's fold-in): an index that
lists the fetched main document other than once, a case that is candidates of another reason at
DAY, a selected filing whose row names a document that is not HTML or text, a case reading both
documents whose hand-named statements leave out its registration statement, and a header page whose
fetch raises, which is skipped with its error's name. Each expected line is written by hand."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from listinglens.domain.identifiers import Cik
from listinglens.ingestion.endpoints import submissions_url
from tests.form25_record_support import Run, harness_builder
from tests.reading_record_support import (
    BODIES,
    COMMITTED,
    GUITAR,
    KEPT,
    KINDS,
    Change,
    committed_files,
    printed,
    record,
    refused,
    urls,
    with_rows,
)

Runner = Callable[[Change | None], Run]
SELECTED = "0001185185-26-005604"  # Guitar Group's F-1/A of 2026-11-25, the filing it reads


@pytest.fixture
def run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Runner:
    builder = harness_builder(tmp_path, monkeypatch)

    def _run(change: Change | None = None) -> Run:
        bodies, committed = dict(BODIES), dict(COMMITTED)
        if change is not None:
            change(bodies, committed)
        harness = builder(bodies, committed)
        monkeypatch.setattr(harness.module.reading, "SCRATCH", tmp_path / "scratch")

        def handler(request: httpx.Request) -> httpx.Response:  # with a type, and any status
            harness.seen.append(request)
            url = str(request.url)
            status = harness.statuses.get(url, 200 if url in harness.bodies else 404)
            if status != 200:
                return httpx.Response(status, content=b"not found")
            return httpx.Response(
                200, content=harness.bodies[url], headers={"content-type": KINDS[url]}
            )

        monkeypatch.setattr(harness, "handler", handler)
        return harness

    return _run


def listing(*names: str) -> Change:
    """Guitar Group's selected filing served with an index that lists these names, in this order."""
    items = ",".join(f'{{"last-modified":"x","name":"{n}","type":"t","size":""}}' for n in names)
    folder = "/Archives/edgar/data/2127447/000118518526005604"
    body = f'{{"directory":{{"item":[{items}],"name":"{folder}","parent-dir":"x"}}}}'.encode()

    def change(bodies: dict[str, bytes], _: dict[str, bytes]) -> None:
        bodies[urls("guitar_group", SELECTED, "guitarf1a1111726.htm")[0]] = body

    return change


@pytest.mark.parametrize(
    ("names", "times"),
    [
        (("guitarf1a1111726.htm", "guitarf1a1111726.htm", "ex23-1.htm"), 2),
        (("0001185185-26-005604-index-headers.html", "ex23-1.htm"), 0),
    ],
    ids=["twice", "never"],
)
def test_an_index_that_lists_the_main_document_other_than_once_writes_nothing(
    run: Runner, capsys: pytest.CaptureFixture[str], names: tuple[str, ...], times: int
) -> None:
    harness = run(listing(*names))
    told = f"not recorded: guitar_group: the index of {SELECTED} lists guitarf1a1111726.htm"
    assert refused(harness, capsys) == f"{told} {times} times\n"


def test_a_company_that_is_candidates_of_another_reason_writes_nothing(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    held = json.loads(record(GUITAR))
    held["sic"], held["sicDescription"] = "6770", "BLANK CHECKS"  # a blank check, not listed

    def change(bodies: dict[str, bytes], _: dict[str, bytes]) -> None:
        bodies[submissions_url(Cik.parse(GUITAR.cik))] = (json.dumps(held) + "\n").encode()

    harness = run(change)
    told = "not recorded: guitar_group: at 2026-12-19 it reads as candidates "
    told += "blank_check_before_listing\n"
    assert refused(harness, capsys) == told
    assert not any("/Archives/" in asked for asked in harness.asked())  # no filing fetched


@pytest.mark.parametrize("named", ["guitarf1a1111726.pdf", "primary_doc.xml"])
def test_a_selected_filing_naming_a_document_not_html_or_text_writes_nothing(
    run: Runner, capsys: pytest.CaptureFixture[str], named: str
) -> None:
    row = (SELECTED, "2026-11-25", "F-1/A", "333-299847", named)
    harness = run(with_rows(GUITAR, *GUITAR.rows[:3], row, keep=0))
    assert refused(harness, capsys) == f"not recorded: guitar_group: {named} is not HTML or text\n"
    assert not any("/Archives/" in asked for asked in harness.asked())


def test_a_case_reading_both_documents_must_name_its_registration_statement(
    run: Runner, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = run(None)
    reading = harness.module.reading
    cases = tuple(
        case._replace(statements=("0001193125-18-317180",)) if case.stem == "cnfinance" else case
        for case in reading.CASES
    )
    monkeypatch.setattr(reading, "CASES", cases)  # CNFinance's No. 4 named, its No. 5 left out
    told = "not recorded: cnfinance: its registration statement is not named\n"
    assert refused(harness, capsys) == told
    assert not any("/Archives/" in asked for asked in harness.asked())


def test_a_header_page_whose_fetch_raises_is_skipped_with_the_error_name(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = run(None)
    header = urls("cnfinance", "0001193125-18-317180", None)[1]
    harness.statuses[header] = 503  # three times, so the transport raises UpstreamError
    harness.module.main(["reading"])
    out = capsys.readouterr().out.splitlines()
    skipped = "header not recorded: cnfinance: 0001193125-18-317180: UpstreamError"
    name = "reading_header_cnfinance_0001193125-18-317180.html"
    lines = [skipped if name in x else x for x in printed()]
    files = [body for n, body in committed_files() if n != name]
    whole = sum(len(body) for _, body in KEPT)
    lines[-1] = f"68 files, {sum(map(len, files)):,} bytes in tests/fixtures/edgar, "
    lines[-1] += f"12 documents, {whole:,} bytes in .scratch/reading"
    assert out[: len(lines)] == lines and harness.asked().count(header) == 3
    assert not (harness.edgar / name).exists()
    assert all((harness.edgar / n).exists() for n, _ in committed_files() if n != name)
