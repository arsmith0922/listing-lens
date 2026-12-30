"""Support for the reading script's tests (D98): the script loaded by path, five small hand-made
documents, and a client that answers whatever it is sent, on a clock that only it moves. Nothing
here calls a model, and the script is only ever run through its two test seams."""

from __future__ import annotations

import importlib.util
import json
from collections.abc import Mapping, Sequence
from decimal import Decimal
from functools import cache
from pathlib import Path
from types import ModuleType
from typing import Final, NamedTuple

import pytest

from listinglens.core.config import Settings
from listinglens.domain.reading import StatementFacts
from listinglens.domain.statement import SectionKind
from listinglens.llm import Budget
from listinglens.llm.client import ModelClient
from listinglens.llm.fingerprint import request_fingerprint
from listinglens.llm.models import ModelRequest, ModelResponse
from listinglens.tools.reading_step import reading_step
from listinglens.tools.statement_step import StatementRead
from tests.live_llm_support import KEY_TEXT, arm
from tests.llm_factory import response, usage
from tests.reading_scenario import ALL, PURPOSES, numbers
from tests.reading_support import ANSWERS, TEXTS, Answer, paragraphs, statement

SCRIPT_PATH: Final = Path(__file__).resolve().parents[1] / "scripts" / "read_statements.py"
CANARY: Final = "canaryqzv"
CONTACT: Final = f"{CANARY}@example.com"
# The first run's caps and the numbers it was to read, as they stood in the script when it was made.
RUN1_CAPS: Final = Budget(max_attempts=68, max_tokens=1_200_000, max_dollars=Decimal("0.60"))
RUN1_WRITTEN: Final = {
    "documents": 18, "sections": 68, "not_sent": 0, "texts": 64, "planted": 4, "calls": 68
}  # fmt: skip
Step = ModelResponse | Exception | Answer
Small = tuple[str, str, tuple[SectionKind, ...], StatementRead]


@cache
def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("read_statements", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def document(**more: str | None) -> StatementRead:
    """The four sections, each under a title that is a canary and with a line of its own when one is
    given, so that its text differs. A kind given as None is left out."""
    kept = [kind for kind in ALL if more.get(kind, "") is not None]
    return statement(
        *(
            (kind, f"{CANARY} title", paragraphs(*TEXTS[kind], f"{CANARY} {more.get(kind, '')}"))
            for kind in kept
        )
    )


def small() -> tuple[Small, ...]:
    """Eleven calls. The second document shares two sections with the first, the third has no
    structure section, and each planted one is the first with one section changed."""
    return (
        ("one", "the_13", ALL, document()),
        ("two", "the_13", ALL, document(cover="two", underwriting="two")),
        ("three", "the_five", ALL,
         document(cover="three", corporate_structure=None, underwriting="three", experts="three")),
        ("four", "planted", ("experts",), document(experts="four")),
        ("five", "planted", ("corporate_structure",), document(corporate_structure="five")),
    )  # fmt: skip


SENT: Final = (  # each call of the small scenario, in order
    ("one", "cover"), ("one", "corporate_structure"), ("one", "underwriting"), ("one", "experts"),
    ("two", "cover"), ("two", "underwriting"),
    ("three", "cover"), ("three", "underwriting"), ("three", "experts"),
    ("four", "experts"), ("five", "corporate_structure"),
)  # fmt: skip


class Client:
    """Gives the right answer to each section, or what a call was told to give, by its number from
    1. Each count is another bound and takes a quarter of a second, and a call takes two seconds or
    what it was told."""

    def __init__(
        self,
        steps: Mapping[int, Step] | None = None,
        *,
        counts: Mapping[int, Exception] | None = None,
        seconds: Mapping[int, float] | None = None,
    ) -> None:
        self.steps, self.counts, self.seconds = dict(steps or {}), counts or {}, seconds or {}
        self.now = 100.0
        self.counted: list[str] = []
        self.sent: list[str] = []
        self.responses: list[ModelResponse] = []

    def clock(self) -> float:
        return self.now

    def input_token_bound(self, request: ModelRequest) -> int:
        self.counted.append(request_fingerprint(request))
        self.now += 0.25
        if (error := self.counts.get(len(self.counted))) is not None:
            raise error
        return 2_000 + 10 * len(self.counted)

    def complete(self, request: ModelRequest) -> ModelResponse:
        self.sent.append(request_fingerprint(request))
        n = len(self.sent)
        self.now += self.seconds.get(n, 2.0)
        step = self.steps.get(n, ANSWERS[PURPOSES[request.purpose]])
        if isinstance(step, Exception):
            raise step
        if not isinstance(step, ModelResponse):
            step = response(text=json.dumps(step))
        spent = usage(input_tokens=1_000 + n, output_tokens=100 + n, thinking_tokens=40 + n)
        self.responses.append(step.model_copy(update={"usage": spent, "request_id": f"req_{n}"}))
        return self.responses[-1]


class Ran(NamedTuple):
    code: int
    folder: Path  # where its recordings are
    facts: list[StatementFacts]  # of each document read to its end


def run(
    monkeypatch: pytest.MonkeyPatch,
    folder: Path,
    client: ModelClient,
    documents: Sequence[Small] | None = None,
    *,
    argv: Sequence[str] = (),
    written: Mapping[str, int] | None = None,
    caps: Budget = RUN1_CAPS,
) -> Ran:
    """A run on the small documents. The numbers written in the script are those of the documents,
    unless others are given, and the run's caps are the first run's."""
    script, out, facts = load_script(), arm(monkeypatch, folder), list[StatementFacts]()
    held = tuple(script.Document(*each) for each in documents or small())
    monkeypatch.setenv("SEC_EDGAR_CONTACT", CONTACT)
    monkeypatch.setattr(script, "scenario", lambda: (held, numbers(held)))
    monkeypatch.setattr(script, "WRITTEN", {**numbers(held), **(written or {})})
    monkeypatch.setattr(script, "RUN_CAPS", caps)
    if isinstance(client, Client):
        monkeypatch.setattr(script, "perf_counter", client.clock)

    def kept(asked: ModelClient, read: StatementRead) -> StatementFacts:
        facts.append(reading_step(asked, read))
        return facts[-1]

    def bounded(settings: Settings) -> ModelClient:
        key = settings.listinglens_anthropic_api_key
        assert key is not None and key.get_secret_value() == KEY_TEXT
        return client

    monkeypatch.setattr(script.step, "reading_step", kept)
    try:
        script.main(argv, bounded_client=bounded, answers_dir=out)
    except SystemExit as exc:
        assert isinstance(exc.code, int)
        return Ran(exc.code, out, facts)
    return Ran(0, out, facts)


def recordings(out: Path) -> list[str]:
    held = sorted(path.name for path in out.iterdir()) if out.exists() else []
    return [name for name in held if name != "manifest.json"]
