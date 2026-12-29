"""Run 1 of the reading script, committed unchanged in live_reading/run-1/ (D98): 68 recordings and
a manifest, one answer for each different section of the 18 prospectuses and for the four planted
ones. They load, match the manifest byte for byte, and replay through the script's own main and its
two Meters with the figures that the run printed. The seconds are in no recording, so nothing here
pins them.

A recorded answer is found by its purpose and its section's text, so a later system prompt breaks
none of this. The one test that such a prompt ends is the last. What the answers say is classified
in reading_classification_run1."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from listinglens.llm import request_fingerprint
from listinglens.llm.recording import MAX_RECORDING_BYTES, load_recording, manifest_entry
from listinglens.tools.reading_step import reading_step
from tests.reading_run_support import RUN1, recordings, replay
from tests.reading_scenario import PURPOSES, readings
from tests.reading_support import Sized

MANIFEST_SHA = "887efab1fb4cd1750cec4da81402fedb5ceeff66df38df32126dafe6bb967841"
FIGURES_SHA = "88ced9e109b4fda0a64aed0f2d4d57b2e7d1bb8d5c0e0218ae0da7b44c7ad022"
# The sha256 of each purpose's system prompt and schema, taken from the recordings.
VIE = (
    "f2b4d42dbdcf142dda1872241c8e871a8c3e041fc94d3895228cd847e9faabc6",
    "92664e72c30413bee1596705e0b33f068089412e597d107b614c0c6dfe4af2a1",
)
SENT = {
    "reading.cover_vie": VIE,
    "reading.structure_vie": VIE,
    "reading.underwriting": (
        "9b4cf3cb42247f618c14ed38375fd4d4402ccab7643f9e22a8c5bd89b75af874",
        "1c147c6c56e75222f5fc71feead0ace6f3412307f1181a3449b8222c7310e3ad",
    ),
    "reading.auditor": (
        "3904cb4eb5f770a2b577f5668f604ffecfd7b92664acab3b4d6bf553b6f468b6",
        "75c2b448f6c4ddda028e7ac3a7dff51e2df54d7d8b044cc4968d85c586cb89c8",
    ),
}
CALLS = {
    "reading.cover_vie": 18,
    "reading.structure_vie": 13,
    "reading.underwriting": 19,
    "reading.auditor": 18,
}


def files() -> list[Path]:
    return sorted(path for path in RUN1.iterdir() if path.name != "manifest.json")


def figures(lines: Sequence[str]) -> str:
    """The digest of what the run printed, but for its seconds, its statuses and its counts."""
    kept = [line for line in lines if line.startswith(("about", "caps", "call", "totals"))]
    cut = [line.split(" count_seconds=")[0] for line in kept]
    assert len(cut) == 72
    return hashlib.sha256("".join(f"{line}\n" for line in cut).encode("utf-8")).hexdigest()


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def test_the_folder_holds_the_68_recordings_and_the_manifest_and_nothing_else() -> None:
    assert len(files()) == 68 and all(path.suffix == ".json" for path in files())
    assert sum(path.stat().st_size for path in RUN1.iterdir()) == 1_672_020
    assert all(0 < path.stat().st_size <= MAX_RECORDING_BYTES for path in files())


def test_the_manifest_is_the_runs_and_matches_each_file_byte_for_byte() -> None:
    raw = (RUN1 / "manifest.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == MANIFEST_SHA and b"\r" not in raw
    entries = json.loads(raw)
    assert [entry["file"] for entry in entries] == [path.name for path in files()]
    for entry, path in zip(entries, files(), strict=True):
        body = path.read_bytes()
        assert hashlib.sha256(body).hexdigest() == entry["sha256"]
        assert entry == manifest_entry(load_recording(path), body.decode("utf-8"))


def test_every_recording_is_live_and_complete_from_the_one_model_and_its_settings() -> None:
    held = recordings()
    asked = {(r.request.model, r.request.effort, r.request.max_tokens) for r in held}
    assert asked == {("claude-haiku-5-5", "low", 4_000)}
    assert {r.request.system_cache for r in held} == {None}
    assert {(r.source, r.response.served_model, r.response.stop.value) for r in held} == {
        ("live", "claude-haiku-5-5", "completed")
    }
    assert Counter(r.request.purpose for r in held) == CALLS


def test_each_purpose_has_one_system_prompt_and_one_schema_as_pinned() -> None:
    for purpose, pinned in SENT.items():
        sent = [r.request for r in recordings() if r.request.purpose == purpose]
        schemas = {r.response_format.schema_text for r in sent if r.response_format is not None}
        assert [sha(each) for each in {r.system for r in sent}] == [pinned[0]], purpose
        assert [sha(each) for each in schemas] == [pinned[1]], purpose


def test_the_run_replays_through_the_scripts_two_meters_with_the_figures_it_printed() -> None:
    ran = replay()
    assert (ran.code, ran.unused, len(ran.facts), len(ran.lines)) == (0, (), 22, 122)
    assert figures(ran.lines) == FIGURES_SHA
    (totals,) = [line for line in ran.lines if line.startswith("totals ")]
    assert totals == (
        "totals attempts=68 tokens=529963 cost=0.059851900 failed_calls=0 price_table_version=1"
    )
    used = [r.response.usage for r in recordings()]
    assert sum(each.prompt_tokens + each.output_tokens for each in used) == 529_963
    assert all(r.response.usage.prompt_tokens <= r.bound for r in recordings())


def test_today_the_scenario_asks_for_exactly_these_68_requests() -> None:
    """The one test that a later prompt, schema or model ends."""
    asked: list[str] = []
    for each in readings():
        client = Sized()
        reading_step(client, each.read)
        kept = [r for r in client.requests if PURPOSES[r.purpose] in each.kinds]
        asked += [request_fingerprint(request) for request in kept]
    assert len(asked) == 72 and set(asked) == {r.fingerprint for r in recordings()}
