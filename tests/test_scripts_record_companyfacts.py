from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path

import pytest
from pydantic import JsonValue

from listinglens.core.branding import user_agent
from tests.companyfacts_record_support import (
    COINBASE_URL,
    CONTACT,
    GE_URL,
    LOTUS_URL,
    LUCKIN_URL,
    NO_CONNECTION,
    ROUTES,
    SEEDED,
    TRANS_AMERICAN_URL,
    Run,
    companyfacts_served,
    document,
    harness_builder,
    routes_served,
)

# The companyfacts_routes selector (D88): Coinbase's and Lotus's companyfacts as the exact bytes
# the SEC sent, both fetched and checked before either is written, and nothing written at all on a
# refusal, which is one fixed line naming the company and the reason. Then the companyfacts
# selector, which no test drove before D88: its three files, written by the helpers it is handed.
# Everything is served by a mock into a temporary folder.
Builder = Callable[[dict[str, bytes]], Run]
NAMES = [name for name, _ in ROUTES]


@pytest.fixture
def run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Builder:
    return harness_builder(tmp_path, monkeypatch)


def _sha(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def _refused(harness: Run, capsys: pytest.CaptureFixture[str]) -> list[str]:
    with pytest.raises(SystemExit) as caught:
        harness.module.main(["companyfacts_routes"])
    assert caught.value.code == 1
    out, err = capsys.readouterr()
    assert out == ""
    return err.splitlines()


def test_the_selector_is_listed_documented_and_gated_like_the_others(
    run: Builder, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = run(routes_served())
    module = harness.module
    assert "companyfacts_routes" in module.SELECTORS
    assert "record_fixtures.py companyfacts_routes" in (module.__doc__ or "")
    companies = [tuple(company) for company in module.route_facts.COMPANIES]
    assert companies == [("coinbase", "0001679788"), ("lotus", "0001962746")]
    assert module.route_facts.CAP == 3_000_000
    monkeypatch.delenv("LISTINGLENS_ALLOW_NETWORK")
    with pytest.raises(SystemExit) as caught:
        module.main(["companyfacts_routes"])
    assert caught.value.code == 1 and harness.seen == [] and harness.untouched()


def test_one_run_records_both_documents_as_exact_bytes_with_their_manifest_entries(
    run: Builder,
) -> None:
    served = routes_served()
    harness = run(served)
    harness.module.main(["companyfacts_routes"])
    assert harness.held() == sorted(["manifest.json", *NAMES])
    entries = harness.entries()
    assert sorted(entries) == sorted(["a.json", "b.json", *NAMES])
    for name, url in ROUTES:
        assert (harness.edgar / name).read_bytes() == served[url], name
        entry = entries[name]
        assert (entry["url"], entry["sha256"]) == (url, _sha(served[url]))
        assert "trimmed" not in entry
    assert [entries[str(seeded["file"])] for seeded in SEEDED] == SEEDED
    assert harness.asked() == [COINBASE_URL, LOTUS_URL]  # nothing else, no submissions record
    assert {request.headers["user-agent"] for request in harness.seen} == {user_agent(CONTACT)}
    assert list(harness.nasdaq.iterdir()) == []


def test_the_run_prints_each_files_name_size_and_sha256_then_the_total(
    run: Builder, capsys: pytest.CaptureFixture[str]
) -> None:
    served = routes_served()
    harness = run(served)
    harness.module.main(["companyfacts_routes"])
    out, err = capsys.readouterr()
    coinbase, lotus = served[COINBASE_URL], served[LOTUS_URL]
    assert out.splitlines() == [
        f"wrote companyfacts_coinbase.json ({len(coinbase)} bytes) [raw]",
        f"wrote companyfacts_lotus.json ({len(lotus)} bytes) [raw]",
        f"companyfacts_coinbase.json: {len(coinbase):,} bytes, sha256 {_sha(coinbase)}",
        f"companyfacts_lotus.json: {len(lotus):,} bytes, sha256 {_sha(lotus)}",
        "wrote edgar/manifest.json (4 entries, 2 new)",
        f"in all: 2 files, {len(coinbase) + len(lotus):,} bytes (the manifest not counted)",
    ]
    assert err == ""


def test_the_second_document_failing_leaves_the_first_unwritten(
    run: Builder, capsys: pytest.CaptureFixture[str]
) -> None:
    """Both are fetched and checked before either is written: Coinbase passed, then Lotus was
    refused, and no Coinbase file exists."""
    harness = run(routes_served())
    harness.status[LOTUS_URL] = 404
    assert _refused(harness, capsys) == ["not recorded: lotus: the SEC answered 404, not 200"]
    assert harness.asked() == [COINBASE_URL, LOTUS_URL]
    assert harness.untouched()


REFUSALS = [
    pytest.param(COINBASE_URL, 404, None, "coinbase: the SEC answered 404, not 200", id="c404"),
    pytest.param(LOTUS_URL, 503, None, "lotus: the fetch failed (UpstreamError)", id="l503"),
    pytest.param(
        COINBASE_URL, NO_CONNECTION, None, "coinbase: the fetch failed (UpstreamError)", id="cdown"
    ),
    pytest.param(
        COINBASE_URL,
        None,
        b"<html>busy</html>",
        "coinbase: the document is not a JSON object",
        id="c_html",
    ),
    pytest.param(
        COINBASE_URL,
        None,
        b'{"cik":\x80}',
        "coinbase: the document is not a JSON object",
        id="c_not_text",
    ),
    pytest.param(LOTUS_URL, None, b"[]", "lotus: the document is not a JSON object", id="l_list"),
    pytest.param(
        COINBASE_URL,
        None,
        document("1679789"),
        "coinbase: its cik is not 0001679788",
        id="c_other_cik",
    ),
    pytest.param(
        LOTUS_URL,
        None,
        document('"0001962747"'),
        "lotus: its cik is not 0001962746",
        id="l_other_cik",
    ),
    pytest.param(
        LOTUS_URL, None, document("1962746.0"), "lotus: its cik is not 0001962746", id="l_float"
    ),
    pytest.param(
        LOTUS_URL, None, b'{"entityName":"X"}', "lotus: its cik is not 0001962746", id="l_no_cik"
    ),
]


@pytest.mark.parametrize(("url", "status", "body", "line"), REFUSALS)
def test_each_refusal_writes_nothing_and_says_the_company_and_the_reason_in_one_line(
    run: Builder,
    capsys: pytest.CaptureFixture[str],
    url: str,
    status: int | None,
    body: bytes | None,
    line: str,
) -> None:
    served = routes_served()
    if body is not None:
        served[url] = body
    harness = run(served)
    if status is not None:
        harness.status[url] = status
    assert _refused(harness, capsys) == [f"not recorded: {line}"]
    assert harness.untouched()


@pytest.mark.parametrize("stem", ["coinbase", "lotus"])
def test_a_file_that_exists_already_is_never_rewritten_and_nothing_is_fetched(
    run: Builder, capsys: pytest.CaptureFixture[str], stem: str
) -> None:
    harness = run(routes_served())
    name = f"companyfacts_{stem}.json"
    (harness.edgar / name).write_bytes(b"kept")
    assert _refused(harness, capsys) == [f"not recorded: {stem}: {name} exists already"]
    assert (harness.edgar / name).read_bytes() == b"kept"
    assert harness.seen == [] and harness.untouched(name)


def test_a_document_of_exactly_3_000_000_bytes_is_recorded(run: Builder) -> None:
    served = routes_served()
    served[LOTUS_URL] = document('"0001962746"', 3_000_000)
    assert len(served[LOTUS_URL]) == 3_000_000
    harness = run(served)
    harness.module.main(["companyfacts_routes"])
    assert (harness.edgar / "companyfacts_lotus.json").read_bytes() == served[LOTUS_URL]


def test_a_document_of_3_000_001_bytes_is_refused_with_its_size(
    run: Builder, capsys: pytest.CaptureFixture[str]
) -> None:
    served = routes_served()
    served[LOTUS_URL] = document('"0001962746"', 3_000_001)
    assert len(served[LOTUS_URL]) == 3_000_001
    harness = run(served)
    assert _refused(harness, capsys) == [
        "not recorded: lotus: 3,000,001 bytes, over the 3,000,000-byte cap"
    ]
    assert harness.untouched()


COMPANYFACTS = [
    "companyfacts_trans_american.json",
    "companyfacts_luckin.json",
    "companyfacts_ge_edge.json",
]


def test_the_companyfacts_selector_keeps_two_documents_as_sent_and_trims_ges(run: Builder) -> None:
    served = companyfacts_served()
    harness = run(served)
    harness.module.main(["companyfacts"])
    assert harness.held() == sorted(["manifest.json", *COMPANYFACTS])
    assert harness.asked() == [TRANS_AMERICAN_URL, LUCKIN_URL, GE_URL]
    entries = harness.entries()
    for name, url in zip(COMPANYFACTS[:2], (TRANS_AMERICAN_URL, LUCKIN_URL), strict=True):
        assert (harness.edgar / name).read_bytes() == served[url], name
        assert (entries[name]["url"], entries[name]["sha256"]) == (url, _sha(served[url]))
        assert "trimmed" not in entries[name]
    ge = (harness.edgar / COMPANYFACTS[2]).read_bytes()
    kept = json.loads(ge)["facts"]["us-gaap"]
    assert sorted(kept) == ["A0", "A1", "A2", "A3", "A4", "C_null_fy", "D_euro"]  # plain dropped
    assert ge == json.dumps(json.loads(ge), sort_keys=True, separators=(",", ":")).encode()
    assert (entries[COMPANYFACTS[2]]["sha256"], entries[COMPANYFACTS[2]]["trimmed"]) == (
        _sha(ge),
        True,
    )


def test_the_companyfacts_selector_writes_through_the_helpers_it_is_handed(
    run: Builder, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = run(companyfacts_served())
    module = harness.module
    calls: list[str] = []
    raw, fixture, trim = module.write_raw_fixture, module.write_fixture, module.trim_companyfacts

    def spy_raw(filename: str, body: bytes, url: str) -> None:
        calls.append(f"write_raw_fixture {filename}")
        raw(filename, body, url)

    def spy_fixture(
        filename: str, data: JsonValue, url: str, trimmed: bool, *, compact: bool = False
    ) -> None:
        calls.append(f"write_fixture {filename} trimmed={trimmed} compact={compact}")
        fixture(filename, data, url, trimmed, compact=compact)

    def spy_trim(doc: dict[str, JsonValue]) -> dict[str, JsonValue]:
        calls.append(f"trim_companyfacts cik={doc['cik']}")
        kept: dict[str, JsonValue] = trim(doc)
        return kept

    monkeypatch.setattr(module, "write_raw_fixture", spy_raw)
    monkeypatch.setattr(module, "write_fixture", spy_fixture)
    monkeypatch.setattr(module, "trim_companyfacts", spy_trim)
    module.main(["companyfacts"])
    assert calls == [
        f"write_raw_fixture {COMPANYFACTS[0]}",
        f"write_raw_fixture {COMPANYFACTS[1]}",
        "trim_companyfacts cik=40545",
        f"write_fixture {COMPANYFACTS[2]} trimmed=True compact=True",
    ]
