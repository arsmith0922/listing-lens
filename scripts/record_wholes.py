"""The 12 whole prospectuses (D97), packed by scripts/record_fixtures.py's wholes selector from the
copies the reading and abandonment runs kept in .scratch/, for the tests of a statement's sections.
It makes no request and is never handed the transport. Each copy must begin with its committed
window, and have the whole document's recorded hash where that hash is of the same fetch. The four
424B4s first recorded by D86 were fetched again for .scratch/, 6 bytes longer, so their hashes are
printed and not compared. Each is compressed, decompressed again and compared with its copy before
anything is written, and any failure writes nothing. One line is printed for each file."""

from __future__ import annotations

import hashlib
import lzma
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Final, NamedTuple

from pydantic import BaseModel, ConfigDict, TypeAdapter
from reading_cases import Refused
from record_reading import EDGAR, Committed, Fields, WriteRaw, _stop

SCRATCH = Path(__file__).resolve().parent.parent / ".scratch"  # ignored by git
PRESET: Final = 9 | lzma.PRESET_EXTREME
_AT: Final = re.compile(r"(.+_[0-9]{10}-[0-9]{2}-[0-9]{6})_.+")  # company and accession


class Whole(NamedTuple):
    folder: str  # the run that kept it, its folder in .scratch/ and its index page's prefix
    window: str  # its committed window's prefix: settling when D86 recorded that at another fetch
    name: str  # the kept copy's own name


WHOLES: Final = (
    Whole("reading", "settling", "aacg_0001145549-08-000165_h00839b4e424b4.htm"),
    Whole("reading", "settling", "agmh_0001213900-18-002113_f424b4022018_agmgroup.htm"),
    Whole("reading", "settling", "aixi_0001213900-23-019350_f424b40323_xiaoicorp.htm"),
    Whole("reading", "settling", "luckin_0001047469-19-003174_a2238747z424b4.htm"),
    Whole("reading", "reading", "cnfinance_0001193125-18-320893_d544187d424b4.htm"),
    Whole("reading", "reading", "cnfinance_0001193125-18-318460_d544187df1a.htm"),
    Whole("reading", "reading", "ddc_0001213900-23-088829_f424b41123_ddc.htm"),
    Whole("reading", "reading", "ddc_0001213900-23-087762_ff12023a7_ddc.htm"),
    Whole("reading", "reading", "hacker_interstellar_0001213900-26-128116_ea0243202-22.htm"),
    Whole("reading", "reading", "jingrui_wang_pu_0001104659-26-125497_tm2611036d2_f1a.htm"),
    Whole("reading", "reading", "guitar_group_0001185185-26-005604_guitarf1a1111726.htm"),
    Whole("abandonment", "abandonment", "lafayette_energy_0001654954-25-003034_lafa_s1a.htm"),
)


class Entry(BaseModel):
    """What the packing reads of a fixture's manifest entry."""

    model_config = ConfigDict(extra="ignore")

    file: str
    url: str
    fetched_at: str
    full_sha256: str | None = None


_MANIFEST: Final = TypeAdapter(list[Entry])


class Packed(NamedTuple):
    name: str
    url: str
    body: bytes
    fields: Fields
    line: str


def _xz(body: bytes) -> bytes:
    return lzma.compress(body, format=lzma.FORMAT_XZ, preset=PRESET)


def _entry(entries: Mapping[str, Entry], name: str) -> Entry:
    if name not in entries:
        raise Refused(f"not packed: {name} is not in the manifest")
    return entries[name]


def pack(case: Whole, entries: Mapping[str, Entry], committed: Committed) -> Packed:
    """One kept copy, checked and compressed. Its url is its window's, and its fetched_at is its
    filing's index page's, recorded by the run that fetched this copy."""
    kept, start = SCRATCH / case.folder / case.name, f"{case.window}_{case.name}"
    at = _AT.fullmatch(case.name)
    if at is None or not kept.exists():
        raise Refused(f"not packed: .scratch/{case.folder}/{case.name} is not there")
    body, first = kept.read_bytes(), committed(start)
    held = _entry(entries, start)
    page = _entry(entries, f"{case.folder}_indexpage_{at[1]}.htm")
    if not first or not body.startswith(first):
        raise Refused(f"not packed: {case.name} does not begin with {start}")
    digest, how = hashlib.sha256(body).hexdigest(), f"begins with {start}"
    if case.window != "settling":
        if digest != held.full_sha256:
            raise Refused(f"not packed: {case.name} has sha256 {digest}, not {held.full_sha256}")
        how += " and has its recorded hash"
    packed = _xz(body)
    if lzma.decompress(packed) != body:
        raise Refused(f"not packed: {case.name} is not the same once decompressed")
    name = f"whole_{case.name}.xz"
    fields: Fields = {"fetched_at": page.fetched_at, "compression": "xz"}
    fields |= {"whole_size": len(body), "whole_sha256": digest}
    line = f"{EDGAR}/{name}: {len(packed):,} bytes, sha256 {hashlib.sha256(packed).hexdigest()}, "
    line += f"from {len(body):,} bytes, sha256 {digest}: {how}"
    return Packed(name, held.url, packed, fields, line)


def record_wholes(write_raw: WriteRaw, committed: Committed) -> tuple[int, int]:
    """Every copy checked and compressed, then the writing, only once every check has passed.
    Returns how many files were committed and their bytes in all."""
    entries = {e.file: e for e in _MANIFEST.validate_json(committed("manifest.json") or b"[]")}
    packed: list[Packed] = []
    problems: list[str] = []
    for case in WHOLES:
        try:
            packed.append(pack(case, entries, committed))
        except Refused as refused:
            problems.append(str(refused))
    problems += [f"{one.name} exists already" for one in packed if committed(one.name) is not None]
    _stop(problems)
    print(*(one.line for one in packed), sep="\n")
    for one in packed:
        write_raw(one.name, one.body, one.url, fields=one.fields)
    return len(packed), sum(len(one.body) for one in packed)
