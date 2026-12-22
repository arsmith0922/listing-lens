"""The wholes selector (D97): the 13 whole prospectuses the earlier runs kept in .scratch/, each
checked against its committed window and, where the hash is of the same fetch, its recorded hash,
then compressed, decompressed and compared before anything is written. A file committed already is
skipped or refused by its recorded hash. The selector makes no request and is never handed the
transport. Small stand-ins are packed here, and every expectation is written by
hand."""

from __future__ import annotations

import hashlib
import json
import lzma
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

import pytest

from tests.form25_record_support import CONTACT, SEEDED, Run, harness_builder
from tests.statement_record_support import refused


class Copy(NamedTuple):
    folder: str  # in .scratch/
    window: str  # its committed window's prefix
    at: str  # its company and accession
    raw: str
    pages: str = "reading"  # its index page's prefix

    @property
    def name(self) -> str:
        return f"{self.at}_{self.raw}"

    @property
    def start(self) -> str:
        return f"{self.window}_{self.name}"

    @property
    def page(self) -> str:
        return f"{self.pages}_indexpage_{self.at}.htm"

    @property
    def url(self) -> str:
        return f"https://www.sec.gov/{self.at}/{self.raw}"

    @property
    def fetched(self) -> str:
        return f"2026-12-20T07:00:{COPIES.index(self):02d}+00:00"  # its index page's own


COPIES = (
    Copy("reading", "settling", "aacg_0001145549-08-000165", "h00839b4e424b4.htm"),
    Copy("reading", "settling", "agmh_0001213900-18-002113", "f424b4022018_agmgroup.htm"),
    Copy("reading", "settling", "aixi_0001213900-23-019350", "f424b40323_xiaoicorp.htm"),
    Copy("reading", "settling", "luckin_0001047469-19-003174", "a2238747z424b4.htm"),
    Copy("reading", "reading", "cnfinance_0001193125-18-320893", "d544187d424b4.htm"),
    Copy("reading", "reading", "cnfinance_0001193125-18-318460", "d544187df1a.htm"),
    Copy("reading", "reading", "ddc_0001213900-23-088829", "f424b41123_ddc.htm"),
    Copy("reading", "reading", "ddc_0001213900-23-087762", "ff12023a7_ddc.htm"),
    Copy("reading", "reading", "hacker_interstellar_0001213900-26-128116", "ea0243202-22.htm"),
    Copy("reading", "reading", "jingrui_wang_pu_0001104659-26-125497", "tm2611036d2_f1a.htm"),
    Copy("reading", "reading", "guitar_group_0001185185-26-005604", "guitarf1a1111726.htm"),
    Copy(
        "abandonment",
        "abandonment",
        "lafayette_energy_0001654954-25-003034",
        "lafa_s1a.htm",
        "abandonment",
    ),
    Copy(
        "statements",
        "statement",
        "fitness_fanatics_0001493152-26-049736",
        "formf-1a.htm",
        "statement",
    ),
)
AGM, GUITAR, FITNESS = COPIES[1], COPIES[10], COPIES[12]
Files = dict[str, bytes]
Entries = dict[str, dict[str, object]]
Change = Callable[[Files, Files, Entries], None]
Runner = Callable[[Change | None], Run]


def body(copy: Copy) -> bytes:
    lines = "".join(f"<p>{copy.at} line {n}</p>\n" for n in range(200))
    return f"<html><body>\n{lines}</body></html>\n".encode()


def _entry(name: str, url: str, fetched: str, whole: str | None = None) -> dict[str, object]:
    entry: dict[str, object] = {"file": name, "url": url, "fetched_at": fetched, "sha256": "0" * 64}
    return entry if whole is None else {**entry, "trimmed": True, "full_sha256": whole}


@pytest.fixture
def run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Runner:
    builder = harness_builder(tmp_path, monkeypatch)

    def _run(change: Change | None) -> Run:
        kept = {f"{c.folder}/{c.name}": body(c) for c in COPIES}
        committed = {c.start: body(c)[:100] for c in COPIES}
        entries: Entries = {}
        for c in COPIES:  # D86's hash is of an earlier fetch, so it is not this copy's
            whole = "f" * 64 if c.window == "settling" else hashlib.sha256(body(c)).hexdigest()
            entries[c.start] = _entry(c.start, c.url, "2026-01-03T00:00:00+00:00", whole)
            entries[c.page] = _entry(c.page, "u", c.fetched)
        if change is not None:
            change(kept, committed, entries)
        harness = builder({}, committed)
        text = json.dumps([*SEEDED, *entries.values()], indent=2, sort_keys=True)
        (harness.edgar / "manifest.json").write_text(text, encoding="utf-8", newline="\n")
        for name, held in kept.items():
            (tmp_path / "scratch" / name).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / "scratch" / name).write_bytes(held)
        monkeypatch.setattr(harness.module.wholes, "SCRATCH", tmp_path / "scratch")
        return harness

    return _run


def test_the_selector_is_listed_and_gated_like_the_others(
    run: Runner, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = run(None)
    module = harness.module
    assert "wholes" in module.SELECTORS and "wholes" in (module.__doc__ or "")
    assert module.wholes.PRESET == 9 | lzma.PRESET_EXTREME
    monkeypatch.delenv("LISTINGLENS_ALLOW_NETWORK")
    assert refused(harness, capsys, "wholes").startswith("Refusing to run")


def test_the_function_is_handed_the_writer_and_the_reader_and_never_the_transport(
    run: Runner, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    harness, handed = run(None), list[tuple[object, ...]]()

    def record_wholes(*given: object, **named: object) -> tuple[int, int]:
        handed.append((*given, *named.values()))
        return 0, 0

    monkeypatch.setattr(harness.module.wholes, "record_wholes", record_wholes)
    harness.module.main(["wholes"])
    capsys.readouterr()
    assert handed == [(harness.module.write_raw_fixture, harness.module._committed)]


def test_one_run_packs_each_copy_and_makes_no_request(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = run(None)
    before = harness.held()
    harness.module.main(["wholes"])
    captured = capsys.readouterr()
    names = [f"whole_{c.name}.xz" for c in COPIES]
    assert harness.seen == [] and harness.held() == sorted([*before, *names])
    entries = json.loads((harness.edgar / "manifest.json").read_bytes())
    assert len(entries) == 41 and entries[:2] == SEEDED
    lines, total = [], 0
    for c, name, entry in zip(COPIES, names, entries[28:], strict=True):
        packed, whole = (harness.edgar / name).read_bytes(), body(c)
        assert lzma.decompress(packed, format=lzma.FORMAT_XZ) == whole
        assert packed == lzma.compress(whole, preset=9 | lzma.PRESET_EXTREME)
        small, large = (hashlib.sha256(b).hexdigest() for b in (packed, whole))
        assert entry == {
            "file": name,
            "url": c.url,
            "fetched_at": c.fetched,
            "sha256": small,
            "compression": "xz",
            "whole_size": len(whole),
            "whole_sha256": large,
        }
        how = "" if c.window == "settling" else " and has its recorded hash"
        lines.append(
            f"tests/fixtures/edgar/{name}: {len(packed):,} bytes, sha256 {small}, "
            f"from {len(whole):,} bytes, sha256 {large}: begins with {c.start}{how}"
        )
        total += len(packed)
    out = captured.out.splitlines()
    assert out[:13] == lines and out[13].startswith("wrote whole_aacg_")
    assert out[13].endswith(" bytes) [xz]") and captured.err == "" and CONTACT not in captured.out
    assert out[-1] == f"in all: 13 files, {total:,} bytes (the manifest not counted)"


GUITARS = hashlib.sha256(body(GUITAR)).hexdigest()
LONGER = hashlib.sha256(body(GUITAR) + b" ").hexdigest()
THERE = f"whole_{GUITAR.name}.xz"


def lose(at: int, name: str) -> Change:
    """The run without this copy (0), committed window (1) or manifest entry (2)."""

    def change(kept: Files, committed: Files, entries: Entries) -> None:
        del (kept, committed, entries)[at][name]

    return change


def commit(*copies: Copy, whole: str | None = None) -> Change:
    """The run with these copies' files committed, each entry with its copy's hash, or this one."""

    def change(kept: Files, committed: Files, entries: Entries) -> None:
        for c in copies:
            name = f"whole_{c.name}.xz"
            digest = hashlib.sha256(kept[f"{c.folder}/{c.name}"]).hexdigest()
            committed[name] = b"packed " + c.at.encode()
            entries[name] = _entry(name, c.url, c.fetched) | {"whole_sha256": whole or digest}

    return change


def committed_without_its_copy(kept: Files, committed: Files, entries: Entries) -> None:
    commit(GUITAR)(kept, committed, entries)
    del kept[f"reading/{GUITAR.name}"]


REFUSED: dict[str, tuple[Change, str]] = {
    "no copy": (
        lose(0, f"reading/{GUITAR.name}"),
        f"not packed: .scratch/reading/{GUITAR.name} is not there",
    ),
    "another hash": (
        lambda kept, *_: kept.update({f"reading/{GUITAR.name}": body(GUITAR) + b" "}),
        f"not packed: {GUITAR.name} has sha256 {LONGER}, not {GUITARS}",
    ),
    "another start": (
        lambda kept, *_: kept.update({f"reading/{AGM.name}": b" " + body(AGM)}),
        f"not packed: {AGM.name} does not begin with {AGM.start}",
    ),
    "no window": (
        lose(1, AGM.start),
        f"not packed: {AGM.name} does not begin with {AGM.start}",
    ),
    "no index page": (
        lose(2, AGM.page),
        f"not packed: {AGM.page} is not in the manifest",
    ),
    "there": (
        lambda _, committed, __: committed.update({THERE: b"held"}),
        f"{THERE} exists already",
    ),
    "there from another copy": (commit(GUITAR, whole=LONGER), f"{THERE} exists already"),
    "there without its copy": (
        committed_without_its_copy,
        f"not packed: .scratch/reading/{GUITAR.name} is not there",
    ),
    "nothing left": (
        commit(*COPIES),
        "nothing to pack: all 13 whole documents are committed already",
    ),
}


@pytest.mark.parametrize("why", list(REFUSED))
def test_a_copy_that_disagrees_writes_nothing(
    run: Runner, capsys: pytest.CaptureFixture[str], why: str
) -> None:
    change, told = REFUSED[why]
    assert refused(run(change), capsys, "wholes") == told


def test_copies_committed_already_are_skipped_and_only_the_one_left_is_packed(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = run(commit(*COPIES[:12]))
    before = {name: (harness.edgar / name).read_bytes() for name in harness.held()}
    harness.module.main(["wholes"])
    out, name = capsys.readouterr().out.splitlines(), f"whole_{FITNESS.name}.xz"
    assert harness.seen == [] and harness.held() == sorted([*before, name])
    held = {file: (harness.edgar / file).read_bytes() for file in before}
    was, now = (json.loads(files["manifest.json"]) for files in (before, held))
    assert held | {"manifest.json": b""} == before | {"manifest.json": b""}
    assert now[:-1] == was and (now[-1]["file"], now[-1]["url"]) == (name, FITNESS.url)
    packed = (harness.edgar / name).read_bytes()
    assert lzma.decompress(packed) == body(FITNESS)
    assert out[0] == "skipped 12 whole documents committed already with the same hashes"
    assert out[1].startswith(f"tests/fixtures/edgar/{name}: {len(packed):,} bytes, sha256 ")
    assert [line.split()[1] for line in out[2:-1]] == [name, "edgar/manifest.json"]
    assert out[-1] == f"in all: 1 files, {len(packed):,} bytes (the manifest not counted)"


def test_a_copy_that_is_not_the_same_once_decompressed_writes_nothing(
    run: Runner, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = run(None)

    def _xz(whole: bytes) -> bytes:
        return lzma.compress(whole[:-1] if GUITAR.at.encode() in whole else whole)

    monkeypatch.setattr(harness.module.wholes, "_xz", _xz)
    told = f"not packed: {GUITAR.name} is not the same once decompressed"
    assert refused(harness, capsys, "wholes") == told
