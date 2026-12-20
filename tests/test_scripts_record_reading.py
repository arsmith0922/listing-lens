"""The reading selector (D94): six committed IPO records, and three in registration fetched and
checked against the SEC's name, each case's filings named at DAY through role_document, each
filing's index.json, header page and index page, and each fetched main document's window committed
and its whole kept in .scratch/reading/, written only once every check passes. D86's files are
compared, never copied. A header page that fails is skipped with a line. Every other failure writes
nothing. A mock serves everything, and every expectation here is written by hand."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable
from datetime import date
from pathlib import Path

import httpx
import pytest

from listinglens.domain.identifiers import Cik
from listinglens.ingestion.endpoints import submissions_url
from tests.form25_record_support import CONTACT, Run, harness_builder
from tests.reading_record_support import (
    BIG,
    BODIES,
    COMMITTED,
    FILINGS,
    GUITAR,
    HACKER,
    JINGRUI,
    KEPT,
    KINDS,
    Change,
    New,
    committed_files,
    cut,
    drop,
    printed,
    record,
    refused,
    scratch,
    typed,
    urls,
    with_rows,
)

Runner = Callable[[Change | None], Run]


@pytest.fixture
def run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Runner:
    builder = harness_builder(tmp_path, monkeypatch)

    def _run(change: Change | None = None) -> Run:
        bodies, committed = dict(BODIES), dict(COMMITTED)
        if change is not None:
            change(bodies, committed)
        harness = builder(bodies, committed)
        monkeypatch.setattr(harness.module.reading, "SCRATCH", tmp_path / "scratch")

        def handler(request: httpx.Request) -> httpx.Response:  # the harness's, with a type
            harness.seen.append(request)
            body = harness.bodies.get(str(request.url))
            if body is None:
                return httpx.Response(404, content=b"not found")
            return httpx.Response(
                200, content=body, headers={"content-type": KINDS[str(request.url)]}
            )

        monkeypatch.setattr(harness, "handler", handler)
        return harness

    return _run


def test_the_reading_selector_is_listed_and_gated_like_the_others(
    run: Runner, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = run(None)
    assert "reading" in harness.module.SELECTORS and "reading" in (harness.module.__doc__ or "")
    reading = harness.module.reading
    assert (reading.WINDOW, reading.CAP) == (165_536, 3_000_000)
    assert reading.filings_of.__globals__["DAY"] == date(2026, 12, 19)
    monkeypatch.delenv("LISTINGLENS_ALLOW_NETWORK")
    assert refused(harness, capsys).startswith("Refusing to run") and harness.seen == []


def test_one_run_commits_each_file_and_keeps_each_whole_document(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = run(None)
    harness.module.main(["reading"])
    captured = capsys.readouterr()
    out = captured.out.splitlines()
    expected = printed()
    assert out[: len(expected)] == expected
    assert out[len(expected)].startswith("wrote ") and out[-1].startswith("in all: 69 files, ")
    files = committed_files()
    assert len(FILINGS) == 21 and len({accession for _, accession, _ in FILINGS}) == 21
    assert len(files) == 69 and len({name for name, _ in files}) == 69
    named = [name for name, _ in files if not name.startswith("submissions_")]
    assert all(re.search(r"_[0-9]{10}-[0-9]{2}-[0-9]{6}[._]", name) for name in named)
    assert harness.held() == sorted(["manifest.json", *COMMITTED, *(name for name, _ in files)])
    for name, body in files:
        assert (harness.edgar / name).read_bytes() == body, name
    assert scratch(harness) == sorted(name for name, _ in KEPT) and len(KEPT) == 12
    folder = harness.edgar.parent / "scratch"
    assert all((folder / name).read_bytes() == body for name, body in KEPT)
    assert captured.err == "" and CONTACT not in captured.out  # the contact never printed
    every = [*harness.edgar.iterdir(), *folder.iterdir()]
    assert all(CONTACT.encode() not in path.read_bytes() for path in every)  # nor written
    assert len(set(harness.asked())) == len(harness.asked())  # each URL asked once


def test_the_window_is_165536_bytes_with_the_whole_size_and_hash_when_cut(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = run(None)
    harness.module.main(["reading"])
    capsys.readouterr()
    entries = json.loads((harness.edgar / "manifest.json").read_text(encoding="utf-8"))
    by_file = {entry["file"]: entry for entry in entries}
    big = f"reading_cnfinance_{BIG}_d544187d424b4.htm"
    whole = BODIES[str(urls("cnfinance", BIG, "d544187d424b4.htm")[3])]
    assert len(whole) > 165_536 and (harness.edgar / big).read_bytes() == cut(whole)
    assert 165_536 - 100 < len(cut(whole)) <= 165_536
    assert by_file[big]["full_size"] == len(whole)
    assert by_file[big]["full_sha256"] == hashlib.sha256(whole).hexdigest()
    small = "reading_ddc_0001213900-23-087762_ff12023a7_ddc.htm"
    assert "full_size" not in by_file[small] and "full_sha256" not in by_file[small]


def test_a_filing_after_day_changes_nothing_selected(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    later = (
        ("9999999995-26-004401", "2026-12-21", "EFFECT", "333-293440", "primary_doc.xml"),
        ("0001213900-26-130001", "2026-12-22", "424B4", "333-293440", "ea0243202-424b4.htm"),
    )
    harness = run(with_rows(HACKER, *later))
    harness.module.main(["reading"])
    capsys.readouterr()
    names = [
        name for name, _ in committed_files() if name != "submissions_hacker_interstellar.json"
    ]
    assert all((harness.edgar / name).exists() for name in names)
    assert not any("0001213900-26-130001" in url for url in harness.asked())


def test_a_header_page_that_fails_is_skipped_with_its_line_and_the_rest_written(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    header = urls("cnfinance", "0001193125-18-317180", None)[1]
    harness = run(drop(header))
    harness.module.main(["reading"])
    out = capsys.readouterr().out.splitlines()
    skipped = "header not recorded: cnfinance: 0001193125-18-317180: 404"
    name = "reading_header_cnfinance_0001193125-18-317180.html"
    lines = [skipped if name in x else x for x in printed()]
    files = [body for n, body in committed_files() if n != name]
    whole = sum(len(body) for _, body in KEPT)
    lines[-1] = f"68 files, {sum(map(len, files)):,} bytes in tests/fixtures/edgar, "
    lines[-1] += f"12 documents, {whole:,} bytes in .scratch/reading"
    assert out[: len(lines)] == lines and skipped in out
    assert not (harness.edgar / name).exists()
    assert all((harness.edgar / n).exists() for n, _ in committed_files() if n != name)


def test_a_d86_file_is_compared_and_never_copied_whatever_it_holds(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    main = str(urls("aacg", "0001145549-08-000165", "h00839b4e424b4.htm")[3])
    harness = run(lambda bodies, _: bodies.update({main: bodies[main] + b"<p>later</p>"}))
    harness.module.main(["reading"])
    out = capsys.readouterr().out.splitlines()
    at = "aacg_0001145549-08-000165_h00839b4e424b4.htm"
    assert f"aacg: reading_{at}: equals the committed settling_{at}: no" in out
    assert not (harness.edgar / f"reading_{at}").exists()


# A fetch refused: the filing, which of its URLs (index, header, page, main) fails, what is said.
FAILURES = {
    "index_page": (
        ("ddc", "0001213900-23-087762"),
        2,
        "not recorded: ddc: the index page of 0001213900-23-087762 is 404",
    ),
    "index": (
        ("guitar_group", "0001185185-26-005108"),
        0,
        "not recorded: guitar_group: the index of 0001185185-26-005108 is 404",
    ),
    "document": (
        ("hacker_interstellar", "0001213900-26-128116"),
        3,
        "not recorded: hacker_interstellar: ea0243202-22.htm is 404",
    ),
}


@pytest.mark.parametrize("failure", list(FAILURES))
def test_a_fetch_that_fails_but_a_header_page_writes_nothing(
    run: Runner, capsys: pytest.CaptureFixture[str], failure: str
) -> None:
    (stem, dashed), at, told = FAILURES[failure]
    raw = next(r for s, a, r in FILINGS if (s, a) == (stem, dashed))
    assert refused(run(drop(str(urls(stem, dashed, raw)[at]))), capsys) == told + "\n"


@pytest.mark.parametrize("new", [HACKER, JINGRUI, GUITAR], ids=lambda new: new.stem)
def test_a_record_the_sec_names_otherwise_writes_nothing(
    run: Runner, capsys: pytest.CaptureFixture[str], new: New
) -> None:
    url = submissions_url(Cik.parse(new.cik))
    other = record(new._replace(name="Another Holdings Ltd"))
    harness = run(lambda bodies, _: bodies.update({url: other}))
    told = f"not confirmed: {new.stem}: the SEC has CIK {new.cik} as 'Another Holdings Ltd'\n"
    assert refused(harness, capsys) == told
    assert not any("/Archives/" in asked for asked in harness.asked())  # no filing fetched


def test_a_company_that_reads_otherwise_at_day_writes_nothing(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = run(with_rows(GUITAR, *GUITAR.rows[:2], keep=0))  # its two drafts only
    told = "not recorded: guitar_group: at 2026-12-19 it reads as not_established\n"
    assert refused(harness, capsys) == told
    assert not any("/Archives/" in asked for asked in harness.asked())  # no filing fetched


def test_a_file_that_exists_already_writes_nothing(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    name = "reading_indexpage_aacg_0001145549-08-000165.htm"
    harness = run(lambda _, committed: committed.update({name: b"held"}))
    with pytest.raises(SystemExit):
        harness.module.main(["reading"])
    assert capsys.readouterr().err == f"{name} exists already\n"
    assert (harness.edgar / name).read_bytes() == b"held" and scratch(harness) == []
    assert (harness.edgar / "manifest.json").read_bytes() == harness.seeded
    assert harness.held() == sorted(["manifest.json", *COMMITTED, name])


def test_a_whole_document_kept_already_writes_nothing(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = run(None)
    folder = harness.edgar.parent / "scratch"
    folder.mkdir()
    held = folder / "guitar_group_0001185185-26-005604_guitarf1a1111726.htm"
    held.write_bytes(b"held")
    with pytest.raises(SystemExit):
        harness.module.main(["reading"])
    told = ".scratch/reading/guitar_group_0001185185-26-005604_guitarf1a1111726.htm exists already"
    assert capsys.readouterr().err == told + "\n"
    assert held.read_bytes() == b"held" and scratch(harness) == [held.name]
    assert harness.held() == sorted(["manifest.json", *COMMITTED])


def test_more_than_the_cap_writes_nothing(
    run: Runner, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = run(None)
    monkeypatch.setattr(harness.module.reading, "CAP", 100_000)
    total = sum(len(body) for _, body in committed_files())
    assert refused(harness, capsys) == f"{total:,} bytes in 69 files, over 100,000\n"


@pytest.mark.parametrize("count", [0, 2])
def test_the_staff_action_must_be_the_one_row_of_its_form_on_its_day(
    run: Runner, capsys: pytest.CaptureFixture[str], count: int
) -> None:
    rows = [row for row in JINGRUI.rows if row[2] != "SEC STAFF ACTION"]
    twice = ("9999999997-26-001199", "2026-07-10", "SEC STAFF ACTION", "333-285871", "f2.pdf")
    held = (*rows, *([JINGRUI.rows[3], twice] if count == 2 else []))
    told = f"not recorded: jingrui_wang_pu: {count} SEC STAFF ACTION rows on 2026-07-10\n"
    assert refused(run(with_rows(JINGRUI, *held, keep=0)), capsys) == told


def test_a_line_holds_the_bytes_with_commas_the_hash_and_both_charsets(run: Runner) -> None:
    line = run(None).module.reading.line
    body = b'<meta charset="utf-8">' + b"x" * 1_000
    assert line("p", body, typed("text/html", "UTF-8")) == (
        "p: 1,022 bytes, sha256 51acb498a9b90d38def5a37004a6a195d1c66c93a03a0139abc5b4f331ad5efd, "
        "utf8 yes, charset http UTF-8 meta utf-8"
    )
    assert line("q", b"\xff", None) == (
        "q: 1 bytes, sha256 a8100ae6aa1940d0b663bb31cd466142ebbdbd5187131b92d93818987832eb89, "
        "utf8 no, charset http none meta none"
    )
