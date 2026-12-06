"""The settling selector (D86): eight cases' committed records and two added ones (Spotify's made
from Coinbase's with an overflow page, Amplitude's from Xiao-I's), each case planned by the route
layer, each document's index and main document, each offering entry's statements' indexes and
headers, and L Catterton's earlier statement kept apart, written only once every check passes.
Every refusal a record decides comes before any document is fetched. A statement's header page that
cannot be fetched is skipped, and refuses nothing. A mock serves everything."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path

import pytest

from listinglens.domain.identifiers import AccessionNumber
from listinglens.ingestion.endpoints import company_tickers_url, filing_index_url, submissions_url
from listinglens.ingestion.payloads.header import header_document_name
from listinglens.reader.window import window
from tests.form25_record_support import Builder, Run, harness_builder
from tests.settling_record_support import (
    AMP,
    AMPLITUDE,
    CB,
    COINBASE,
    COINBASE_PAGE,
    COMMITTED,
    LATER,
    LC,
    LK,
    LO,
    SPOTIFY,
    Change,
    _as,
    _index,
    _later_amendment,
    _primary,
    _set,
    served,
)
from tests.test_scripts_record_fixtures import _load_script_module

# Each case's documents as the route layer names them at its cutoff (D86's plan), by hand.
ROLES = {
    ("aacg", "0001145549-08-000147", "h00839a2fv1za.htm"),
    ("aacg", "0001145549-08-000165", "h00839b4e424b4.htm"),
    ("agmh", "0001213900-17-012457", "ff12017a7_agmgroup.htm"),
    ("agmh", "0001213900-18-002113", "f424b4022018_agmgroup.htm"),
    ("aixi", "0001213900-23-017726", "ff12023a2_xiaoicorp.htm"),
    ("aixi", "0001213900-23-019350", "f424b40323_xiaoicorp.htm"),
    ("luckin", "0001047469-19-002872", "a2238583zf-1a.htm"),
    ("luckin", "0001047469-19-003174", "a2238747z424b4.htm"),
    ("trans_american", "0001683168-24-000829", "transamaqua_s1a4.htm"),
    ("coinbase", "0001628280-21-005373", "coinbaseglobalincs-1a2.htm"),
    ("coinbase", "0001628280-21-006850", "coinbaseglobalinc424b.htm"),
    ("lcaa", "0001047469-21-000542", "a2243025zs-1a.htm"),
    ("lotus", "0001104659-24-003338", "tm236957-32_f4a.htm"),
    ("lotus", "0001104659-24-003691", "tm236957-40_424b3.htm"),
}
ROLES |= {("spotify", a, r) for s, a, r in ROLES if s == "coinbase"}
ROLES |= {("amplitude", a, r) for s, a, r in ROLES if s == "aixi"}
PRIOR = "settling_prior_lcaa_0001047469-21-000495_a2242955zs-1a.htm"  # filed 2021-03-03
STATEMENTS = {"aacg": 3, "agmh": 8, "aixi": 3, "luckin": 2, "trans_american": 5, "coinbase": 3}
STATEMENTS |= {"spotify": 3, "amplitude": 3}
Runner = Callable[[Change | None], Run]

BODIES, WRITTEN = served(_load_script_module().settling)
TOTAL = sum(len(BODIES[url]) for _, url in WRITTEN)


@pytest.fixture
def run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Runner:
    builder: Builder = harness_builder(tmp_path, monkeypatch)

    def _run(change: Change | None = None) -> Run:
        bodies, committed = dict(BODIES), dict(COMMITTED)
        if change is not None:
            change(bodies, committed)
        return builder(bodies, committed)

    return _run


def _refused(harness: Run, capsys: pytest.CaptureFixture[str]) -> str:
    with pytest.raises(SystemExit) as caught:
        harness.module.main(["settling"])
    assert caught.value.code == 1
    out, err = capsys.readouterr()
    assert "in all" not in out and "wrote" not in out
    assert (harness.edgar / "manifest.json").read_bytes() == harness.seeded
    assert all(name == "manifest.json" or name in COMMITTED for name in harness.held())
    return err


def _manifest(harness: Run) -> dict[str, dict[str, object]]:
    entries = json.loads((harness.edgar / "manifest.json").read_text(encoding="utf-8"))
    return {str(entry["file"]): entry for entry in entries}


def test_the_settling_selector_is_listed_and_gated_like_the_others(
    run: Runner, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = run(None)
    assert "settling" in harness.module.SELECTORS and "settling" in (harness.module.__doc__ or "")
    monkeypatch.delenv("LISTINGLENS_ALLOW_NETWORK")
    with pytest.raises(SystemExit) as caught:
        harness.module.main(["settling"])
    assert caught.value.code == 1 and harness.seen == []


def test_one_run_records_each_file_as_the_bytes_served_asking_each_url_once(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = run(None)
    settling = harness.module.settling
    assert (settling.RECORD_BUDGET, settling.CAP) == (1_000_000, 30_000_000)
    harness.module.main(["settling"])
    for name, url in WRITTEN:
        assert (harness.edgar / name).read_bytes() == BODIES[url], name
    assert harness.held() == sorted({"manifest.json", *COMMITTED, *(n for n, _ in WRITTEN)})
    entries = _manifest(harness)
    assert {name: entries[name]["url"] for name, _ in WRITTEN} == dict(WRITTEN)
    assert len(entries) == 2 + len(WRITTEN)  # the two seeded entries kept
    assert not any("full_size" in e or "trimmed" in e for e in entries.values())  # nothing cut
    assert len(harness.asked()) == len(set(harness.asked()))
    out, _ = capsys.readouterr()
    assert "confirmed spotify: CIK 0001639920 is 'Spotify Technology S.A.', and SPOT maps" in out
    assert "confirmed amplitude: CIK 0001866692 is 'Amplitude, Inc.', and AMPL maps" in out
    size = len(BODIES[dict(WRITTEN)[PRIOR]])
    assert f"lcaa: a2242955zs-1a.htm: {size:,} bytes, {size:,} recorded" in out
    assert f"in all: {len(WRITTEN)} files, {TOTAL:,} bytes (the manifest" in out.splitlines()[-1]


def test_the_documents_the_statements_and_the_earlier_statement_kept_apart(run: Runner) -> None:
    harness = run(None)
    harness.module.main(["settling"])
    held = harness.held()
    names = {f"settling_{stem}_{accession}_{raw}" for stem, accession, raw in ROLES}
    assert {name for name in held if name.endswith(".htm")} == {*names, PRIOR}
    assert PRIOR.replace("_prior_", "_prior_index_").rsplit("_", 1)[0] + ".json" in held
    noted = {n: e["recorded_for"] for n, e in _manifest(harness).items() if "recorded_for" in e}
    assert noted == {PRIOR: harness.module.settling.PRIOR_NOTE}
    assert "L Catterton role check only" in harness.module.settling.PRIOR_NOTE
    headers = [name for name in held if name.startswith("settling_header_")]
    count = {s: sum(h.startswith(f"settling_header_{s}_0") for h in headers) for s in STATEMENTS}
    assert count == STATEMENTS and len(headers) == sum(STATEMENTS.values())
    assert all(h.replace("_header_", "_index_").replace(".html", ".json") in held for h in headers)
    assert "settling_header_trans_american_0001683168-24-000829.html" in headers  # its role's


def test_a_main_document_past_the_budget_is_cut_by_the_window_with_the_whole_one_s_size_and_hash(
    run: Runner, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = run(None)
    monkeypatch.setattr(harness.module.settling, "RECORD_BUDGET", 30)
    harness.module.main(["settling"])
    entries = _manifest(harness)
    for name, url in WRITTEN:
        if not name.endswith(".htm"):
            assert "full_size" not in entries[name] and "trimmed" not in entries[name], name
            continue
        whole, cut = BODIES[url], window(BODIES[url], 30, html=True)
        assert (harness.edgar / name).read_bytes() == cut and 0 < len(cut) < len(whole)
        assert entries[name]["full_size"] == len(whole) and entries[name]["trimmed"] is True
        assert entries[name]["full_sha256"] == hashlib.sha256(whole).hexdigest()
        assert entries[name]["sha256"] == hashlib.sha256(cut).hexdigest()
    assert entries[PRIOR]["recorded_for"] == harness.module.settling.PRIOR_NOTE  # kept when cut


def test_the_entry_is_read_at_the_case_s_cutoff_so_a_later_amendment_changes_nothing(
    run: Runner,
) -> None:
    harness = run(_later_amendment)
    harness.module.main(["settling"])
    held = harness.held()
    assert held == sorted({"manifest.json", *COMMITTED, *(n for n, _ in WRITTEN)})
    assert PRIOR in held and "settling_lcaa_0001047469-21-000542_a2243025zs-1a.htm" in held
    assert not any(LATER in name for name in held)
    assert not any(LATER.replace("-", "") in url for url in harness.asked())


def test_a_byte_past_the_window_that_is_not_utf8_is_never_read_so_it_refuses_nothing(
    run: Runner, monkeypatch: pytest.MonkeyPatch
) -> None:
    url = _url("settling_luckin_0")
    whole = BODIES[url] + bytes([255])
    harness = run(_set(url, whole))
    monkeypatch.setattr(harness.module.settling, "RECORD_BUDGET", 30)
    harness.module.main(["settling"])
    name = dict((u, n) for n, u in WRITTEN)[url]
    cut = (harness.edgar / name).read_bytes()
    assert cut == window(whole, 30, html=True) and 0 < len(cut) < len(BODIES[url])
    entry = _manifest(harness)[name]
    assert (entry["full_size"], entry["trimmed"]) == (len(whole), True)
    assert entry["full_sha256"] == hashlib.sha256(whole).hexdigest()


def _url(prefix: str) -> str:
    return next((url for name, url in WRITTEN if name.startswith(prefix)), "no such file")


ROLE, RAW = AccessionNumber.parse("0001628280-21-005373"), "coinbaseglobalincs-1a2.htm"
TWICE = _index(COINBASE, ROLE, RAW, RAW)  # Coinbase's role statement's index, listing it twice
FIRST = AccessionNumber.parse("0001628280-21-003168")  # Coinbase's S-1, a statement but no role
INDEX = f"settling_index_coinbase_{FIRST.dashed}.json"
HEADER = header_document_name(FIRST)
HEADERS = _index(COINBASE, FIRST, HEADER)  # its index, listing its header page twice
ELSEWHERE, BAD = b'{"0":{"cik_str":1,"ticker":"AMPL"}}', b"<p>" + bytes([255])
BEFORE: dict[str, tuple[Change, str]] = {  # decided by a record, before any document is asked for
    "unconfirmed": (_as(CB, SPOTIFY, "Other"), "spotify: the SEC has CIK 0001639920 as 'Other'"),
    "ticker": (_set(company_tickers_url(), ELSEWHERE), "amplitude: AMPL maps to CIK 0000000001"),
    "a_route": (_as(LC, AMPLITUDE, AMP), "amplitude: at 2026-10-31 it reads as route spac_ipo"),
    "another_reason": (_as(LO, AMPLITUDE, AMP), "it reads as candidates merger_partner_unknown"),
    "record_404": (_set(submissions_url(SPOTIFY), None), "spotify: its record is 404"),
    "record": (_set(LK, None, committed=True), "luckin: submissions_luckin.json is not committed"),
    "page": (_set(COINBASE_PAGE, None, committed=True), f"{COINBASE_PAGE} is not committed"),
    "not_html": (_primary("aacg", "0001145549-08-000165", "x.pdf"), "x.pdf is not HTML or text"),
}
NO_CUT = b"<p" + b"x" * 10**6 + b">"  # no ">" in its first 1,000,000 bytes
AFTER: dict[str, tuple[Change, str]] = {
    "document_404": (_set(_url("settling_agmh_0"), None), "ff12017a7_agmgroup.htm is 404"),
    "not_utf8": (_set(_url("settling_luckin_0"), BAD), "a2238583zf-1a.htm is empty or not UTF-8"),
    "empty": (_set(_url("settling_lotus_0"), b""), "tm236957-32_f4a.htm is empty or not UTF-8"),
    "no_cut_point": (_set(_url("settling_aacg_0"), NO_CUT), "h00839a2fv1za.htm has no cut point"),
    "prior_404": (_set(_url(PRIOR), None), "lcaa: a2242955zs-1a.htm is 404"),
    "index_404": (_set(filing_index_url(COINBASE, FIRST), None), f"index of {FIRST.dashed} is 404"),
    "header_twice": (_set(filing_index_url(COINBASE, FIRST), HEADERS), f"lists {HEADER} 2 times"),
    "listed_twice": (_set(filing_index_url(COINBASE, ROLE), TWICE), f"lists {RAW} 2 times"),
}
REFUSALS = {**BEFORE, **AFTER}
SKIPPED = {  # what the run says of a header page it cannot fetch, and the status the page answers
    "aacg: 0001145549-08-000023: 404": 404,
    "spotify: 0001628280-21-003168: UpstreamError": 502,
    "trans_american: 0001683168-24-000829: RateLimited": 429,  # its role statement's
}


@pytest.mark.parametrize("case", list(REFUSALS))
def test_a_refusal_writes_nothing_and_one_a_record_decides_asks_for_no_document(
    run: Runner, capsys: pytest.CaptureFixture[str], case: str
) -> None:
    change, said = REFUSALS[case]
    harness = run(change)
    assert said in _refused(harness, capsys)
    assert any("/Archives/" in url for url in harness.asked()) is (case in AFTER)


@pytest.mark.parametrize("prefix", ["submissions_spotify", "settling_luckin_0", PRIOR, INDEX])
def test_any_other_fetch_that_raises_still_refuses_the_run(
    run: Runner, capsys: pytest.CaptureFixture[str], prefix: str
) -> None:
    harness = run(None)
    harness.statuses[_url(prefix)] = 502
    err = _refused(harness, capsys)
    assert "UpstreamError" in err and _url(prefix) in err and err.count("not recorded") == 1


@pytest.mark.parametrize("case", list(SKIPPED))
def test_a_header_page_that_cannot_be_fetched_is_skipped_and_every_other_file_written(
    run: Runner, capsys: pytest.CaptureFixture[str], case: str
) -> None:
    skipped = f"settling_header_{'_'.join(case.split(': ')[:2])}.html"
    harness = run(None)
    harness.statuses[_url(skipped)] = SKIPPED[case]
    harness.module.main(["settling"])
    written = {name: BODIES[url] for name, url in WRITTEN if name != skipped}
    assert {n: (harness.edgar / n).read_bytes() for n in written} == written
    assert harness.held() == sorted({"manifest.json", *COMMITTED, *written})
    assert _manifest(harness).keys() == {"a.json", "b.json", *written}
    lines = capsys.readouterr().out.splitlines()
    assert [x for x in lines if "not recorded" in x] == [f"header not recorded: {case}"]
    size = TOTAL - len(BODIES[_url(skipped)])
    assert f"in all: {len(WRITTEN) - 1} files, {size:,} bytes (the manifest" in lines[-1]


def test_a_file_that_exists_already_is_never_overwritten(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    name = WRITTEN[-1][0]
    harness = run(_set(name, b"kept", committed=True))
    with pytest.raises(SystemExit):
        harness.module.main(["settling"])
    assert f"{name} exists already" in capsys.readouterr().err
    assert (harness.edgar / name).read_bytes() == b"kept"


@pytest.mark.parametrize("under", [0, 1])
def test_files_that_total_exactly_the_cap_are_written_and_one_byte_over_is_not(
    run: Runner, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, under: int
) -> None:
    harness = run(None)
    monkeypatch.setattr(harness.module.settling, "CAP", TOTAL - under)
    if under == 0:
        harness.module.main(["settling"])
        assert len(harness.held()) == len({*COMMITTED, *(n for n, _ in WRITTEN)}) + 1
        return
    err = _refused(harness, capsys)
    assert f"{TOTAL:,} bytes in {len(WRITTEN)} files, over {TOTAL - 1:,}. The largest:" in err
