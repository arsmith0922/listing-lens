"""What the mock serves the companyfacts and companyfacts_routes selectors' tests (D88), and the
harness that runs the real record_fixtures.py against it in a temporary fixtures folder. Each
document is bytes a parse and re-serialize would change (odd spacing and CRLF), so a file equal to
them was written as the SEC sent it. A URL can be answered with a status of its own, or fail to
connect. Nothing here touches the network."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import httpx
import pytest

from listinglens.domain.identifiers import Cik
from listinglens.ingestion.endpoints import company_facts_url
from listinglens.ingestion.transport import EdgarTransport
from tests.conftest import FakeClock
from tests.test_scripts_record_fixtures import _load_script_module, _synthetic_doc

CONTACT = "secret.person@example.com"
SEEDED = [
    {"file": "a.json", "fetched_at": "2026-01-01T00:00:00+00:00", "sha256": "0" * 64, "url": "u1"},
    {"file": "b.json", "fetched_at": "2026-01-02T00:00:00+00:00", "sha256": "1" * 64, "url": "u2"},
]
COINBASE_URL = company_facts_url(Cik.parse(1679788))
LOTUS_URL = company_facts_url(Cik.parse(1962746))
# The two files the companyfacts_routes selector writes, in order, with the URL each came from.
ROUTES = [("companyfacts_coinbase.json", COINBASE_URL), ("companyfacts_lotus.json", LOTUS_URL)]
TRANS_AMERICAN_URL = company_facts_url(Cik.parse(1990446))
LUCKIN_URL = company_facts_url(Cik.parse(1767582))
GE_URL = company_facts_url(Cik.parse(40545))
NO_CONNECTION = 0  # a status that stands for a connection that fails


def document(cik: str, size: int = 0) -> bytes:
    """A companyfacts document holding cik as written (a JSON number or a padded string), padded
    with spaces, which JSON allows between tokens, to come to size bytes when size is given."""
    head = f'{{"cik":{cik} ,\r\n "entityName":"X", "facts":{{}}'.encode()
    tail = b"}\r\n"
    return head + b" " * max(0, size - len(head) - len(tail)) + tail


def routes_served() -> dict[str, bytes]:
    """Coinbase's cik as a number and Lotus's as a padded string: the SEC serves both forms."""
    return {COINBASE_URL: document("1679788"), LOTUS_URL: document('"0001962746"')}


def companyfacts_served() -> dict[str, bytes]:
    """Trans American and Luckin as odd bytes, GE as a document the trim shrinks."""
    return {
        TRANS_AMERICAN_URL: document('"0001990446"'),
        LUCKIN_URL: document("1767582"),
        GE_URL: json.dumps(_synthetic_doc()).encode(),
    }


class _FakeSettings:
    sec_edgar_contact = CONTACT


class Run:
    """One recorder run over a mock: what it was asked for, and what it left in the folder."""

    def __init__(self, module: ModuleType, root: Path, bodies: dict[str, bytes]) -> None:
        self.module = module
        self.edgar = root / "edgar"
        self.nasdaq = root / "nasdaq"
        self.bodies = bodies
        self.status: dict[str, int] = {}  # a URL answered with a status of its own
        self.seen: list[httpx.Request] = []
        self.seeded = b""  # the manifest's bytes before the run

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.seen.append(request)
        url = str(request.url)
        if self.status.get(url) == NO_CONNECTION:
            raise httpx.ConnectError("refused", request=request)
        body = self.bodies.get(url)
        status = self.status.get(url, 404 if body is None else 200)
        return httpx.Response(status, content=body or b"not found")

    def transport(self, contact: str, clock: FakeClock) -> EdgarTransport:
        return EdgarTransport(contact, transport=httpx.MockTransport(self.handler), clock=clock)

    def asked(self) -> list[str]:
        return [str(request.url) for request in self.seen]

    def held(self) -> list[str]:
        return sorted(path.name for path in self.edgar.iterdir())

    def entries(self) -> dict[str, dict[str, object]]:
        """The manifest's entries by file name."""
        listed = json.loads((self.edgar / "manifest.json").read_text(encoding="utf-8"))
        return {str(entry["file"]): entry for entry in listed}

    def untouched(self, *kept: str) -> bool:
        """Nothing written but the files kept, and the manifest exactly as it was."""
        same = (self.edgar / "manifest.json").read_bytes() == self.seeded
        return self.held() == sorted(["manifest.json", *kept]) and same


def harness_builder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Callable[[dict[str, bytes]], Run]:
    def _build(bodies: dict[str, bytes]) -> Run:
        module = _load_script_module()
        harness = Run(module, tmp_path, bodies)
        harness.edgar.mkdir()
        (harness.edgar / "manifest.json").write_text(
            json.dumps(SEEDED, indent=2, sort_keys=True), encoding="utf-8", newline="\n"
        )
        harness.seeded = (harness.edgar / "manifest.json").read_bytes()
        monkeypatch.setattr(module, "FIXTURES_DIR", harness.edgar)
        monkeypatch.setattr(module, "MANIFEST_PATH", harness.edgar / "manifest.json")
        monkeypatch.setattr(module, "NASDAQ_DIR", harness.nasdaq)
        monkeypatch.setattr(module, "NASDAQ_MANIFEST_PATH", harness.nasdaq / "manifest.json")
        monkeypatch.setattr(module, "MANIFEST", [])
        monkeypatch.setattr(module, "NASDAQ_MANIFEST", [])
        monkeypatch.setattr(module, "Settings", _FakeSettings)
        monkeypatch.setattr(module, "EdgarTransport", harness.transport)
        monkeypatch.setattr(module, "RealClock", FakeClock)
        monkeypatch.setenv("LISTINGLENS_ALLOW_NETWORK", "1")
        return harness

    return _build
