"""The gated reading script (D98), run only through its two test seams with a scripted client: the
order of its refusals, the numbers of the real run and its worst case, what it prints for a small
run, and what it records. How it stops is in test_scripts_read_statements_stops."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import NoReturn

import pytest

from listinglens.domain.statement import SectionKind
from listinglens.llm import FakeModelClient, load_recordings
from listinglens.llm.models import StopReason
from listinglens.llm.recording import load_recording, manifest_entry
from tests.live_llm_support import arm
from tests.llm_factory import response
from tests.read_statements_support import (
    SCRIPT_PATH,
    SENT,
    Client,
    load_script,
    recordings,
    run,
    small,
)
from tests.reading_scenario import ALL, numbers
from tests.reading_support import LEAD, Given, outcomes, paragraphs, titled, without

script = load_script()
USES_ONE = {"control_quote": "we control one through contracts", "ended_quote": None,
            "none_quote": None, "answer": "uses_one"}  # fmt: skip
TWO_FIRMS = {
    "underwriters": [
        {"quote": LEAD, "name": "Alder Securities LLC"},
        {"quote": "Cedar LLC", "name": "Cedar LLC"},
    ],
    "commitment_quote": "words that are not in it",
    "commitment": "firm_commitment",
}
SILENT = {"auditor_quote": None, "auditor": None, "location_quote": None, "location": None}


def every_kind_of_end() -> Client:
    return Client(
        {
            5: USES_ONE,
            6: TWO_FIRMS,
            7: response(text="", stop=StopReason.REFUSED),
            8: response(text="{", stop=StopReason.TRUNCATED),
            9: SILENT,
            10: response(text="", stop=StopReason.CONTEXT_FULL),
            11: response(text="{}"),
        },
        seconds={3: 9.0},
    )


@pytest.mark.parametrize("gate", [None, "0", "true", "", "1 ", "yes"])
def test_without_the_exact_gate_it_exits_1_before_anything_else(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, gate: str | None
) -> None:
    out = arm(monkeypatch, tmp_path)
    monkeypatch.delenv(script.GATE)
    if gate is not None:
        monkeypatch.setenv(script.GATE, gate)

    def boom(*_args: object) -> NoReturn:
        raise AssertionError("reached past the gate")

    monkeypatch.setattr(script, "Settings", boom)
    monkeypatch.setattr(script, "scenario", boom)
    with pytest.raises(SystemExit) as excinfo:  # an argument is not looked at either
        script.main(["--all"], bounded_client=boom, answers_dir=out)
    assert excinfo.value.code == 1 and list(tmp_path.iterdir()) == []


def test_a_refusal_at_the_gate_loads_neither_the_sdk_nor_the_tests_in_a_fresh_process() -> None:
    code = (
        "import importlib.util, sys\n"
        f"spec = importlib.util.spec_from_file_location('read_statements', {str(SCRIPT_PATH)!r})\n"
        "module = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(module)\n"
        "try:\n    module.main([])\nexcept SystemExit as exc:\n    code = exc.code\n"
        "print(code, 'anthropic' in sys.modules, 'httpx2' in sys.modules, 'tests' in sys.modules)\n"
    )
    env = {k: v for k, v in os.environ.items() if not k.startswith(("LISTINGLENS_", "ANTHROPIC_"))}
    done = subprocess.run(
        [sys.executable, "-I", "-c", code], env=env, capture_output=True, text=True, check=True
    )
    assert done.stdout.split() == ["1", "False", "False", "False"]


def test_an_argument_exits_2_no_contact_1_no_key_5_and_a_folder_that_holds_anything_1(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    client, out = Client(), arm(monkeypatch, tmp_path)
    (out / "nested").mkdir(parents=True)

    def boom() -> NoReturn:
        raise AssertionError("the scenario was built")

    monkeypatch.setattr(script, "scenario", boom)

    def refused(*argv: str, seam: bool = False) -> tuple[object, str]:
        with pytest.raises(SystemExit) as excinfo:
            script.main(argv, bounded_client=(lambda _: client) if seam else None, answers_dir=out)
        return excinfo.value.code, capsys.readouterr().err

    folder = "Refusing to run: this run's folder already holds files. Delete it to run again.\n"
    assert refused(seam=True) == (1, folder)
    monkeypatch.delenv("LISTINGLENS_ANTHROPIC_API_KEY")
    assert refused() == (5, "Refusing to run: LISTINGLENS_ANTHROPIC_API_KEY is not set.\n")
    monkeypatch.delenv("SEC_EDGAR_CONTACT")
    assert refused() == (1, "Refusing to run: SEC_EDGAR_CONTACT is not set.\n")
    assert refused("run-2") == (2, "usage: read_statements.py (takes no arguments)\n")
    assert client.counted == [] and [path.name for path in out.iterdir()] == ["nested"]
    (out / "nested").rmdir()  # an empty folder is fine
    assert run(monkeypatch, tmp_path, client).code == 0 and len(recordings(out)) == 11


@pytest.mark.parametrize("what", list(script.WRITTEN))
def test_it_stops_before_any_call_when_one_number_is_not_the_written_one(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str], what: str
) -> None:
    client, own = Client(), numbers(small())
    ran = run(monkeypatch, tmp_path, client, written={what: own[what] + 1})
    shown = capsys.readouterr()
    assert ran.code == 1 and client.counted == client.sent == [] and not ran.folder.exists()
    assert shown.out.splitlines()[0].startswith("about to read documents=3 sections=11 ")
    assert shown.err == "Refusing to run: these are not the numbers written in the script.\n"


COVER: Given = ("cover", "Cover", paragraphs("END SECTION TEXT"))
LONG: Given = ("experts", "Experts", paragraphs("a" * 120_001))


@pytest.mark.parametrize(
    ("kind", "instead"),
    [("cover", (COVER,)), ("experts", (LONG,)), ("experts", (titled("experts"),) * 2)],
    ids=["a marker line", "too long", "listed twice"],
)
def test_a_section_that_would_not_be_sent_is_counted_and_a_missing_one_is_not(
    kind: SectionKind, instead: tuple[Given, ...]
) -> None:
    found = numbers([("one", "the_13", ALL, without(kind, *instead))])
    assert (found["not_sent"], found["sections"]) == (len(instead), 3)
    missing = numbers([("one", "the_13", ALL, without("experts"))])
    assert (missing["not_sent"], missing["sections"]) == (0, 3)


def _call(n: int, section: str, stop: str, facts: str, seconds: str = "2.00") -> str:
    return (
        f"call {n} {section} stop={stop} input={1_000 + n} output={100 + n} thinking={40 + n} "
        f"cost=0.000{150_000 + 600 * n} bound={2_000 + 10 * n} count_seconds=0.25 "
        f"call_seconds={seconds} {facts}"
    )


AGAIN = "the same text, not sent again:"
BOTH = "auditor=confirmed:1 location=confirmed:1"
PRINTED = [
    "about to read documents=3 sections=11 not_sent=0 texts=9 planted=2 calls=11",
    "caps run attempts=68 tokens=1200000 cost=0.60",
    "caps document attempts=4 tokens=200000 cost=0.10",
    _call(1, "one cover", "completed", "vie=confirmed:1"),
    _call(2, "one corporate_structure", "completed", "vie=confirmed:1"),
    _call(3, "one underwriting", "completed",
          "underwriters=confirmed:1 commitment=confirmed:1", "9.00"),
    _call(4, "one experts", "completed", BOTH),
    "document one company_vie=confirmed",
    _call(5, "two cover", "completed", "vie=unconfirmed/quote_not_found:1"),
    f"again two corporate_structure: {AGAIN} vie=confirmed:1",
    _call(6, "two underwriting", "completed",
          "underwriters=confirmed:1,unconfirmed/name_not_in_section:1 "
          "commitment=unconfirmed/quote_not_found:1"),
    f"again two experts: {AGAIN} {BOTH}",
    "document two company_vie=disagreement",
    _call(7, "three cover", "refused", "vie=not_read/refused:1"),
    _call(8, "three underwriting", "truncated",
          "underwriters=not_read/cut_off:1 commitment=not_read/cut_off:1"),
    _call(9, "three experts", "completed",
          "auditor=not_read/not_silent:1 location=not_read/not_silent:1"),
    "document three company_vie=not_read/refused",
    _call(10, "four experts", "context_full",
          "auditor=not_read/context_full:1 location=not_read/context_full:1"),
    _call(11, "five corporate_structure", "completed", "vie=not_read/answer_invalid:1"),
    "totals attempts=11 tokens=12232 cost=0.001689600 failed_calls=0 price_table_version=1",
    "slowest one underwriting call_seconds=9.00",
    "seconds one 16.00",
    "seconds two 4.50",
    "seconds three 6.75",
    "seconds four 2.25",
    "seconds five 2.25",
    "outcomes the_13 confirmed:10 unconfirmed/name_not_in_section:1 "
    "unconfirmed/quote_not_found:2",
    "outcomes the_13 company_vie confirmed:1 disagreement:1",
    "outcomes the_five not_read/cut_off:2 not_read/not_silent:2 not_read/refused:1",
    "outcomes the_five company_vie not_read/refused:1",
    "outcomes planted not_read/answer_invalid:1 not_read/context_full:2",
]  # fmt: skip


def test_it_prints_exactly_this(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(monkeypatch, tmp_path, every_kind_of_end()).code == 0
    shown = capsys.readouterr()
    assert shown.err == "" and shown.out.splitlines() == PRINTED


def test_each_call_is_counted_once_and_a_repeated_section_is_sent_once(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    client = Client()
    ran = run(monkeypatch, tmp_path, client)
    assert client.counted == client.sent and len(set(client.sent)) == len(SENT) == 11
    one, two = (outcomes(facts) for facts in ran.facts[:2])
    assert one == two and len(ran.facts) == 5  # the second's repeated sections have the answers


def test_every_answer_is_recorded_whatever_its_stop_and_the_folder_replays_to_the_same_facts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    client = every_kind_of_end()
    ran = run(monkeypatch, tmp_path, client)
    printed = capsys.readouterr().out
    loaded = load_recordings(ran.folder)
    assert {each.fingerprint for each in loaded} == set(client.sent) and len(loaded) == 11
    by_call = sorted(loaded, key=lambda each: client.sent.index(each.fingerprint))
    assert [each.response for each in by_call] == client.responses
    assert [each.bound for each in by_call] == [2_010 + 10 * n for n in range(11)]
    assert {each.source for each in loaded} == {"live"}
    assert {each.response.stop for each in loaded} == set(StopReason)
    entries = json.loads((ran.folder / "manifest.json").read_bytes())
    assert [entry["file"] for entry in entries] == recordings(ran.folder)
    for entry in entries:
        path = ran.folder / entry["file"]
        assert entry == manifest_entry(load_recording(path), path.read_text(encoding="utf-8"))

    fake, folder = FakeModelClient(loaded), tmp_path / "again"
    folder.mkdir()
    again = run(monkeypatch, folder, fake)
    assert again.code == 0 and again.facts == ran.facts and fake.unused() == ()
    counts = [line for line in printed.splitlines() if line.startswith("outcomes ")]
    assert capsys.readouterr().out.splitlines()[-len(counts) :] == counts
