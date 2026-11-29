"""The six Form 25s of the recorded companies (D81), which scripts/record_fixtures.py records with
its form25 selector: for each, the filing's index (index.json) under the company's own CIK and
the raw primary document that index lists, both as the exact bytes the SEC sent. An exchange's
25-NSE is an XML form whose record names its rendering, xsl{style}/{name}; the raw document is
{name}. Nothing at all is written unless every example is in the committed submissions fixture
with its form and document, its index lists the raw document exactly once, each document is
UTF-8 and not a scan (an XML form begins with its declaration, an HTML cover prints 12d2-2), no
file it would write exists already, and the files come to no more than 3 MB. It lives here, like
record_lucid.py, so the recorder stays under the line cap; record_fixtures.py imports it by bare
name and hands it its writer."""

from __future__ import annotations

import re
import sys
from collections.abc import Callable
from typing import NamedTuple

from pydantic import BaseModel, ConfigDict, Field

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.ingestion.endpoints import filing_document_url, filing_index_url
from listinglens.ingestion.payloads.archives import ArchivesIndex
from listinglens.ingestion.transport import EdgarTransport


class Form25Example(NamedTuple):
    stem: str
    cik: str  # the company whose record lists it; its directory is the one fetched
    accession: str
    form: str
    listed: str  # the primary document as the committed record names it
    record: str  # the committed submissions fixture that lists it


_XSL = "xslF25X02/primary_doc.xml"
FORM25_EXAMPLES = (
    Form25Example(
        "lucid_25", "0001811210", "0001104659-21-095409", "25", "tm2120294d7_25.htm",
        "submissions_lucid.json",
    ),  # Lucid's own, to the NYSE: D79's exchange transfer, the HTML example
    Form25Example(
        "lucid_25nse", "0001811210", "0001354457-21-001150", "25-NSE", _XSL,
        "submissions_lucid.json",
    ),  # its public warrants
    Form25Example(
        "lcaa_25nse", "0001841024", "0001354457-24-000106", "25-NSE", _XSL,
        "submissions_lcaa.json",
    ),
    Form25Example(
        "luckin_25nse", "0001767582", "0001354457-20-000301", "25-NSE", _XSL,
        "submissions_luckin.json",
    ),
    Form25Example(
        "puda_25nse", "0001162747", "0001143313-11-000114", "25-NSE", _XSL,
        "submissions_puda.json",
    ),  # filed by NYSE American under its own CIK; fetched under Puda's
    Form25Example(
        "credit_suisse_25nse", "0001053092", "0001143362-23-000495", "25-NSE", _XSL,
        "submissions_credit_suisse.json",
    ),
)  # fmt: skip
CAP = 3_000_000  # bytes, as for the other recorders (D77)
_RAW = re.compile(r"(?:xsl[A-Za-z0-9_]+/)?([A-Za-z0-9][A-Za-z0-9._-]*)")
_SUFFIXES = (".xml", ".htm", ".html")

WriteRaw = Callable[[str, bytes, str], None]  # filename, exact bytes, url
Exists = Callable[[str], bool]  # whether a fixture of that name exists already
Committed = Callable[[str], bytes | None]  # a committed fixture's bytes, or None


class _Recent(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    accession_number: list[str] = Field(alias="accessionNumber")
    form: list[str]
    primary_document: list[str] = Field(alias="primaryDocument")


class _Filings(BaseModel):
    model_config = ConfigDict(extra="ignore")

    recent: _Recent


class _Record(BaseModel):
    model_config = ConfigDict(extra="ignore")

    filings: _Filings


def raw_name(listed: str) -> str | None:
    """The raw document behind a listed primary document: the name itself, or the name after one
    xsl{style}/ rendering prefix. None when it is neither."""
    match = _RAW.fullmatch(listed)
    return None if match is None else match.group(1)


def _listed_problem(example: Form25Example, committed: bytes | None) -> str | None:
    """Why the committed record does not list this example as given, or None when it does."""
    if committed is None:
        return f"{example.record} is not committed"
    recent = _Record.model_validate_json(committed).filings.recent
    rows = [i for i, a in enumerate(recent.accession_number) if a == example.accession]
    if len(rows) != 1:
        return f"{example.record} lists {example.accession} {len(rows)} times"
    form, listed = recent.form[rows[0]], recent.primary_document[rows[0]]
    if (form, listed) != (example.form, example.listed):
        return f"{example.record} has {example.accession} as {form} {listed!a}"
    name = raw_name(listed)
    if name is None or not name.endswith(_SUFFIXES):
        return f"{listed!a} names no XML or HTML document"
    return None


def _document_problem(name: str, listed: int, document: bytes | None) -> str | None:
    """Why the index or the document cannot be recorded, or None when both can."""
    if listed != 1:
        return f"the index lists {listed} {name}"
    if document is None:
        return f"{name} is 404"
    if not document:
        return f"{name} is empty"
    try:
        text = document.decode("utf-8")
    except UnicodeDecodeError:
        return f"{name} is not UTF-8"
    if name.endswith(".xml") and not text.lstrip("\ufeff \t\r\n").startswith("<?xml"):
        return f"{name} does not begin with an XML declaration"
    if not name.endswith(".xml") and "12d2-2" not in text:
        return f"{name} does not print 12d2-2, as a Form 25 cover does"
    return None


def _get(transport: EdgarTransport, url: str) -> bytes | None:
    """The exact bytes, or None for a 404; any other failure stops the run before a write."""
    response = transport.get(url)
    if response.status_code == 404:
        return None
    return response.raise_for_status().content


def record_form25(
    transport: EdgarTransport, write_raw: WriteRaw, exists: Exists, committed: Committed
) -> tuple[int, int]:
    """For each example, check the committed record lists it, fetch its index under the company's
    CIK, then the raw document it lists; and only when every check has passed, write each file as
    the exact bytes the SEC sent. Returns how many files were written and their bytes in all."""
    fetched: list[tuple[str, str, bytes]] = []  # filename, url, exact bytes
    problems: list[str] = []
    lines: list[str] = []
    for example in FORM25_EXAMPLES:
        problem = _listed_problem(example, committed(example.record))
        name = raw_name(example.listed)
        if problem is not None or name is None:  # _listed_problem names every bad name
            problems.append(f"not recorded: {example.stem}: {problem}")
            continue
        cik, accession = Cik.parse(example.cik), AccessionNumber.parse(example.accession)
        index_url = filing_index_url(cik, accession)
        index = _get(transport, index_url)
        if index is None:
            problems.append(f"not recorded: {example.stem}: no index under CIK {cik.padded}")
            continue
        items = ArchivesIndex.model_validate_json(index).directory.item
        listed = sum(1 for item in items if item.name == name)
        url = filing_document_url(cik, accession, name)
        document = _get(transport, url) if listed == 1 else None
        problem = _document_problem(name, listed, document)
        if problem is not None or document is None:  # _document_problem names a missing one
            problems.append(f"not recorded: {example.stem}: {problem}")
            continue
        suffix = name[name.rindex(".") :]
        fetched.append((f"archives_index_{example.stem}.json", index_url, index))
        fetched.append((f"form25_{example.stem}{suffix}", url, document))
        lines.append(
            f"confirmed {example.stem}: {example.accession} is a {example.form} in "
            f"{example.record}, and its index lists {name} once"
        )
    problems += [f"not recorded: {name} exists" for name, _, _ in fetched if exists(name)]
    total = sum(len(body) for _, _, body in fetched)
    if total > CAP:
        problems.append(f"not recorded: {total:,} bytes, over the 3 MB cap")
    if problems:
        for problem in problems:
            print(problem, file=sys.stderr)
        raise SystemExit(1)
    for line in lines:
        print(line)
    for filename, url, content in fetched:
        write_raw(filename, content, url)
    return len(fetched), total
