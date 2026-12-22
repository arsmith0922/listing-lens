"""The statements selector (D97): the 11 index pages the settle step has none of, CNFinance's
exhibit-only amendment and the statement before it, Fitness Fanatics' record with every statement
of its entry, Hacker Interstellar's typed F-1, CGL's two amendments, and the documents kept apart,
written only once every check passes. A mock serves everything, and every expectation is written by
hand. What refuses a run is in test_scripts_record_statements_refused.py."""

from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path

import pytest

from tests.conftest import EDGAR_FIXTURES_DIR
from tests.form25_record_support import CONTACT, Run
from tests.reading_record_support import Row, cut, scratch
from tests.statement_record_support import (
    BEFORE,
    BODIES,
    CGL,
    COMMITTED,
    ENTRY,
    FILED,
    FILINGS,
    FITNESS,
    HACKER,
    LATEST,
    NO_3,
    NO_4,
    RECORD,
    ROWS,
    Bodies,
    Runner,
    committed_files,
    counts_said,
    kept_files,
    printed,
    refused,
    rows,
    runner,
    serve,
)
from tests.test_scripts_record_abandonment import found


@pytest.fixture
def run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Runner:
    return runner(tmp_path, monkeypatch)


def recorded(harness: Run) -> dict[str, dict[str, object]]:
    """Each entry this run added to the manifest, by file, in order."""
    entries = json.loads((harness.edgar / "manifest.json").read_bytes())
    return {entry["file"]: entry for entry in entries[2:]}  # after the seeded two


def test_the_selector_is_listed_and_gated_like_the_others(
    run: Runner, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = run(None)
    module, ours = harness.module, harness.module.statements
    assert "statements" in module.SELECTORS and "statements" in (module.__doc__ or "")
    held = (ours.DAY, ours.WINDOW, ours.LIMIT, ours.CAP)
    assert held == (date(2026, 12, 19), 165_536, 400_000, 3_000_000)
    monkeypatch.delenv("LISTINGLENS_ALLOW_NETWORK")
    assert refused(harness, capsys).startswith("Refusing to run") and harness.seen == []


def test_one_run_commits_each_file_and_keeps_each_whole_document(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = run(None)
    harness.module.main(["statements"])
    captured = capsys.readouterr()
    out, lines, files = captured.out.splitlines(), printed(), committed_files()
    assert out[: len(lines)] == lines and out[len(lines)].startswith("wrote ")
    total = sum(len(body) for *_, body in files)
    assert out[-1] == f"in all: 28 files, {total:,} bytes (the manifest not counted)"
    assert captured.err == "" and CONTACT not in captured.out
    assert harness.held() == sorted(["manifest.json", *COMMITTED, *(name for name, *_ in files)])
    entries = recorded(harness)
    assert [(name, entry["url"]) for name, entry in entries.items()] == [f[:2] for f in files]
    for name, _, body in files:
        assert (harness.edgar / name).read_bytes() == body, name
        assert entries[name]["sha256"] == hashlib.sha256(body).hexdigest(), name
    assert scratch(harness) == sorted(name for name, _ in kept_files())
    folder = harness.edgar.parent / "scratch"
    assert all((folder / name).read_bytes() == body for name, body in kept_files())
    # Each URL once, and neither the index pages nor the record committed already.
    assert sorted(harness.asked()) == sorted(BODIES) and len(BODIES) == 37


def test_only_a_document_past_the_limit_is_cut_and_its_entry_says_so(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = run(None)
    harness.module.main(["statements"])
    capsys.readouterr()
    entries, big = recorded(harness), f"statement_fitness_fanatics_{BEFORE}_formf-1a.htm"
    whole = BODIES[FILED[2].main]
    assert len(whole) > 400_000 and entries[big]["trimmed"] is True
    assert entries[big]["full_size"] == len(whole)
    assert entries[big]["full_sha256"] == hashlib.sha256(whole).hexdigest()
    assert [name for name, entry in entries.items() if "trimmed" in entry] == [big]


@pytest.mark.parametrize("size", [400_000, 400_001])
def test_a_document_of_at_most_400000_bytes_is_committed_whole(
    run: Runner, capsys: pytest.CaptureFixture[str], size: int
) -> None:
    line = b"<p>one line</p>\n"
    body = (line * (size // len(line) + 1))[: size - 1] + b">"
    harness = run(serve(CGL.main, body))
    harness.module.main(["statements"])
    capsys.readouterr()
    name = f"statement_{CGL.at}_{CGL.raw}"
    kept, entry = (harness.edgar / name).read_bytes(), recorded(harness)[name]
    assert len(body) == size and (kept == body) == (size == 400_000)
    assert ("trimmed" in entry) == (size == 400_001) and entry.get("full_size", size) == size
    assert kept == body or (kept == cut(body) and 165_500 < len(kept) <= 165_536)


def test_the_counts_are_of_the_whole_document_and_never_of_its_window(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = run(None)
    harness.module.main(["statements"])
    out = capsys.readouterr().out.splitlines()
    at = f"fitness_fanatics_{BEFORE}_formf-1a.htm"
    assert b"firm commitment" not in (harness.edgar / f"statement_{at}").read_bytes()
    assert counts_said(f".scratch/statements/{at}", (4, 3, 1, 1, 0)) in out
    assert sum('"exhibit-only"' in text for text in out) == 17  # one for each whole document


def test_an_effect_notice_changes_the_stage_printed_and_refuses_nothing(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    notice: Row = ("9999999995-26-005001", "2026-12-10", "EFFECT", ENTRY, "primary_doc.xml")
    harness = run(rows(*ROWS, notice))
    harness.module.main(["statements"])
    out = capsys.readouterr().out.splitlines()
    assert [text for text in out if "stage" in text] == [
        text for text in printed("effective") if "stage" in text
    ]
    assert sorted(recorded(harness)) == sorted(name for name, *_ in committed_files())


def test_a_statement_filed_after_day_is_not_taken(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    later: Row = ("0001493152-26-060000", "2026-12-20", "F-1/A", ENTRY, "formf-1a.htm")
    harness = run(rows(*ROWS, later))
    harness.module.main(["statements"])
    capsys.readouterr()
    assert not any("000149315226060000" in url for url in harness.asked())
    assert sorted(recorded(harness)) == sorted(name for name, *_ in committed_files())


def test_whatever_else_a_tool_asks_for_is_recorded_whole(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    """The record names the fee exhibit for the latest statement, which today's settle step reads,
    and an SEC STAFF ACTION after it makes both tools search for an order (D96)."""
    action: Row = ("9999999997-26-009001", "2026-12-01", "SEC STAFF ACTION", "", "filename1.pdf")
    held = rows(*ROWS[:-1], (LATEST, "2026-11-24", "F-1/A", ENTRY, "ex-fee.htm"), action)
    fee, search = FILED[3].url("ex-fee.htm"), found()
    asked = f"q=%22declared+abandoned%22+%22{ENTRY}%22&forms=SEC+STAFF+ACTION&ciks={FITNESS.cik}"
    url = f"https://efts.sec.gov/LATEST/search-index?{asked}"

    def change(bodies: Bodies, committed: Bodies) -> None:
        held(bodies, committed)
        bodies.update({fee: b"<p>Fees.</p>", url: search})

    harness = run(change)
    harness.module.main(["statements"])
    out = capsys.readouterr().out.splitlines()
    assert "fitness_fanatics: it and list_red_flags asked for 2 more" in out
    more = {
        f"statement_search_fitness_fanatics_{ENTRY}.json": (url, search),
        f"statement_fitness_fanatics_{LATEST}_ex-fee.htm": (fee, b"<p>Fees.</p>"),
    }
    entries = recorded(harness)
    assert set(entries) == {name for name, *_ in committed_files()} | set(more)
    for name, (at, body) in more.items():
        assert entries[name]["url"] == at and (harness.edgar / name).read_bytes() == body
    typed = f"statement_fitness_fanatics_{LATEST}_formf-1a.htm"
    assert (harness.edgar / typed).read_bytes() == BODIES[FILED[3].main]
    assert len(set(harness.asked())) == len(harness.asked()) == 39


def test_hacker_interstellars_typed_file_is_fetched_and_never_the_one_its_record_names(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    body = (EDGAR_FIXTURES_DIR / "submissions_hacker_interstellar.json").read_bytes()
    held = json.loads(body)["filings"]["recent"]
    named = held["primaryDocument"][held["accessionNumber"].index(HACKER.accession)]
    assert named == "ea024320208ex-fee_hacker.htm"
    harness = run(None)
    harness.module.main(["statements"])
    capsys.readouterr()
    asked = [url for url in harness.asked() if HACKER.accession.replace("-", "") in url]
    assert asked == [HACKER.main] and HACKER.main.endswith("/ea0243202-08.htm")


def test_everything_the_next_commit_asks_for_is_held(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    """Commit 3 reads each filing's index page and the file it types, steps back once from the
    exhibit-only amendments of CNFinance and Fitness Fanatics, and has the 11 windows already."""
    harness = run(None)
    harness.module.main(["statements"])
    capsys.readouterr()
    before = json.loads((EDGAR_FIXTURES_DIR / "manifest.json").read_bytes())
    held = {str(entry["url"]) for entry in [*before, *recorded(harness).values()]}
    asked = {RECORD} | {f.page for f in FILINGS[:11]} | {f.main for f in FILINGS[:11]}
    for f in (NO_4, NO_3, FILED[3], FILED[2], HACKER):
        asked |= {f.page, f.main}
    assert len(asked) == 33 and asked <= held


def test_each_filing_named_by_hand_is_a_row_of_its_committed_record(run: Runner) -> None:
    ours = run(None).module.statements
    named = (*ours.SETTLED, *ours.STEPPED, *ours.OTHERS)
    listed = [f for f in FILINGS if f not in FILED]
    ways = [(f.stem, f.cik, f.accession, f.form, f.how) for f in listed]
    assert [(c.stem, c.cik, c.accession, c.form, c.keep) for c in named] == ways
    assert [c.accession for c in named if c.page is not None] == [NO_4.accession, HACKER.accession]
    assert [c.stem for c in named if not c.in_record] == ["cgl", "cgl"]
    for f in (f for f in listed if f.stem != "cgl"):
        record = json.loads((EDGAR_FIXTURES_DIR / f"submissions_{f.stem}.json").read_bytes())
        pages = [(EDGAR_FIXTURES_DIR / page["name"]) for page in record["filings"]["files"]]
        tables = [record["filings"]["recent"], *(json.loads(page.read_bytes()) for page in pages)]
        found_in = [
            (t, t["accessionNumber"].index(f.accession))
            for t in tables
            if f.accession in t["accessionNumber"]
        ]
        assert [table["form"][at] for table, at in found_in] == [f.form], f.at
        names = [table["primaryDocument"][at] for table, at in found_in]
        assert f == HACKER or names == [f.raw], f.at
