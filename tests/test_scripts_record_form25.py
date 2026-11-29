from __future__ import annotations

import hashlib
import json
from pathlib import Path

import httpx
import pytest

from listinglens.core.branding import user_agent
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.ingestion.endpoints import filing_index_url
from tests import form25_record_support as served_by
from tests.form25_record_support import (
    CONTACT,
    EXAMPLES,
    LCAA,
    SCANS,
    SEEDED,
    UNLISTED,
    WRITTEN,
    XSL,
    Builder,
    Run,
    harness_builder,
)

# The form25 selector (D81): for each of the six Form 25s, its index under the company's own CIK
# and the raw document that index lists, as the exact bytes the SEC sent, written only after the
# committed record lists every example, each index lists its document once, every document is
# UTF-8 and not a scan, no file exists already, and the files fit the 3 MB cap. Everything is
# served by a mock.


@pytest.fixture
def run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Builder:
    return harness_builder(tmp_path, monkeypatch)


def _refused(harness: Run, capsys: pytest.CaptureFixture[str]) -> str:
    with pytest.raises(SystemExit) as caught:
        harness.module.main(["form25"])
    assert caught.value.code == 1
    out, err = capsys.readouterr()
    assert "confirmed" not in out and "wrote" not in out
    return err


def test_the_form25_selector_is_listed_and_gated_like_the_others(
    run: Builder, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = run(served_by.served())
    assert "form25" in harness.module.SELECTORS and "form25" in (harness.module.__doc__ or "")
    monkeypatch.delenv("LISTINGLENS_ALLOW_NETWORK")
    with pytest.raises(SystemExit) as caught:
        harness.module.main(["form25"])
    assert caught.value.code == 1 and harness.seen == []
    assert harness.untouched()


def test_one_run_records_each_index_and_raw_document_as_exact_bytes(run: Builder) -> None:
    served = served_by.served()
    harness = run(served)
    harness.module.main(["form25"])
    for filename, url in WRITTEN:
        assert (harness.edgar / filename).read_bytes() == served[url], filename
    assert harness.held() == sorted(
        ["manifest.json", *served_by.RECORDS, *(filename for filename, _ in WRITTEN)]
    )


def test_the_run_asks_for_each_index_then_its_raw_document_and_nothing_else(run: Builder) -> None:
    harness = run(served_by.served())
    harness.module.main(["form25"])
    form25 = harness.module.form25
    assert [tuple(e) for e in form25.FORM25_EXAMPLES] == [
        (e.stem, e.cik.padded, e.accession.dashed, e.form, e.listed, e.record) for e in EXAMPLES
    ]
    assert form25.CAP == 3_000_000
    assert harness.asked() == [url for _, url in WRITTEN]  # never the rendered path
    assert not any("xsl" in url for url in harness.asked())
    assert {r.headers["user-agent"] for r in harness.seen} == {user_agent(CONTACT)}
    assert not list(harness.nasdaq.glob("*"))  # nothing into the Nasdaq folder


def test_every_url_is_under_the_company_s_own_cik(run: Builder) -> None:
    harness = run(served_by.served())
    harness.module.main(["form25"])
    for example in EXAMPLES:
        folder = f"https://www.sec.gov/Archives/edgar/data/{example.cik.bare}/"
        asked = [url for url in harness.asked() if example.accession.bare in url]
        assert len(asked) == 2 and all(url.startswith(folder) for url in asked), example.stem
    puda = AccessionNumber.parse("0001143313-11-000114")  # NYSE American's accession prefix
    assert filing_index_url(Cik.parse(1162747), puda) in harness.asked()
    submitters = (1143313, 1354457, 1143362)  # the accession prefixes: never a directory
    assert not any(f"/data/{cik}/" in u for u in harness.asked() for cik in submitters)


@pytest.mark.parametrize(
    ("listed", "raw"),
    [
        ("tm2120294d7_25.htm", "tm2120294d7_25.htm"),
        (XSL, "primary_doc.xml"),
        ("xslForm13F_X02/primary_doc.xml", "primary_doc.xml"),
        ("../primary_doc.xml", None),
        ("xslF25X02/xslF25X02/primary_doc.xml", None),
        ("xsl/primary_doc.xml", None),
        ("other/primary_doc.xml", None),
        ("", None),
    ],
)
def test_the_raw_document_is_the_listed_name_or_the_name_after_one_xsl_prefix(
    run: Builder, listed: str, raw: str | None
) -> None:
    assert run(served_by.served()).module.form25.raw_name(listed) == raw


def test_the_run_says_what_it_recorded_and_ends_with_the_total(
    run: Builder, capsys: pytest.CaptureFixture[str]
) -> None:
    served = served_by.served()
    harness = run(served)
    harness.module.main(["form25"])
    out, err = capsys.readouterr()
    confirmed = [
        f"confirmed {e.stem}: {e.accession.dashed} is a {e.form} in {e.record}, and its index "
        f"lists {e.raw} once"
        for e in EXAMPLES
    ]
    sizes = [len(served[url]) for _, url in WRITTEN]
    wrote = [f"wrote {name} ({n} bytes) [raw]" for (name, _), n in zip(WRITTEN, sizes, strict=True)]
    assert out.splitlines() == [
        *confirmed,
        *wrote,
        "wrote edgar/manifest.json (14 entries, 12 new)",
        f"in all: 12 files, {sum(sizes):,} bytes (the manifest not counted)",
    ]
    assert err == "" and CONTACT not in out


@pytest.mark.parametrize("case", list(UNLISTED))
def test_an_example_the_committed_record_does_not_list_writes_nothing(
    run: Builder, capsys: pytest.CaptureFixture[str], case: str
) -> None:
    name, rows, said = UNLISTED[case]
    committed = served_by.records()
    if rows is None:
        del committed[name]
    else:
        committed[name] = served_by.record(rows)
    harness = run(served_by.served(), committed)
    assert _refused(harness, capsys) == f"not recorded: {said}\n"
    assert harness.untouched()
    stem = said.split(":")[0]
    accession = next(e.accession for e in EXAMPLES if e.stem == stem)
    assert not any(accession.bare in url for url in harness.asked())  # never fetched


def test_a_document_that_is_not_xml_or_html_is_never_fetched(
    run: Builder, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    row = (LCAA.accession.dashed, LCAA.form, "scan.pdf")
    harness = run(served_by.served(), {**served_by.records(), LCAA.record: served_by.record([row])})
    form25 = harness.module.form25
    swapped = tuple(
        e._replace(listed="scan.pdf") if e.stem == LCAA.stem else e for e in form25.FORM25_EXAMPLES
    )
    monkeypatch.setattr(form25, "FORM25_EXAMPLES", swapped)
    said = "not recorded: lcaa_25nse: 'scan.pdf' names no XML or HTML document\n"
    assert _refused(harness, capsys) == said
    assert harness.untouched()
    assert not any(LCAA.accession.bare in url for url in harness.asked())


@pytest.mark.parametrize(
    "names", [(), (XSL.split("/")[1],) * 2, (XSL,)], ids=["none", "two", "xsl"]
)
def test_a_document_the_index_does_not_list_once_writes_nothing(
    run: Builder, capsys: pytest.CaptureFixture[str], names: tuple[str, ...]
) -> None:
    index_url, document_url = WRITTEN[4][1], WRITTEN[5][1]  # L Catterton's
    harness = run({**served_by.served(), index_url: served_by.index(LCAA, names)})
    listed = sum(1 for name in names if name == "primary_doc.xml")
    said = f"not recorded: lcaa_25nse: the index lists {listed} primary_doc.xml\n"
    assert _refused(harness, capsys) == said
    assert harness.untouched()
    assert document_url not in harness.asked()  # no document asked for


@pytest.mark.parametrize("case", list(SCANS))
def test_a_scan_or_undecodable_document_writes_nothing(
    run: Builder, capsys: pytest.CaptureFixture[str], case: str
) -> None:
    at, body, said = SCANS[case]
    harness = run({**served_by.served(), WRITTEN[at][1]: body})
    stem = EXAMPLES[at // 2].stem
    assert _refused(harness, capsys) == f"not recorded: {stem}: {said}\n"
    assert harness.untouched()


@pytest.mark.parametrize("taken", [name for name, _ in WRITTEN])
def test_an_existing_fixture_is_never_rewritten(
    run: Builder, capsys: pytest.CaptureFixture[str], taken: str
) -> None:
    harness = run(served_by.served())
    existing = harness.edgar / taken
    existing.write_bytes(b"kept as it was\r\n")
    digest = hashlib.sha256(existing.read_bytes()).hexdigest()
    assert _refused(harness, capsys) == f"not recorded: {taken} exists\n"
    assert hashlib.sha256(existing.read_bytes()).hexdigest() == digest
    assert harness.untouched(taken)  # nothing else written, the manifest as it was


def test_a_run_over_the_cap_writes_nothing(
    run: Builder, capsys: pytest.CaptureFixture[str]
) -> None:
    over = run(served_by.sized(3_000_001))
    assert _refused(over, capsys) == "not recorded: 3,000,001 bytes, over the 3 MB cap\n"
    assert over.untouched()


def test_a_run_at_the_cap_is_written(run: Builder) -> None:
    harness = run(served_by.sized(3_000_000))
    harness.module.main(["form25"])
    assert sum((harness.edgar / name).stat().st_size for name, _ in WRITTEN) == 3_000_000


@pytest.mark.parametrize("at", range(len(WRITTEN)), ids=[name for name, _ in WRITTEN])
def test_a_failed_fetch_records_nothing(
    run: Builder, capsys: pytest.CaptureFixture[str], at: int
) -> None:
    gone = WRITTEN[at][1]
    harness = run({url: body for url, body in served_by.served().items() if url != gone})
    assert _refused(harness, capsys) == served_by.missing(at)
    assert harness.untouched()


def test_a_refused_fetch_stops_the_run_before_any_write(run: Builder) -> None:
    harness = run(served_by.served())
    harness.statuses[WRITTEN[-1][1]] = 410  # the last document, after every other fetch passed
    with pytest.raises(httpx.HTTPStatusError):
        harness.module.main(["form25"])
    assert harness.untouched()


def test_the_manifest_gets_additions_only_with_untrimmed_hashes(run: Builder) -> None:
    harness = run(served_by.served())
    harness.module.main(["form25"])
    after = (harness.edgar / "manifest.json").read_bytes()
    entries = json.loads(after)
    assert entries[:2] == SEEDED  # every existing entry is exactly as it was
    cut = harness.seeded.index(b'"url": "u2"') + len(b'"url": "u2"')
    assert after.startswith(harness.seeded[:cut])
    assert [(e["file"], e["url"]) for e in entries[2:]] == WRITTEN
    for entry in entries[2:]:
        body = (harness.edgar / entry["file"]).read_bytes()
        assert hashlib.sha256(body).hexdigest() == entry["sha256"]
        assert "trimmed" not in entry and entry["fetched_at"]
    assert b"\r" not in after
