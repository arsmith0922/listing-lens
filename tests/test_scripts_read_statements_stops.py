"""How the reading script stops (D98): at a cap, at any failure of a count or a call, at an answer
that cannot be recorded and at a fault in the program. Whatever stops it, what was answered before
is recorded, nothing is sent after it, the exit code is 1, and nothing that a filing, an answer or
the settings hold is printed."""

from __future__ import annotations

from decimal import Decimal
from itertools import pairwise
from pathlib import Path
from typing import NoReturn

import pytest

from listinglens.core.errors import (
    BoundBroken,
    ProviderRejected,
    ProviderUnavailable,
    RecordingInvalid,
    SchemaTooComplex,
    UnexpectedModelResponse,
    UnpricedUsage,
)
from listinglens.llm import Budget, load_recordings
from tests.live_llm_support import KEY_TEXT
from tests.llm_factory import response
from tests.read_statements_support import (
    CANARY,
    CONTACT,
    RUN1_CAPS,
    SENT,
    Client,
    Ran,
    Small,
    document,
    load_script,
    recordings,
    run,
)
from tests.reading_scenario import ALL
from tests.reading_support import AUDITED, BUYS, LEAD, NONE_HELD, OFFICE
from tests.test_scripts_read_statements import every_kind_of_end

script = load_script()
THROWN = "Stopped. This run counts for nothing: delete its folder and run it again.\n"
FAILURES = {
    "unavailable": ProviderUnavailable("overloaded", 529, "req_x"),
    "rejected": ProviderRejected(400, "invalid_request_error", "req_x"),
    "unexpected": UnexpectedModelResponse("the response is missing a field"),
    "too complex": SchemaTooComplex("req_x"),
    "unpriced": UnpricedUsage("a token count is negative"),
}
SMALL = {  # each is reached by the third call of the first document
    "attempts": Budget(max_attempts=2, max_tokens=10**6, max_dollars=Decimal(1)),
    "tokens": Budget(max_attempts=68, max_tokens=7_500, max_dollars=Decimal(1)),
    "dollars": Budget(max_attempts=68, max_tokens=10**6, max_dollars=Decimal("0.0026")),
}


def stopped(
    ran: Ran, client: Client, shown: tuple[str, str], calls: int, where: tuple[str, str]
) -> list[str]:
    """The run stopped at this section after so many answers, each recorded, and printed a line for
    each and the totals, and no count of outcomes."""
    out, err = shown
    lines = out.splitlines()
    assert ran.code == 1 and err == THROWN
    sent = {fingerprint[:12] for fingerprint in client.sent[:calls]}
    assert {name.split("-")[1].removesuffix(".json") for name in recordings(ran.folder)} == sent
    assert len(sent) == calls and (calls == 0 or len(load_recordings(ran.folder)) == calls)
    assert sum(line.startswith("call ") for line in lines) == calls
    assert lines[-2].startswith(f"stopped at {where[0]} {where[1]}: ")
    assert lines[-1].startswith("totals attempts=")
    assert not any(line.startswith(("outcomes ", "seconds ", "slowest ")) for line in lines)
    return lines


@pytest.mark.parametrize("n", [1, 6, 11], ids=["the first", "a middle one", "the last"])
@pytest.mark.parametrize("why", list(FAILURES))
def test_a_failed_call_ends_the_run_and_nothing_is_sent_after_it(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    n: int,
    why: str,
) -> None:
    error, client = FAILURES[why], Client()
    client.steps[n] = error
    ran = run(monkeypatch, tmp_path, client)
    lines = stopped(ran, client, capsys.readouterr(), n - 1, SENT[n - 1])
    assert len(client.sent) == len(client.counted) == n  # the failed one was the last
    assert lines[-2].endswith(f": {type(error).__name__}: {error}")
    assert lines[-1].startswith(f"totals attempts={n} ") and " failed_calls=1 " in lines[-1]


@pytest.mark.parametrize("n", [1, 6, 11], ids=["the first", "a middle one", "the last"])
@pytest.mark.parametrize("why", ["unavailable", "rejected"])
def test_a_failed_count_ends_the_run_and_its_call_is_never_sent(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    n: int,
    why: str,
) -> None:
    client = Client(counts={n: FAILURES[why]})
    ran = run(monkeypatch, tmp_path, client)
    lines = stopped(ran, client, capsys.readouterr(), n - 1, SENT[n - 1])
    assert (len(client.counted), len(client.sent)) == (n, n - 1)
    assert lines[-1].startswith(f"totals attempts={n - 1} ") and " failed_calls=0 " in lines[-1]


@pytest.mark.parametrize("whose", ["RUN_CAPS", "DOCUMENT_CAPS"])
@pytest.mark.parametrize("cap", list(SMALL))
def test_each_cap_stops_the_run_before_the_call_that_could_pass_it(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    whose: str,
    cap: str,
) -> None:
    monkeypatch.setattr(
        script, whose, SMALL[cap]
    )  # run() sets the run's own caps from its argument
    client = Client()
    caps = SMALL[cap] if whose == "RUN_CAPS" else RUN1_CAPS
    ran = run(monkeypatch, tmp_path, client, caps=caps)
    lines = stopped(ran, client, capsys.readouterr(), 2, ("one", "underwriting"))
    assert len(client.sent) == 2 and f": BudgetExceeded: The {cap} cap" in lines[-2]
    # the document's cap is looked at first, so the run's Meter never sees that call
    assert lines[-1].startswith("totals attempts=2 ") and " failed_calls=0 " in lines[-1]


def test_the_planted_sections_share_one_meter_and_every_other_document_has_its_own(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def five(group: str) -> tuple[Small, ...]:
        first: Small = ("first", "the_13", ALL, document())
        more = [(f"n{n}", group, ALL, document(cover=str(n))) for n in range(5)]
        return (first, *more)

    client, own = Client(), tmp_path / "own"
    own.mkdir()
    ran = run(monkeypatch, own, client, five("the_five"))
    assert ran.code == 0 and len(client.sent) == 9
    capsys.readouterr()
    client = Client()
    ran = run(monkeypatch, tmp_path, client, five("planted"))
    stopped(ran, client, capsys.readouterr(), 8, ("n4", "cover"))
    assert len(client.sent) == 8


def test_an_answer_that_cannot_be_recorded_stops_the_run_and_leaves_no_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def refuse(_path: Path) -> NoReturn:
        raise RecordingInvalid("x.json", "response", "scripted")

    client = Client()
    monkeypatch.setattr(script.llm, "load_recording", refuse)
    ran = run(monkeypatch, tmp_path, client)
    lines = capsys.readouterr().out.splitlines()
    assert ran.code == 1 and len(client.sent) == 1 and list(ran.folder.iterdir()) == []
    assert lines[-3].startswith("call 1 one cover ") and lines[-3].endswith(" facts=unknown:1")
    assert lines[-2].startswith("stopped at one cover: RecordingInvalid: ")


def test_a_client_that_breaks_a_promise_stops_the_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    client = Client({2: response(served_model="claude-sonnet-5-5")})
    ran = run(monkeypatch, tmp_path, client)
    lines = capsys.readouterr().out.splitlines()
    assert ran.code == 1 and len(client.sent) == 2 and len(recordings(ran.folder)) == 1
    assert lines[-2].startswith("stopped at one corporate_structure: ServedModelMismatch: ")


@pytest.mark.parametrize("where", ["in a call", "in the checks"])
def test_a_fault_that_is_no_model_error_is_named_by_its_type_alone(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str], where: str
) -> None:
    fault, client = ValueError(f"{CANARY} {NONE_HELD}"), Client()
    if where == "in a call":
        client.steps[3] = fault
    else:

        def broken(*_args: object) -> NoReturn:
            raise fault

        monkeypatch.setattr("listinglens.tools.reading_step.searchable", broken)
    ran = run(monkeypatch, tmp_path, client)
    out, err = capsys.readouterr()
    assert (
        ran.code == 1 and err == THROWN and len(client.sent) == (3 if where == "in a call" else 1)
    )
    assert out.splitlines()[-2].endswith(": ValueError") and CANARY not in out


@pytest.mark.parametrize("n", [None, 1, 4, 6, 11])
def test_nothing_of_a_filing_an_answer_or_the_settings_is_ever_printed(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    n: int | None,
) -> None:
    client = every_kind_of_end()
    if n is not None:
        client.steps[n] = BoundBroken("input_bound", "a positive int", "0")
    assert run(monkeypatch, tmp_path, client).code == (0 if n is None else 1)
    shown = "".join(capsys.readouterr())
    lines = [line.split() for line in (NONE_HELD, LEAD, BUYS, AUDITED, OFFICE)]
    pairs = [" ".join(two) for words in lines for two in pairwise(words)]
    values = ("uses_one", "ended", "has_none", "firm_commitment", "best_efforts")
    firms = ("Alder", "Birch", "Cedar", "Oxford", "Ohio")
    held = (CANARY, CONTACT, KEY_TEXT, "we control one", "words that are not", "SECTION TEXT")
    assert [each for each in (*pairs, *values, *firms, *held) if each in shown] == []
    assert "@" not in shown and "sk-ant" not in shown and '"' not in shown
