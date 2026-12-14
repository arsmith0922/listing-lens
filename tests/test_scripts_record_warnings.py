"""The warnings selector (D87): for each of the fourteen companies, the pages of each search its
committed record needs, and every document each chosen filing matched, its letter aside, kept
sparse, its pieces, size and hash in the manifest and its anchor hits on its line; written only
after every company is confirmed, no search fills its window, every document is HTML or text and
not empty, every rebuilt body reads the same, no file exists already, and the files fit the cap. A
document over the transport's cap is skipped with a line. Everything is served by a mock."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.flags.warning_search import auditor_query, going_concern_query
from listinglens.ingestion.endpoints import filing_document_url, submissions_url
from listinglens.ingestion.transport import EdgarTransport
from listinglens.reader import passage_words as pw
from listinglens.reader.passages import anchor_hits, rebuild
from tests import warning_record_support as served_by
from tests.conftest import FakeClock
from tests.efts_pages import hit, page
from tests.form25_record_support import Run, harness_builder
from tests.warning_record_support import STEMS, body, documents, file_of, kept

Build = Callable[[dict[str, bytes]], Run]
AGM = "agmh"


@pytest.fixture
def run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Build:
    builder = harness_builder(tmp_path, monkeypatch)
    return lambda bodies: builder(bodies, served_by.committed())


def test_the_warnings_selector_is_listed_and_gated_like_the_others(
    run: Build, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = run(served_by.served())
    assert "warnings" in harness.module.SELECTORS and "warnings" in (harness.module.__doc__ or "")
    assert harness.module.warning_docs.CAP == 10_000_000
    monkeypatch.delenv("LISTINGLENS_ALLOW_NETWORK")
    with pytest.raises(SystemExit) as caught:
        harness.module.main(["warnings"])
    assert caught.value.code == 1 and harness.seen == []
    assert served_by.untouched(harness)


def test_one_run_writes_each_page_whole_and_each_document_sparse(
    run: Build, capsys: pytest.CaptureFixture[str]
) -> None:
    served = served_by.served()
    harness = run(served)
    harness.module.main(["warnings"])
    written = served_by.written()
    assert harness.held() == sorted(["manifest.json", *served_by.committed(), *written])
    manifest = served_by.manifest(harness)
    assert {name: manifest[name]["url"] for name in written} == written
    for name, url in written.items():
        if name.startswith("efts_"):
            assert (harness.edgar / name).read_bytes() == served[url], name
            assert "full_size" not in manifest[name]
    for stem in STEMS:
        for doc in documents(stem):
            name, full = file_of(stem, doc), body(doc)
            held = (harness.edgar / name).read_bytes()
            assert held == kept(doc) and 0 < len(held) < len(full), name
            entry = manifest[name]
            assert entry["full_size"] == len(full) and entry["trimmed"] is True
            assert entry["full_sha256"] == hashlib.sha256(full).hexdigest()
            assert entry["sha256"] == hashlib.sha256(held).hexdigest()
            assert entry["anchors"] == list(doc.tags)
            pieces = entry["pieces"]
            assert isinstance(pieces, list)
            spans = [(start, start + length) for start, length in pieces]
            rebuilt = rebuild(len(full), spans, held)
            anchors = (*pw.AUDITOR_ANCHORS, *pw.GOING_CONCERN_ANCHORS)
            assert anchor_hits(rebuilt, anchors) == anchor_hits(full, anchors) != ()
    out, _ = capsys.readouterr()
    assert all(served_by.line(stem, doc) in out for stem in STEMS for doc in documents(stem))
    assert out.count("confirmed ") == 14
    assert "ge: auditor search not needed" in out and "ge: going_concern search not needed" in out
    assert "agmh: auditor search: 3 hits, 1 filings to read, 1 outside its record" in out
    total = sum((harness.edgar / name).stat().st_size for name in written)
    assert f"in all: {len(written)} files, {total:,} bytes" in out


def test_the_run_asks_each_search_once_and_never_fetches_the_letter_or_an_outside_hit(
    run: Build,
) -> None:
    harness = run(served_by.served())
    harness.module.main(["warnings"])
    asked = harness.asked()
    for url in (url for name, url in served_by.written().items() if name.startswith("efts_")):
        assert asked.count(url) == 1
    assert not any(served_by.LETTER in url or "0009999999" in url for url in asked)
    assert not any("from=" in url for url in asked)
    documents_asked = [url for url in asked if "/Archives/" in url]
    assert len(documents_asked) == len(set(documents_asked))  # one fetch for both searches


def test_a_company_the_sec_does_not_confirm_writes_nothing(
    run: Build, capsys: pytest.CaptureFixture[str]
) -> None:
    served = served_by.served()
    served[submissions_url(Cik.parse(STEMS["ddc"]))] = served_by.record("lotus")
    err = served_by.refused(run(served), capsys)
    assert "not confirmed: ddc: the SEC has CIK 0001962746 as 'Lotus Technology Inc.'" in err


def test_a_search_that_fills_its_window_writes_nothing_and_fetches_no_document(
    run: Build, capsys: pytest.CaptureFixture[str]
) -> None:
    served = served_by.served()
    url = served_by.search_url(auditor_query(Cik.parse(STEMS["ddc"])))
    for offset in (0, 100, 200):
        at = url if offset == 0 else f"{url}&from={offset}"
        served[at] = page([hit(offset + n, form="6-K", file_type="6-K") for n in range(100)])
    harness = run(served)
    err = served_by.refused(harness, capsys)
    assert "not recorded: ddc: the auditor search fills its window" in err
    assert not any("/Archives/" in url for url in harness.asked())


def _agm_cover() -> tuple[str, served_by.Doc]:
    doc = documents(AGM)[0]
    return filing_document_url(doc.cik, doc.accession, doc.name), doc


@pytest.mark.parametrize(
    ("served_body", "said"),
    [(b"", "is empty"), (None, "FilingNotFound")],
)
def test_a_document_that_is_empty_or_missing_writes_nothing(
    run: Build, capsys: pytest.CaptureFixture[str], served_body: bytes | None, said: str
) -> None:
    served = served_by.served()
    url, _ = _agm_cover()
    if served_body is None:
        del served[url]
    else:
        served[url] = served_body
    err = served_by.refused(run(served), capsys)
    assert said in err and "agmh" in err


def test_a_document_that_is_not_html_or_text_writes_nothing(
    run: Build, capsys: pytest.CaptureFixture[str]
) -> None:
    served = served_by.served()
    doc = documents("lucid")[0]
    url = served_by.search_url(going_concern_query(doc.cik))
    served[url] = page([hit(1, adsh=doc.accession.dashed, name="scan.pdf", file_type="10-K")])
    served[filing_document_url(doc.cik, doc.accession, "scan.pdf")] = b"%PDF-1.4"
    err = served_by.refused(run(served), capsys)
    assert f"not recorded: lucid: {doc.accession.dashed} scan.pdf is not HTML or text" in err


def test_a_document_over_the_transport_s_cap_is_skipped_with_a_line(
    run: Build, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    served = served_by.served()
    url, doc = _agm_cover()
    served[url] = body(doc) * 20  # over the cap below, which every other body is under
    harness = run(served)

    def capped(contact: str, clock: FakeClock) -> EdgarTransport:
        mock = httpx.MockTransport(harness.handler)
        return EdgarTransport(contact, transport=mock, clock=clock, max_response_bytes=400_000)

    monkeypatch.setattr(harness.module, "EdgarTransport", capped)
    harness.module.main(["warnings"])
    out, _ = capsys.readouterr()
    assert f"skipped: agmh: {doc.accession.dashed} {doc.name}: over the transport's cap" in out
    assert file_of(AGM, doc) not in harness.held()
    assert file_of(AGM, documents(AGM)[1]) in harness.held()


def test_a_rebuilt_body_that_reads_differently_writes_nothing(
    run: Build, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = run(served_by.served())
    real = harness.module.warning_docs.pieces
    monkeypatch.setattr(harness.module.warning_docs, "pieces", lambda b, a: real(b, a)[1:])
    err = served_by.refused(harness, capsys)
    assert "a rebuilt body reads differently" in err


def test_a_record_that_is_not_committed_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    held = served_by.committed()
    del held["CIK0001053092-submissions-007.json"]
    harness = served_by.built_refusal(tmp_path, monkeypatch, held)
    _, err = capsys.readouterr()
    assert "not recorded: credit_suisse: CIK0001053092-submissions-007.json is not committed" in err
    assert not any("/Archives/" in url for url in harness.asked())


def test_a_file_that_exists_already_is_never_overwritten(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    held = served_by.committed() | {"efts_auditor_lotus.json": b"kept"}
    harness = served_by.built_refusal(tmp_path, monkeypatch, held)
    _, err = capsys.readouterr()
    assert "efts_auditor_lotus.json exists already" in err
    assert (harness.edgar / "efts_auditor_lotus.json").read_bytes() == b"kept"


@pytest.mark.parametrize("under", [0, 1])
def test_files_that_total_exactly_the_cap_are_written_and_one_byte_over_is_not(
    run: Build, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, under: int
) -> None:
    served = served_by.served()
    pages = sum(len(served[url]) for name, url in served_by.written().items() if "efts_" in name)
    total = pages + sum(len(kept(doc)) for stem in STEMS for doc in documents(stem))
    harness = run(served)
    monkeypatch.setattr(harness.module.warning_docs, "CAP", total - under)
    if under == 0:
        harness.module.main(["warnings"])
        assert len(harness.held()) == 1 + len(served_by.committed()) + len(served_by.written())
        return
    err = served_by.refused(harness, capsys)
    assert f"{total:,} bytes in {len(served_by.written())} files, over {total - 1:,}" in err
    assert "The largest:" in err


def test_every_matched_filing_is_recorded_past_the_tool_s_limits(run: Build) -> None:
    """AGM Group's four newest 20-Fs matched: the tool reads three a call, the recording keeps all
    four, so a later cutoff's three are recorded too."""
    served = served_by.served()
    rows = served_by.rows(AGM, "20-F")[:4]
    cik = Cik.parse(STEMS[AGM])
    hits = [hit(n, adsh=a, name=d, form="20-F", file_type="20-F") for n, (a, d) in enumerate(rows)]
    served[served_by.search_url(going_concern_query(cik))] = page(hits, total=len(hits))
    for accession, name in rows:
        doc = served_by.Doc(cik, AccessionNumber.parse(accession), name, "20-F", ("going_concern",))
        served[filing_document_url(cik, doc.accession, name)] = body(doc)
    harness = run(served)
    harness.module.main(["warnings"])
    held = harness.held()
    assert all(f"warning_agmh_{accession}_{name}" in held for accession, name in rows)


def test_every_matched_document_of_a_chosen_filing_is_recorded_but_the_letter(run: Build) -> None:
    """F1: AGM Group's first 6-K matched in its cover, its EX-99.1 and its EX-99.2. The plan reads
    the EX-99.1, and the recording keeps all three, so commit 2 can rule on reading more than one.
    Its auditor's letter, matched by the other search, is never fetched."""
    served = served_by.served()
    cover, release = documents(AGM)[:2]
    extra = served_by.Doc(cover.cik, cover.accession, "ex99-1.htm", "EX-99.1", ("going_concern",))
    url = served_by.search_url(going_concern_query(cover.cik))
    found = json.loads(served[url])["hits"]["hits"]
    found.append(
        hit(5, adsh=cover.accession.dashed, name=extra.name, form="6-K", file_type="EX-99.1")
    )
    served[url] = page(found, total=len(found))
    served[filing_document_url(cover.cik, cover.accession, extra.name)] = body(extra)
    harness = run(served)
    harness.module.main(["warnings"])
    assert {file_of(AGM, doc) for doc in (cover, release, extra)} <= set(harness.held())
    assert not any(served_by.LETTER in url for url in harness.asked())


@pytest.mark.parametrize(
    ("plain", "hits", "kept_all"),
    [
        (b"<html><body><p>Nothing to read here.</p></body></html>", "doubt 0, opinion 0", False),
        (
            b"<html><body><p>There is substantial doubt.</p></body></html>",
            "doubt 1, opinion 0",
            True,
        ),
    ],
)
def test_the_line_gives_each_anchor_s_hits_so_a_missing_one_shows_as_0(
    run: Build, capsys: pytest.CaptureFixture[str], plain: bytes, hits: str, kept_all: bool
) -> None:
    """F2 and the opinion fold-in: a matched document with no hit, or doubt hits and no opinion
    hit, shows each anchor's count by name, so a missing auditor's report is seen."""
    served = served_by.served()
    doc = documents("lucid")[0]
    served[filing_document_url(doc.cik, doc.accession, doc.name)] = plain
    harness = run(served)
    harness.module.main(["warnings"])
    out, _ = capsys.readouterr()
    held = (harness.edgar / file_of("lucid", doc)).read_bytes()
    said = (
        f"lucid: {doc.accession.dashed} {doc.name}: {len(plain):,} bytes, {hits}, {len(held)} kept"
    )
    assert said in out.splitlines() and held == (plain if kept_all else b"")
