"""The fresh selector (D98): five prospectuses no code of ours had read when the word lists were
frozen. The five index pages are asked for first, and each must hold its company's CIK, type the one
file named here as 424B4 and give the filing date named here. Only then are the five documents asked
for, and each is compressed whole. A refusal writes nothing. The mock serves small stand-ins, and
every expectation is written by hand."""

from __future__ import annotations

import hashlib
import json
import lzma
from pathlib import Path
from typing import NamedTuple

import pytest

from tests.conftest import EDGAR_FIXTURES_DIR
from tests.form25_record_support import CONTACT, SEEDED, Run, harness_builder
from tests.reading_record_support import drop, said
from tests.statement_record_support import Bodies, Change, Runner, refused, serve
from tests.test_payloads_index_page import FORMAT, _doc, _page, _table


class Company(NamedTuple):
    stem: str
    cik: str
    accession: str
    raw: str
    filed: str

    @property
    def at(self) -> str:
        return f"{self.stem}_{self.accession}"

    def url(self, name: str) -> str:
        folder = f"{int(self.cik)}/{self.accession.replace('-', '')}"
        return f"https://www.sec.gov/Archives/edgar/data/{folder}/{name}"

    @property
    def page(self) -> str:
        return self.url(f"{self.accession}-index.htm")

    @property
    def main(self) -> str:
        return self.url(self.raw)

    @property
    def files(self) -> tuple[str, str]:
        return f"fresh_indexpage_{self.at}.htm", f"fresh_{self.at}_{self.raw}.xz"


ROWS = (
    "xiangtai 0001735556 0001144204-19-008850 tv513951_424b4.htm 2019-02-19",
    "nip_group 0001966233 0001104659-24-082834 tm233357-31_424b4.htm 2024-07-26",
    "pony_ai 0001969302 0001104659-24-123680 tm2310344-35_424b4.htm 2024-11-27",
    "darkiris 0002058584 0001641172-25-022921 form424b4.htm 2025-08-11",
    "spacex 0001181412 0001628280-26-042639 spaceexplorationtechnologi.htm 2026-06-12",
)
XIANGTAI, NIP, PONY, DARKIRIS, SPACEX = FIVE = tuple(Company(*row.split()) for row in ROWS)
PAGES, MAINS = [c.page for c in FIVE], [c.main for c in FIVE]


def dated(day: str) -> str:
    """The date as the recorded index pages give it, beside the time the filing was accepted."""
    return (
        f'<div class="infoHead">Filing Date</div>\r\n         <div class="info">{day}</div>\r\n'
        '<div class="infoHead">Accepted</div>\r\n<div class="info">2030-01-01 16:08:39</div>'
    )


def page(c: Company, *names: str, kind: str = "424B4", cik: str = "", dates: str = "") -> bytes:
    """The company's index page, typing these files as this form, or its own one as 424B4."""
    rows = [_doc(str(n), "x", name, kind) for n, name in enumerate(names or (c.raw,), 1)]
    listed = _table(FORMAT, *rows, _doc("9", "x", "g1.jpg", "GRAPHIC"))
    tail = f"{dates or dated(c.filed)}<p>CIK={cik or c.cik}</p>\r\n"
    return _page(listed, named=c.accession) + tail.encode()


def body(c: Company) -> bytes:
    lines = "".join(f"<p>{c.at} \u201cline\u201d {n}</p>\r\n" for n in range(200))
    return f"<html><body>\r\n{lines}</body></html>\r\n".encode()


def xz(c: Company) -> bytes:
    return lzma.compress(body(c), format=lzma.FORMAT_XZ, preset=9 | lzma.PRESET_EXTREME)


@pytest.fixture
def run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Runner:
    builder = harness_builder(tmp_path, monkeypatch)

    def _run(change: Change | None) -> Run:
        bodies = {c.page: page(c) for c in FIVE} | {c.main: body(c) for c in FIVE}
        committed: Bodies = {}
        if change is not None:
            change(bodies, committed)
        return builder(bodies, committed)

    return _run


def test_the_five_are_the_ones_the_architect_named(run: Runner) -> None:
    assert [tuple(case) for case in run(None).module.fresh.FRESH] == [tuple(c) for c in FIVE]


def test_the_gate_is_checked_before_anything_else(
    run: Runner, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = run(None)
    assert "fresh" in harness.module.SELECTORS and " fresh " in (harness.module.__doc__ or "")

    def built(*_: object, **__: object) -> None:
        raise AssertionError("the settings or the transport were built behind a closed gate")

    monkeypatch.setattr(harness.module, "Settings", built)
    monkeypatch.setattr(harness.module, "EdgarTransport", built)
    monkeypatch.delenv("LISTINGLENS_ALLOW_NETWORK")
    assert refused(harness, capsys, "fresh").startswith("Refusing to run")
    assert harness.seen == []


def test_one_run_asks_for_five_pages_then_five_documents_and_commits_each(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = run(None)
    harness.module.main(["fresh"])
    captured = capsys.readouterr()
    assert harness.asked() == [*PAGES, *MAINS]
    lines, wrote, total = [], [], 0
    entries = list[dict[str, object]]()
    for c in FIVE:
        (listing, packed), index, whole, small = c.files, page(c), body(c), xz(c)
        assert (harness.edgar / listing).read_bytes() == index
        assert (harness.edgar / packed).read_bytes() == small and lzma.decompress(small) == whole
        hashes = [hashlib.sha256(held).hexdigest() for held in (index, small, whole)]
        lines += [
            f"{said(f'tests/fixtures/edgar/{listing}', index)}, filed {c.filed}",
            f"tests/fixtures/edgar/{packed}: {len(small):,} bytes, sha256 {hashes[1]}, "
            f"from {len(whole):,} bytes, sha256 {hashes[2]}",
        ]
        wrote.append(f"wrote {listing} ({len(index)} bytes) [raw]")
        wrote.append(f"wrote {packed} ({len(small)} bytes) [xz]")
        entries.append({"file": listing, "url": c.page, "sha256": hashes[0]})
        entries.append({"file": packed, "url": c.main, "sha256": hashes[1]})
        entries[-1] |= {"compression": "xz", "whole_size": len(whole), "whole_sha256": hashes[2]}
        total += len(index) + len(small)
    held = json.loads((harness.edgar / "manifest.json").read_bytes())
    assert held[:2] == SEEDED and all(entry.pop("fetched_at") for entry in held[2:])
    assert held[2:] == entries
    assert harness.held() == sorted(["manifest.json", *(name for c in FIVE for name in c.files)])
    wrote.append("wrote edgar/manifest.json (12 entries, 10 new)")
    last = f"in all: 10 files, {total:,} bytes (the manifest not counted)"
    assert captured.out.splitlines() == [*lines, *wrote, last]
    assert captured.err == "" and CONTACT not in captured.out


def there(name: str) -> Change:
    return lambda _, committed: committed.update({name: b"held"})


TOTAL = sum(len(page(c)) + len(xz(c)) for c in FIVE)
NIPS = "not recorded: nip_group: the index page of 0001104659-24-082834"
WRONG = {  # what is served as NIP Group's index page, and what the run says of it
    "another cik": (page(NIP, cik="0001966234"), "does not hold CIK 0001966233"),
    "none typed": (page(NIP, kind="424B3"), "types nothing as 424B4, not one file"),
    "two typed": (
        page(NIP, NIP.raw, "b.htm"),
        "types tm233357-31_424b4.htm, b.htm as 424B4, not one file",
    ),
    "another file": (page(NIP, "b.htm"), "types b.htm as 424B4, not tm233357-31_424b4.htm"),
    "another date": (
        page(NIP, dates=dated("2024-07-25")),
        "gives 2024-07-25 as its filing date, not 2024-07-26",
    ),
    "no date": (
        page(NIP, dates="<p>2024-07-26</p>"),
        "gives no date as its filing date, not 2024-07-26",
    ),
    "two dates": (
        page(NIP, dates=dated("2024-07-26") + dated("2024-07-27")),
        "gives 2024-07-26, 2024-07-27 as its filing date, not 2024-07-26",
    ),
}
REFUSED: dict[str, tuple[Change, str, int]] = {  # the change, the line, the requests made
    **{why: (serve(NIP.page, held), f"{NIPS} {told}", 5) for why, (held, told) in WRONG.items()},
    "page 404": (drop(NIP.page), f"{NIPS} is 404", 5),
    "document 404": (drop(PONY.main), "not recorded: pony_ai: tm2310344-35_424b4.htm is 404", 10),
    "empty": (serve(PONY.main, b""), "not recorded: pony_ai: tm2310344-35_424b4.htm is empty", 10),
    "not utf-8": (
        serve(PONY.main, b"<p>\x93firm commitment\x94</p>"),
        "not recorded: pony_ai: tm2310344-35_424b4.htm is not UTF-8",
        10,
    ),
    "page there": (there(SPACEX.files[0]), f"{SPACEX.files[0]} exists already", 10),
    "document there": (there(SPACEX.files[1]), f"{SPACEX.files[1]} exists already", 10),
    "over the cap": (
        serve(XIANGTAI.page, page(XIANGTAI) + b" " * (3_000_001 - TOTAL)),
        "3,000,001 bytes in 10 files, over 3,000,000",
        10,
    ),
}


@pytest.mark.parametrize("why", list(REFUSED))
def test_anything_that_disagrees_writes_nothing(
    run: Runner, capsys: pytest.CaptureFixture[str], why: str
) -> None:
    change, told, asked = REFUSED[why]
    harness = run(change)
    assert refused(harness, capsys, "fresh") == told
    assert harness.asked() == [*PAGES, *MAINS][:asked]


def test_exactly_the_cap_is_recorded(run: Runner) -> None:
    harness = run(serve(XIANGTAI.page, page(XIANGTAI) + b" " * (3_000_000 - TOTAL)))
    harness.module.main(["fresh"])
    assert sum((harness.edgar / n).stat().st_size for c in FIVE for n in c.files) == 3_000_000


def reasons(harness: Run, capsys: pytest.CaptureFixture[str]) -> list[str]:
    """The run refused: exit 1, its reasons and nothing else printed, and nothing written."""
    with pytest.raises(SystemExit) as caught:
        harness.module.main(["fresh"])
    out, err = capsys.readouterr()
    assert (caught.value.code, out, CONTACT in err, harness.untouched()) == (1, "", False, True)
    return err.splitlines()


def test_every_reason_of_every_refused_page_is_printed_in_one_run(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    def change(bodies: Bodies, _: Bodies) -> None:
        del bodies[XIANGTAI.page]
        bodies[PONY.page] = page(PONY, "b.htm", cik="0001969303", dates=dated("2024-11-26"))
        bodies[DARKIRIS.page] = b"<p>CIK=0002058584</p>" + dated("2025-08-11").encode()

    harness = run(change)
    harness.statuses[SPACEX.page] = 503  # asked for again until the transport gives up
    lines, pony = reasons(harness, capsys), "pony_ai: the index page of 0001104659-24-123680"
    assert lines[:4] == [
        "not recorded: xiangtai: the index page of 0001144204-19-008850 is 404",
        f"not recorded: {pony} does not hold CIK 0001969302",
        f"not recorded: {pony} types b.htm as 424B4, not tm2310344-35_424b4.htm",
        f"not recorded: {pony} gives 2024-11-26 as its filing date, not 2024-11-27",
    ]
    assert lines[4].startswith("not recorded: darkiris: MalformedPayload: ")
    assert lines[5].startswith("not recorded: spacex: UpstreamError: ") and len(lines) == 6
    assert list(dict.fromkeys(harness.asked())) == PAGES


def test_every_refused_document_is_named_in_one_run(
    run: Runner, capsys: pytest.CaptureFixture[str]
) -> None:
    def change(bodies: Bodies, _: Bodies) -> None:
        bodies[NIP.main] = b""
        del bodies[SPACEX.main]

    assert reasons(run(change), capsys) == [
        "not recorded: nip_group: tm233357-31_424b4.htm is empty",
        "not recorded: spacex: spaceexplorationtechnologi.htm is 404",
    ]


def test_a_document_that_does_not_come_back_the_same_writes_nothing(
    run: Runner, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = run(None)

    def _xz(whole: bytes) -> bytes:
        return lzma.compress(whole[:-1] if b"darkiris" in whole else whole)

    monkeypatch.setattr(harness.module.fresh, "_xz", _xz)
    told = "not recorded: darkiris: form424b4.htm is not the same once decompressed"
    assert refused(harness, capsys, "fresh") == told


RECORDED = {  # three index pages as recorded, each date read off the page by hand
    "reading_indexpage_aacg_0001145549-08-000165.htm": "2008-01-29",
    "reading_indexpage_cnfinance_0001193125-18-320893.htm": "2018-11-07",
    "statement_indexpage_fitness_fanatics_0001493152-26-053883.htm": "2026-11-24",
}


@pytest.mark.parametrize("name", list(RECORDED))
def test_the_date_is_read_from_the_pages_as_the_sec_serves_them(run: Runner, name: str) -> None:
    held = (EDGAR_FIXTURES_DIR / name).read_bytes()
    assert run(None).module.fresh.filing_dates(held) == [RECORDED[name]]
