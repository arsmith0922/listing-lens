"""Manual only. Set LISTINGLENS_ALLOW_LIVE=1 to run (D98, D99). Reads the summaries of ten recorded
prospectuses with the reading step as it stands, each behind one short cover in our own words. Every
answer is recorded under tests/fixtures/llm/live_reading/<RUN>/ as soon as it arrives. It prints
figures, statuses and reasons, and never filing text, a name, a quote or an answer's value. It
grades nothing: the answers are classified by hand from the recordings. It has no retry, and a run
that stopped is never gone on with.

Exit codes: 1 when the gate or the contact is not set, the folder holds anything, the scenario or
the calls made are not those written here, or the run stopped. 2 for an argument. 5 for no key.
"""

from __future__ import annotations

import os
import sys
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from time import perf_counter
from typing import NamedTuple, NoReturn

from pydantic import BaseModel

from listinglens import llm
from listinglens.core.config import Settings
from listinglens.core.errors import MissingUserAgent, ModelError, ModelNotConfigured
from listinglens.domain.reading import StatementFacts
from listinglens.domain.statement import SectionKind
from listinglens.llm.recording import recording_filename
from listinglens.tools import reading_step as step
from listinglens.tools.statement_step import StatementRead

GATE = "LISTINGLENS_ALLOW_LIVE"
REPO = Path(__file__).resolve().parent.parent
RUN = "run-2"  # one folder to a run (D69), and a folder that holds anything is refused
FOLDER = REPO / "tests" / "fixtures" / "llm" / "live_reading" / RUN
RUN_CAPS = llm.Budget(max_attempts=11, max_tokens=450_000, max_dollars=Decimal("0.10"))
# For each document, and for the planted sections together.
DOCUMENT_CAPS = llm.Budget(max_attempts=4, max_tokens=200_000, max_dollars=Decimal("0.10"))
# What the run reads. The texts are the different ones among the sections of the ten documents.
WRITTEN = {"documents": 10, "sections": 20, "not_sent": 0, "texts": 11, "planted": 0, "calls": 11}
VOID = "This run counts for nothing: delete its folder and run it again."
PLANTED = "planted"
ASKS = (step.COVER, step.STRUCTURE, step.UNDERWRITING, step.AUDITOR, step.SUMMARY)
KINDS: dict[str, SectionKind] = {ask.purpose: ask.kind for ask in ASKS}


class Document(NamedTuple):
    name: str
    group: str  # the_13, the_five or planted
    kinds: tuple[SectionKind, ...]  # the sections that are reported
    read: StatementRead


class Made(NamedTuple):  # one answered call, with the seconds of its count and of the call itself
    request: llm.ModelRequest
    bound: int
    response: llm.ModelResponse
    count_seconds: float
    call_seconds: float


class Capture:
    """The innermost layer, around the client. Two Meters ask for a count, and it is made once."""

    def __init__(self, client: llm.ModelClient) -> None:
        self._client = client
        self._counts: dict[str, tuple[int, float]] = {}
        self.made: dict[str, Made] = {}

    def input_token_bound(self, request: llm.ModelRequest) -> int:
        key = llm.request_fingerprint(request)
        if key not in self._counts:
            start = perf_counter()
            bound = self._client.input_token_bound(request)
            self._counts[key] = (bound, perf_counter() - start)
        return self._counts[key][0]

    def complete(self, request: llm.ModelRequest) -> llm.ModelResponse:
        key = llm.request_fingerprint(request)
        bound, count_seconds = self._counts[key]
        start = perf_counter()
        response = self._client.complete(request)
        self.made[key] = Made(request, bound, response, count_seconds, perf_counter() - start)
        return response


class Answers:
    """The outermost layer. An answer already given in this run is given again, and neither sent nor
    charged. A new one goes through the document's Meter and the run's, and is recorded before
    anything else is asked. The first failure ends the run: the reading step goes on after some of
    them, so whatever it asks for next fails the same way and is not sent."""

    def __init__(self, client: llm.ModelClient, directory: Path) -> None:
        prices = llm.load_price_table()
        self.capture = Capture(client)
        self.run = llm.Meter(self.capture, prices, RUN_CAPS)
        self._own = defaultdict[str, llm.Meter](lambda: llm.Meter(self.run, prices, DOCUMENT_CAPS))
        self._meter = self.run
        self._directory = directory
        self._given: dict[str, llm.ModelResponse] = {}
        self.asked: list[tuple[str, SectionKind, bool]] = []  # the last: whether it was given again
        self.stopped: Exception | None = None

    def turn_to(self, document: Document) -> None:
        """The document whose sections are asked about next."""
        self._meter = self._own[PLANTED if document.group == PLANTED else document.name]
        self.asked = []

    def input_token_bound(self, request: llm.ModelRequest) -> int:
        return self._meter.input_token_bound(request)

    def complete(self, request: llm.ModelRequest) -> llm.ModelResponse:
        if self.stopped is not None:
            raise self.stopped
        key = llm.request_fingerprint(request)
        self.asked.append((key, KINDS[request.purpose], key in self._given))
        if key not in self._given:
            try:
                response = self._meter.complete(request)
                _record(self._directory, self.capture.made[key])
            except Exception as error:
                self.stopped = error
                raise
            self._given[key] = response
        return self._given[key]


def _record(directory: Path, made: Made) -> None:
    """Write one recording and its manifest entry, and load the file back. One that would not load
    is removed, never left on disk."""
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S+00:00")
    recording = llm.make_recording(
        made.request, bound=made.bound, response=made.response, source="live", recorded_at=now
    )
    entry = llm.write_recording(directory, recording)
    path = directory / recording_filename(recording.request.purpose, recording.fingerprint)
    try:
        llm.load_recording(path)
    except ModelError:
        path.unlink(missing_ok=True)
        raise
    llm.write_manifest(directory, [entry])


def _shown(fact: BaseModel) -> str:
    """A fact's status, with its reason when it has one, and never its answer or its claim."""
    return "/".join(map(str, fact.model_dump(include={"status", "reason"}).values()))


def _statuses(facts: StatementFacts) -> dict[SectionKind, dict[str, list[str]]]:
    """Each section's facts by name, as statuses and reasons."""
    firms, auditor = facts.underwriting.underwriters, facts.auditor
    return {
        "cover": {"vie": [_shown(facts.cover_vie)]},
        "corporate_structure": {"vie": [_shown(facts.structure_vie)]},
        "underwriting": {
            "underwriters": [_shown(f) for f in (firms if isinstance(firms, tuple) else (firms,))],
            "commitment": [_shown(facts.underwriting.commitment)],
        },
        "experts": {"auditor": [_shown(auditor.auditor)], "location": [_shown(auditor.location)]},
        "summary": {"vie": [_shown(facts.summary_vie)]},
    }


def _counted(statuses: Iterable[str], between: str = ",") -> str:
    return between.join(f"{status}:{n}" for status, n in sorted(Counter(statuses).items()))


class Row(NamedTuple):  # what is counted at the end: a reported section, or a company's VIE answer
    group: str
    name: str
    what: str
    statuses: list[str]
    count_seconds: float = 0.0
    call_seconds: float = 0.0


def _report(answers: Answers, document: Document, facts: StatementFacts | None) -> list[Row]:
    """A line for each reported section that has an answer. Its facts are not known when the run
    stopped inside the reading of the document."""
    rows, made = list[Row](), answers.capture.made
    found = None if facts is None else _statuses(facts)
    costs = {record.fingerprint: record.charged_usd for record in answers.run.records}
    for key, kind, repeated in answers.asked:
        if key not in made or kind not in document.kinds:
            continue
        held = {"facts": ["unknown"]} if found is None else found[kind]
        shown = " ".join(f"{fact}={_counted(each)}" for fact, each in held.items())
        call, usage = made[key], made[key].response.usage
        seconds = (0.0, 0.0) if repeated else (call.count_seconds, call.call_seconds)
        statuses = [status for each in held.values() for status in each]
        rows.append(Row(document.group, document.name, kind, statuses, *seconds))
        if repeated:
            print(f"again {document.name} {kind}: the same text, not sent again: {shown}")
            continue
        print(
            f"call {list(made).index(key) + 1} {document.name} {kind} "
            f"stop={call.response.stop.value} input={usage.prompt_tokens} "
            f"output={usage.output_tokens} thinking={usage.thinking_tokens} cost={costs[key]:f} "
            f"bound={call.bound} count_seconds={call.count_seconds:.2f} "
            f"call_seconds={call.call_seconds:.2f} {shown}"
        )
    if facts is not None and document.group != PLANTED:
        company = _shown(facts.vie)
        rows.append(Row(f"{document.group} company_vie", document.name, "company_vie", [company]))
        print(f"document {document.name} company_vie={company}")
    return rows


def _fail(message: str, code: int = 1) -> NoReturn:
    print(message, file=sys.stderr)
    raise SystemExit(code)


def _end(rows: Sequence[Row]) -> None:
    """The slowest call, each document's seconds, and the outcomes, the three groups kept apart."""
    slowest = max(rows, key=lambda row: row.call_seconds)
    print(f"slowest {slowest.name} {slowest.what} call_seconds={slowest.call_seconds:.2f}")
    for name in dict.fromkeys(row.name for row in rows):
        spent = sum(row.count_seconds + row.call_seconds for row in rows if row.name == name)
        print(f"seconds {name} {spent:.2f}")
    for group in dict.fromkeys(row.group for row in rows):
        found = [status for row in rows if row.group == group for status in row.statuses]
        print(f"outcomes {group} {_counted(found, ' ')}")


def _run(answers: Answers, documents: Sequence[Document]) -> None:
    """A success only when the calls made are the calls written in this script."""
    rows: list[Row] = []
    for document in documents:
        answers.turn_to(document)
        facts = None
        try:
            facts = step.reading_step(answers, document.read)
        except Exception as error:
            answers.stopped = answers.stopped or error
        rows += _report(answers, document, facts)
        if (why := answers.stopped) is not None:
            # only a model error's own message is known to hold no filing text
            told = f": {why}" if isinstance(why, ModelError) else ""
            print(f"stopped at {document.name} {answers.asked[-1][1]}: {type(why).__name__}{told}")
            break
    used, made, written = answers.run.totals(), len(answers.capture.made), WRITTEN["calls"]
    print(
        f"totals attempts={used.attempts} tokens={used.tokens} cost={used.dollars:f} "
        f"failed_calls={used.failed_calls} price_table_version={used.price_table_version}"
    )
    if answers.stopped is not None:
        _fail(f"Stopped. {VOID}")
    if made != written:
        short = f"{made} calls were made and {written} are written in this script"
        _fail(f"Stopped. {short}, so a section was not asked about. {VOID}")
    _end(rows)


def scenario() -> tuple[tuple[Document, ...], dict[str, int]]:
    """The documents, and what the reading step would send of them, built offline by the tests."""
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    from tests.reading_scenario import numbers
    from tests.summary_scenario import documents

    return (held := documents(Document)), numbers(held)


def main(
    argv: Sequence[str] = (),
    *,
    bounded_client: Callable[[Settings], llm.ModelClient] | None = None,
    answers_dir: Path | None = None,
) -> None:
    if os.environ.get(GATE) != "1":
        _fail(f"Refusing to run: set {GATE}=1 to make live model calls.")
    if argv:
        _fail("usage: read_statements.py (takes no arguments)", 2)
    try:
        client = (bounded_client or llm.open_model_client)(Settings())
    except MissingUserAgent:
        _fail("Refusing to run: SEC_EDGAR_CONTACT is not set.")
    except ModelNotConfigured:
        _fail("Refusing to run: LISTINGLENS_ANTHROPIC_API_KEY is not set.", 5)
    directory = answers_dir or FOLDER
    if directory.is_dir() and any(directory.iterdir()):
        _fail("Refusing to run: this run's folder already holds files. Delete it to run again.")
    documents, numbers = scenario()
    print("about to read", *(f"{what}={count}" for what, count in numbers.items()))
    for whose, caps in (("run", RUN_CAPS), ("document", DOCUMENT_CAPS)):
        limits = f"attempts={caps.max_attempts} tokens={caps.max_tokens} cost={caps.max_dollars}"
        print(f"caps {whose} {limits}")
    if numbers != WRITTEN:
        _fail("Refusing to run: these are not the numbers written in the script.")
    _run(Answers(client, directory), documents)


if __name__ == "__main__":
    main(sys.argv[1:])
