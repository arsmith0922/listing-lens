"""What the mock serves the reading selector's tests (D94), written by hand: the six committed IPO
records and D86's files for four of them, three records in registration built on Xiao-I's, and for
each of the 21 filings its index.json, its header page, its index page and its main document when
one is fetched, each with a content type. The statements of the companies in registration other
than the one each reads are stand-ins: their accessions are not known here, and Austin's run
records the real ones. It also holds what a run should commit, keep and print, built by hand from
those, and the helpers that change a run or check one refused. Nothing touches the network."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from email.message import Message
from typing import Final, NamedTuple

import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.ingestion.endpoints import filing_document_url, filing_index_url, submissions_url
from listinglens.ingestion.payloads.header import header_document_name
from tests.conftest import EDGAR_FIXTURES_DIR
from tests.form25_record_support import Run

Row = tuple[str, str, str, str, str]  # accession, filing date, form, file number, primary document


class New(NamedTuple):
    stem: str
    cik: str
    name: str
    rows: tuple[Row, ...]


HACKER = New(
    "hacker_interstellar",
    "0002070237",
    "Hacker Interstellar Inc.",
    (
        ("0001213900-25-060101", "2025-07-01", "DRS", "377-08225", "d1.htm"),
        ("0001213900-25-080202", "2025-09-02", "DRS/A", "377-08225", "d2.htm"),
        ("0001213900-25-100303", "2025-11-03", "DRS/A", "377-08225", "d3.htm"),
        ("0001213900-26-000404", "2026-01-05", "DRS/A", "377-08225", "d4.htm"),
        ("0001213900-26-016452", "2026-02-13", "F-1", "333-293440", "ea024320208ex-fee_hacker.htm"),
        ("0001213900-26-041107", "2026-04-10", "F-1/A", "333-293440", "h1.htm"),
        ("0001213900-26-063318", "2026-06-12", "F-1/A", "333-293440", "h2.htm"),
        ("0001213900-26-085529", "2026-08-14", "F-1/A", "333-293440", "h3.htm"),
        ("0001213900-26-104731", "2026-10-09", "F-1/A", "333-293440", "h4.htm"),
        ("0001213900-26-120944", "2026-11-20", "F-1/A", "333-293440", "h5.htm"),
        ("0001213900-26-128116", "2026-12-10", "F-1/A", "333-293440", "ea0243202-22.htm"),
    ),
)
JINGRUI = New(
    "jingrui_wang_pu",
    "0001998284",
    "Jingrui Wang Pu Holdings Group Ltd.",
    (
        ("0001104659-25-025511", "2025-03-18", "F-1", "333-285871", "j1.htm"),
        ("0001104659-25-043322", "2025-05-02", "F-1/A", "333-285871", "j2.htm"),
        ("0001104659-25-056133", "2025-06-03", "F-1/A", "333-285871", "j3.htm"),
        ("9999999997-26-001188", "2026-07-10", "SEC STAFF ACTION", "333-285871", "filename1.pdf"),
        ("0001104659-26-098844", "2026-09-08", "F-1", "333-298785", "j4.htm"),
        ("0001104659-26-125497", "2026-11-12", "F-1/A", "333-298785", "tm2611036d2_f1a.htm"),
    ),
)
GUITAR = New(
    "guitar_group",
    "0002127447",
    "Guitar Group Ltd",
    (
        ("0001185185-26-002201", "2026-06-01", "DRS", "377-09305", "g1.htm"),
        ("0001185185-26-003302", "2026-08-03", "DRS/A", "377-09305", "g2.htm"),
        ("0001185185-26-005108", "2026-11-05", "F-1", "333-299847", "g3.htm"),
        ("0001185185-26-005604", "2026-11-25", "F-1/A", "333-299847", "guitarf1a1111726.htm"),
    ),
)
NEW: Final = (HACKER, JINGRUI, GUITAR)
IPOS: Final = {"aacg": "0001420529", "agmh": "0001705402", "aixi": "0001935172"} | {
    "luckin": "0001767582",
    "cnfinance": "0001733868",
    "ddc": "0001808110",
}
CIKS: Final = IPOS | {new.stem: new.cik for new in NEW}

# The 21 filings in the order the run takes them, each with the main document it fetches, if any.
FILINGS: Final[tuple[tuple[str, str, str | None], ...]] = (
    ("aacg", "0001145549-08-000165", "h00839b4e424b4.htm"),
    ("agmh", "0001213900-18-002113", "f424b4022018_agmgroup.htm"),
    ("aixi", "0001213900-23-019350", "f424b40323_xiaoicorp.htm"),
    ("luckin", "0001047469-19-003174", "a2238747z424b4.htm"),
    ("cnfinance", "0001193125-18-320893", "d544187d424b4.htm"),
    ("cnfinance", "0001193125-18-317180", None),
    ("cnfinance", "0001193125-18-318460", "d544187df1a.htm"),
    ("ddc", "0001213900-23-088829", "f424b41123_ddc.htm"),
    ("ddc", "0001213900-23-087762", "ff12023a7_ddc.htm"),
    ("hacker_interstellar", "0001213900-26-128116", "ea0243202-22.htm"),
    *(("hacker_interstellar", row[0], None) for row in HACKER.rows[4:10]),
    ("jingrui_wang_pu", "0001104659-26-125497", "tm2611036d2_f1a.htm"),
    ("jingrui_wang_pu", "0001104659-26-098844", None),
    ("jingrui_wang_pu", "9999999997-26-001188", "filename1.pdf"),
    ("guitar_group", "0001185185-26-005604", "guitarf1a1111726.htm"),
    ("guitar_group", "0001185185-26-005108", None),
)
D86: Final = frozenset(
    {"aacg", "agmh", "aixi", "luckin"}
)  # their 424B4's index and window committed
BIG: Final = "0001193125-18-320893"  # CNFinance's 424B4, served past the window
PDF: Final = b"%PDF-1.4\n%a stand-in for the staff action's letter\n"
COMMITTED: Final = {
    name: (EDGAR_FIXTURES_DIR / name).read_bytes()
    for name in (
        *(f"submissions_{stem}.json" for stem in IPOS),
        *(f"settling_index_{s}_{a}.json" for s, a, _ in FILINGS if s in D86),
        *(f"settling_{s}_{a}_{r}" for s, a, r in FILINGS if s in D86),
    )
}


def typed(kind: str, charset: str) -> str:
    """A Content-Type header with a charset parameter, built by the standard library."""
    header = Message()
    header["content-type"] = kind
    header.set_param("charset", charset)
    return str(header["content-type"])


def record(new: New) -> bytes:
    """A record in registration under the company's CIK and name, Xiao-I's but for its rows."""
    held = json.loads((EDGAR_FIXTURES_DIR / "submissions_aixi.json").read_bytes())
    held["cik"], held["name"], held["formerNames"] = new.cik.lstrip("0"), new.name, []
    recent: dict[str, list[object]] = {key: [] for key in held["filings"]["recent"]}
    for accession, filed, form, number, document in reversed(new.rows):
        values: dict[str, object] = {"accessionNumber": accession, "filingDate": filed}
        values |= {"form": form, "primaryDocDescription": form}
        values |= {"acceptanceDateTime": f"{filed}T16:30:00.000Z", "fileNumber": number}
        values |= {"primaryDocument": document, "core_type": form, "act": "33", "size": 1}
        values |= {"isXBRL": 0, "isInlineXBRL": 0, "isXBRLNumeric": None}
        for key, column in recent.items():
            column.append(values.get(key, ""))
    held["filings"] = {"recent": recent, "files": []}
    return (json.dumps(held) + "\n").encode()


def _index(cik: Cik, accession: AccessionNumber, raw: str | None) -> bytes:
    names = (*([] if raw is None else [raw]), header_document_name(accession), "ex23-1.htm")
    items = ",".join(f'{{"last-modified":"x","name":"{n}","type":"t","size":""}}' for n in names)
    folder = f"/Archives/edgar/data/{cik.bare}/{accession.bare}"
    return f'{{"directory":{{"item":[{items}],"name":"{folder}","parent-dir":"x"}}}}'.encode()


def document(accession: str, raw: str) -> bytes:
    """A main document's stand-in: about 2,000 bytes, or 200,000 for CNFinance's 424B4."""
    rows = 6_000 if accession == BIG else 60
    text = "".join(f"<p>{accession} {raw} line {n}</p>\n" for n in range(rows))
    return f"<html><body>\n{text}</body></html>\n".encode()


def served() -> tuple[dict[str, bytes], dict[str, str]]:
    """Each body the mock serves by URL, and each one's content type."""
    bodies: dict[str, bytes] = {}
    kinds: dict[str, str] = {}
    for new in NEW:
        bodies[submissions_url(Cik.parse(new.cik))] = record(new)
        kinds[submissions_url(Cik.parse(new.cik))] = "application/json"
    for stem, dashed, raw in FILINGS:
        cik, accession = Cik.parse(CIKS[stem]), AccessionNumber.parse(dashed)
        index = filing_index_url(cik, accession)
        held = COMMITTED.get(f"settling_index_{stem}_{dashed}.json")
        bodies[index], kinds[index] = held or _index(cik, accession, raw), "application/json"
        header = filing_document_url(cik, accession, header_document_name(accession))
        bodies[header] = f"<HTML><HEAD><TITLE>{dashed}</TITLE></HEAD></HTML>\n".encode()
        kinds[header] = "text/html"
        page = filing_document_url(cik, accession, f"{dashed}-index.htm")
        bodies[page] = (
            f'<html><head><meta charset="utf-8"></head><body>{dashed}{"." * 1200}'.encode()
        )
        kinds[page] = typed("text/html", "ISO-8859-1")
        if raw is not None:
            url = filing_document_url(cik, accession, raw)
            committed = COMMITTED.get(f"settling_{stem}_{dashed}_{raw}")
            bodies[url] = PDF if raw.endswith(".pdf") else committed or document(dashed, raw)
            kinds[url] = "application/pdf" if raw.endswith(".pdf") else "text/html"
    return bodies, kinds


BODIES, KINDS = served()
EDGAR = "tests/fixtures/edgar"
Change = Callable[[dict[str, bytes], dict[str, bytes]], None]


def urls(stem: str, dashed: str, raw: str | None) -> tuple[str, str, str, str | None]:
    cik, accession = Cik.parse(CIKS[stem]), AccessionNumber.parse(dashed)
    header = filing_document_url(cik, accession, header_document_name(accession))
    page = filing_document_url(cik, accession, f"{dashed}-index.htm")
    main = None if raw is None else filing_document_url(cik, accession, raw)
    return filing_index_url(cik, accession), header, page, main


def cut(body: bytes) -> bytes:
    """The window by hand: whole when 165,536 bytes or fewer, else through the last ">" before."""
    return body if len(body) <= 165_536 else body[: body.rfind(b">", 0, 165_536) + 1]


def committed_files() -> list[tuple[str, bytes]]:
    """Each file the run commits, in order, with its bytes, by hand."""
    files = [(f"submissions_{new.stem}.json", record(new)) for new in NEW]
    for stem, dashed, raw in FILINGS:
        index, header, page, main = urls(stem, dashed, raw)
        at = f"{stem}_{dashed}"
        files += [] if stem in D86 else [(f"reading_index_{at}.json", BODIES[index])]
        files += [(f"reading_header_{at}.html", BODIES[header])]
        files += [(f"reading_indexpage_{at}.htm", BODIES[page])]
        if main is not None and stem not in D86 and not main.endswith(".pdf"):
            files.append((f"reading_{at}_{raw}", cut(BODIES[main])))
    return files


KEPT = [(f"{s}_{a}_{r}", BODIES[str(urls(s, a, r)[3])]) for s, a, r in FILINGS if r is not None]


def said(path: str, body: bytes, http: str = "none", meta: str = "none") -> str:
    digest = hashlib.sha256(body).hexdigest()
    return (
        f"{path}: {len(body):,} bytes, sha256 {digest}, utf8 yes, charset http {http} meta {meta}"
    )


def printed() -> list[str]:
    """Every line the run prints before writing, in order, by hand."""
    lines = [said(f"{EDGAR}/submissions_{new.stem}.json", record(new)) for new in NEW]
    for stem, dashed, raw in FILINGS:
        index, header, page, main = urls(stem, dashed, raw)
        at = f"{stem}_{dashed}"
        if stem in D86:
            d86 = f"settling_index_{at}.json"
            lines.append(f"{stem}: reading_index_{at}.json: equals the committed {d86}: yes")
        else:
            lines.append(said(f"{EDGAR}/reading_index_{at}.json", BODIES[index]))
        lines.append(said(f"{EDGAR}/reading_header_{at}.html", BODIES[header]))
        lines.append(
            said(f"{EDGAR}/reading_indexpage_{at}.htm", BODIES[page], "ISO-8859-1", "utf-8")
        )
        if main is None:
            continue
        if main.endswith(".pdf"):
            lines.append(f"{stem}: {at}_{raw}: kept in .scratch/reading only, application/pdf")
        elif stem in D86:
            name = f"reading_{at}_{raw}: equals the committed settling_{at}_{raw}: yes"
            lines.append(f"{stem}: {name}")
        else:
            lines.append(said(f"{EDGAR}/reading_{at}_{raw}", cut(BODIES[main])))
        lines.append(said(f".scratch/reading/{at}_{raw}", BODIES[main]))
    total = sum(len(body) for _, body in committed_files())
    whole = sum(len(body) for _, body in KEPT)
    lines.append(
        f"69 files, {total:,} bytes in {EDGAR}, 12 documents, {whole:,} bytes in .scratch/reading"
    )
    return lines


def drop(url: str) -> Change:
    def change(bodies: dict[str, bytes], _: dict[str, bytes]) -> None:
        del bodies[url]

    return change


def with_rows(new: New, *rows: tuple[str, str, str, str, str], keep: int | None = None) -> Change:
    """The company's record served with these rows added, or with only its first rows kept."""
    changed = new._replace(rows=(*new.rows[:keep], *rows))

    def change(bodies: dict[str, bytes], _: dict[str, bytes]) -> None:
        bodies[submissions_url(Cik.parse(new.cik))] = record(changed)

    return change


def scratch(harness: Run) -> list[str]:
    folder = harness.edgar.parent / "scratch"
    return sorted(path.name for path in folder.iterdir()) if folder.exists() else []


def refused(harness: Run, capsys: pytest.CaptureFixture[str]) -> str:
    """The run refused: exit 1, nothing printed but the problems, nothing written anywhere."""
    with pytest.raises(SystemExit) as caught:
        harness.module.main(["reading"])
    assert caught.value.code == 1
    out, err = capsys.readouterr()
    assert out == "" and scratch(harness) == []
    assert (harness.edgar / "manifest.json").read_bytes() == harness.seeded
    assert harness.held() == sorted(["manifest.json", *COMMITTED])
    return err
