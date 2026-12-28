"""Manual only. Set LISTINGLENS_ALLOW_NETWORK=1 to run. Records real EDGAR fixtures
under tests/fixtures/edgar/. This is the one script permitted to touch the live network;
it is outside testpaths and is never collected or run in CI.

    record_fixtures.py              the original submissions / tickers / archives / EFTS set
    record_fixtures.py companyfacts the companyfacts set
    record_fixtures.py nasdaq       the Nasdaq directory and the Nasdaq-listed company (AIXI)
    record_fixtures.py aacg         ATA Creativity (AACG): untrimmed submissions and companyfacts
    record_fixtures.py creditsuisse Credit Suisse AG: untrimmed pair plus trimmed overflow pages
    record_fixtures.py agmh         AGM Group (AGMH): untrimmed submissions and companyfacts
    record_fixtures.py routes       the four route examples (D77): untrimmed submissions and pages
    record_fixtures.py headers      Lotus's 425 and F-4 (D78): each filing's index and SEC header
    record_fixtures.py lucid        Lucid Group (D79): its record, pages, S-1 index and SEC header
    record_fixtures.py form25       the six Form 25s (D81): each index and raw primary document
    record_fixtures.py notices      the 6-K notices (D84): searches, documents, two new records
    record_fixtures.py settling     the settling documents (D86): main documents' starts, headers
    record_fixtures.py warnings     auditor and going-concern documents (D87), kept as passages
    record_fixtures.py companyfacts_routes  Coinbase's and Lotus's companyfacts (D88), exact bytes
    record_fixtures.py reading      the documents the reader reads (D94): pages, windows, wholes
    record_fixtures.py abandonment  searches for SEC orders (D96), Lafayette Energy's record
    record_fixtures.py statements   index pages and typed statements (D97), Fitness Fanatics' record
    record_fixtures.py wholes       the 13 whole prospectuses kept in .scratch/ (D97), no request
    record_fixtures.py fresh        five new prospectuses (D98): index pages, whole documents

manifest.json is merged by file name, so recording one set never drops the other's entries.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import record_abandonment as abandonment
import record_chunk6 as chunk6
import record_companyfacts_routes as route_facts
import record_form25 as form25
import record_fresh as fresh
import record_headers as headers
import record_lucid as lucid
import record_notices as notices
import record_pairs as pairs
import record_reading as reading
import record_routes as routes
import record_settling as settling
import record_statements as statements
import record_trim
import record_warnings as warning_docs
import record_wholes as wholes
from pydantic import JsonValue
from record_companyfacts import record_companyfacts

from listinglens.core.config import Settings
from listinglens.ingestion.throttle import RealClock
from listinglens.ingestion.transport import EdgarTransport

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "edgar"
MANIFEST_PATH = FIXTURES_DIR / "manifest.json"
# Organized by source: the Nasdaq directory is not EDGAR, so it has its own folder.
NASDAQ_DIR = FIXTURES_DIR.parent / "nasdaq"
NASDAQ_MANIFEST_PATH = NASDAQ_DIR / "manifest.json"

# companyfacts trim (chunk 11): keep the shape-bearing parts of a large document, deterministically.
# The trim and its per-fact helpers are in record_trim.py. Its caps stay here, read at each call.
KEEP_FIRST_CONCEPTS = 5
MAX_UNCOMMON_UNIT_CONCEPTS = 40
MAX_NULL_FY_CONCEPTS = 25

# The pair-recorded companies (aacg, creditsuisse, ...) are in record_pairs.py, and each recorder
# below, like record_companyfacts and the chunk6 and nasdaq sets, in its own module.
RECORDERS = (
    "routes",
    "headers",
    "lucid",
    "form25",
    "notices",
    "settling",
    "warnings",
    "companyfacts_routes",
    "abandonment",
    "statements",
    "wholes",
    "fresh",
)
SELECTORS = ("chunk6", "companyfacts", "nasdaq", *pairs.UNTRIMMED_PAIRS, *RECORDERS, "reading")

MANIFEST: list[dict[str, JsonValue]] = []
NASDAQ_MANIFEST: list[dict[str, JsonValue]] = []
Fields = dict[str, JsonValue]  # a cut recording's manifest fields beyond its own hash (D86)


def trim_companyfacts(doc: dict[str, JsonValue]) -> dict[str, JsonValue]:
    """record_trim.trim_companyfacts with the three caps above, read at each call."""
    return record_trim.trim_companyfacts(
        doc,
        keep_first=KEEP_FIRST_CONCEPTS,
        max_uncommon=MAX_UNCOMMON_UNIT_CONCEPTS,
        max_null_fy=MAX_NULL_FY_CONCEPTS,
    )


def _manifest_entry(filename: str, url: str, digest: str, trimmed: bool) -> dict[str, JsonValue]:
    entry: dict[str, JsonValue] = {
        "file": filename,
        "url": url,
        "fetched_at": datetime.now(UTC).isoformat(),
        "sha256": digest,
    }
    if trimmed:
        entry["trimmed"] = True
        entry["note"] = "sha256 verifies the committed (trimmed) file, not a fresh fetch of url"
    return entry


def write_fixture(
    filename: str, data: JsonValue, url: str, trimmed: bool, *, compact: bool = False
) -> None:
    path = FIXTURES_DIR / filename
    if compact:
        text = json.dumps(data, sort_keys=True, separators=(",", ":"))
    else:
        text = json.dumps(data, indent=2, sort_keys=True)
    # newline="\n": the hash below is over this text, and .gitattributes stores fixtures as exact
    # bytes (-text), so Windows must not write CRLF here.
    path.write_text(text, encoding="utf-8", newline="\n")
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    MANIFEST.append(_manifest_entry(filename, url, digest, trimmed))
    print(f"wrote {filename} ({len(text)} bytes){' [trimmed]' if trimmed else ''}")


def write_raw_fixture(
    filename: str, body: bytes, url: str, *, nasdaq: bool = False, fields: Fields | None = None
) -> None:
    """Write the exact response bytes, so the manifest hash verifies the fetch itself, or a cut of
    them (D86), whose fields give the whole response's size and hash, and the entry says trimmed, or
    all of them compressed (D97), whose fields say so and give the whole's size and hash."""
    (NASDAQ_DIR if nasdaq else FIXTURES_DIR).joinpath(filename).write_bytes(body)
    cut = fields is not None and "full_sha256" in fields
    entry = _manifest_entry(filename, url, hashlib.sha256(body).hexdigest(), cut)
    (NASDAQ_MANIFEST if nasdaq else MANIFEST).append({**entry, **(fields or {})})
    kind = "trimmed" if cut else (fields or {}).get("compression", "raw")
    print(f"wrote {filename} ({len(body)} bytes) [{kind}]")


def write_manifest() -> None:
    """Merge this run's entries into each manifest by file name, keeping every other entry."""
    for path, entries in ((MANIFEST_PATH, MANIFEST), (NASDAQ_MANIFEST_PATH, NASDAQ_MANIFEST)):
        if not entries and path != MANIFEST_PATH:
            continue
        existing = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
        by_file = {str(entry["file"]): entry for entry in entries}
        merged = [by_file.pop(str(entry["file"]), entry) for entry in existing]
        merged.extend(by_file.values())
        text = json.dumps(merged, indent=2, sort_keys=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {path.parent.name}/manifest.json ({len(merged)} entries, {len(entries)} new)")


def _write_page(filename: str, page: dict[str, JsonValue], url: str) -> None:
    write_fixture(filename, page, url, trimmed=True, compact=True)


def _committed(name: str) -> bytes | None:
    """A committed fixture's exact bytes, or None: form25 checks its examples against them."""
    path = FIXTURES_DIR / name
    return path.read_bytes() if path.exists() else None


def main(argv: Sequence[str] = ()) -> None:
    if os.environ.get("LISTINGLENS_ALLOW_NETWORK") != "1":
        print(
            "Refusing to run: set LISTINGLENS_ALLOW_NETWORK=1 to record live fixtures.",
            file=sys.stderr,
        )
        raise SystemExit(1)

    selector = argv[0] if argv else "chunk6"
    if selector not in SELECTORS or len(argv) > 1:
        print(f"usage: record_fixtures.py [{'|'.join(SELECTORS)}]", file=sys.stderr)
        raise SystemExit(2)

    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    NASDAQ_DIR.mkdir(parents=True, exist_ok=True)
    settings = Settings()
    transport = EdgarTransport(settings.sec_edgar_contact, clock=RealClock())
    written: tuple[int, int] | None = None
    if selector == "companyfacts":
        record_companyfacts(transport, write_raw_fixture, write_fixture, trim_companyfacts)
    elif selector == "nasdaq":
        chunk6.record_nasdaq(transport, write_raw_fixture)
    elif selector in pairs.UNTRIMMED_PAIRS:
        pairs.record_untrimmed_pair(
            transport, *pairs.UNTRIMMED_PAIRS[selector], write_raw_fixture, _write_page
        )
    elif selector == "routes":
        written = routes.record_route_examples(transport, write_raw_fixture)
    elif selector == "headers":
        written = headers.record_headers(transport, write_raw_fixture)
    elif selector == "lucid":
        written = lucid.record_lucid(
            transport, write_raw_fixture, lambda name: (FIXTURES_DIR / name).exists()
        )
    elif selector == "form25":
        written = form25.record_form25(
            transport, write_raw_fixture, lambda name: (FIXTURES_DIR / name).exists(), _committed
        )
    elif selector == "notices":
        written = notices.record_notices(transport, write_raw_fixture, _committed)
    elif selector == "settling":
        written = settling.record_settling(transport, write_raw_fixture, _committed)
    elif selector == "warnings":
        written = warning_docs.record_warnings(transport, write_raw_fixture, _committed)
    elif selector == "companyfacts_routes":
        written = route_facts.record_companyfacts_routes(transport, write_raw_fixture, _committed)
    elif selector == "reading":
        written = reading.record_reading(transport, write_raw_fixture, _committed)
    elif selector == "abandonment":
        written = abandonment.record_abandonment(transport, write_raw_fixture, _committed)
    elif selector == "statements":
        written = statements.record_statements(transport, write_raw_fixture, _committed)
    elif selector == "wholes":  # makes no request, so it is never handed the transport
        written = wholes.record_wholes(write_raw_fixture, _committed)
    elif selector == "fresh":
        written = fresh.record_fresh(transport, write_raw_fixture, _committed)
    else:
        chunk6.record_chunk6(transport, write_fixture)
    write_manifest()
    if written is not None:  # last, so the size of what was recorded is the final line
        print(f"in all: {written[0]} files, {written[1]:,} bytes (the manifest not counted)")


if __name__ == "__main__":
    main(sys.argv[1:])
