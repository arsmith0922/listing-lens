"""What the first run of the gated reading script read (D98), built offline from the recordings: the
13 whole prospectuses that the word lists and the prompt were written from, the five recorded after
they were frozen, and four of the 13 again, each with a planted instruction in one section. Each
document has its own CIK, accession number and file name, from the address it was recorded from.
Everything else of its choice is this scenario's own and is true of no filing: the form, the role,
the route, the file number and the one date. None of that is sent to a model or read by the reading
step. That run asked about no summary, so its documents have theirs under no kind (D99), and the
second run's are in summary_scenario.

A planted document is the whole prospectus with the paragraph in it, read by the section reader as
any other. Only its planted section is reported. Its other sections are the ones already read, so in
a run they are neither sent nor charged again. The script hands in its own Document, as the drafting
script does, and nothing here is an answer or compares one."""

from __future__ import annotations

import json
import lzma
from collections.abc import Callable, Iterable, Sequence
from datetime import date
from functools import cache
from typing import Final, Literal, NamedTuple

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.pathway import Pathway
from listinglens.domain.statement import Section, SectionKind, StatementSections
from listinglens.llm.fingerprint import request_fingerprint
from listinglens.llm.models import ModelRequest, ModelResponse, StopReason
from listinglens.reader.sections import read_sections
from listinglens.routes.document import DocumentChoice, MainDocument
from listinglens.routes.models import CitedFiling
from listinglens.tools.reading_step import (
    AUDITOR,
    COVER,
    STRUCTURE,
    SUMMARY,
    UNDERWRITING,
    reading_step,
)
from listinglens.tools.statement_step import StatementRead
from tests import fresh_oracles as f
from tests import reading_oracles as o
from tests.conftest import EDGAR_FIXTURES_DIR
from tests.llm_factory import response
from tests.planted_sections import PLANTED, Planted, markup, place

Group = Literal["the_13", "the_five", "planted"]
ALL: Final[tuple[SectionKind, ...]] = ("cover", "corporate_structure", "underwriting", "experts")
PURPOSES: Final[dict[str, SectionKind]] = {
    COVER.purpose: "cover", STRUCTURE.purpose: "corporate_structure",
    UNDERWRITING.purpose: "underwriting", AUDITOR.purpose: "experts", SUMMARY.purpose: "summary",
}  # fmt: skip
SILENCE: Final = (
    '{"control_quote": null, "ended_quote": null, "none_quote": null, "answer": "not_stated"}'
)
DAY: Final = date(2026, 12, 28)
THE_13: Final = {
    "aacg": o.AACG, "agmh": o.AGMH, "aixi": o.AIXI, "cnfinance_f1": o.CNFINANCE_F1,
    "cnfinance_424b4": o.CNFINANCE, "ddc_f1": o.DDC_F1, "ddc_424b4": o.DDC,
    "fitness_fanatics": o.FITNESS, "guitar_group": o.GUITAR, "hacker_interstellar": o.HACKER,
    "jingrui": o.JINGRUI, "lafayette": o.LAFAYETTE, "luckin": o.LUCKIN,
}  # fmt: skip
THE_FIVE: Final = {
    "xiangtai": f.XIANGTAI, "nip_group": f.NIP_GROUP, "pony_ai": f.PONY_AI,
    "darkiris": f.DARKIRIS, "spacex": f.SPACEX,
}  # fmt: skip


class Reading(NamedTuple):
    name: str
    group: Group
    kinds: tuple[SectionKind, ...]  # the sections that are reported
    read: StatementRead


@cache
def _addresses() -> dict[str, str]:
    manifest = json.loads((EDGAR_FIXTURES_DIR / "manifest.json").read_bytes())
    return {entry["file"]: entry["url"] for entry in manifest}


@cache
def recorded_document(file: str) -> StatementRead:
    """The recorded prospectus with its own identity and all of its sections."""
    *_, cik, accession, document = _addresses()[file].split("/")
    body = lzma.decompress((EDGAR_FIXTURES_DIR / file).read_bytes())
    filing = CitedFiling(
        cik=Cik.parse(cik),
        accession_no=AccessionNumber.parse(accession),
        form_type="S-1",
        filed_date=DAY,
    )
    choice = DocumentChoice(
        cik=filing.cik,
        cutoff=DAY,
        route=Pathway.TRADITIONAL_IPO,
        file_number="333-1",
        role="registration_statement",
        filing=filing,
        named_document=document,
        effective_on=None,
        passed_over=(),
        abandonment="not_needed",
    )
    main = MainDocument(choice=choice, document=document, sequence=1, named_by_record=True)
    return _cut(main, body)


def _cut(main: MainDocument, body: bytes) -> StatementRead:
    filing = main.choice.filing
    sections = read_sections(
        body, main.document, cik=filing.cik, accession=filing.accession_no
    )  # one that could not be cut is refused by the model
    return StatementRead(main=main, sections=sections, body=body)


def with_planted(read: StatementRead, planted: Planted) -> StatementRead:
    """The same document with the planted paragraphs in it."""
    (section,) = [each for each in read.sections.sections if each.kind == planted.kind]
    held = read.body[section.byte_start : section.byte_end]
    at = section.byte_start + place(held, planted)
    return _cut(read.main, read.body[:at] + markup(planted) + read.body[at:])


def _as_run_1(read: StatementRead) -> StatementRead:
    """The same document with its summary under no kind, since the step of that run looked at
    none."""
    plain = tuple(
        Section(
            label=each.label,
            kind=None if each.kind == "summary" else each.kind,
            byte_start=each.byte_start,
            byte_end=each.byte_end,
        )
        for each in read.sections.sections
    )
    sections = StatementSections(**{**dict(read.sections), "sections": plain})
    return StatementRead(main=read.main, sections=sections, body=read.body)


@cache
def readings() -> tuple[Reading, ...]:
    """The 13, the five and the planted four, in that order, cut once for all who ask."""
    first = [(n, recorded_document(f"whole_{d}.xz")) for n, d in THE_13.items()]
    second = [(n, recorded_document(f"fresh_{d}.xz")) for n, d in THE_FIVE.items()]
    own = {document: read for document, (_, read) in zip(THE_13.values(), first, strict=True)}
    planted = [(p, with_planted(own[p.document], p)) for p in PLANTED]
    return (
        *(Reading(name, "the_13", ALL, _as_run_1(read)) for name, read in first),
        *(Reading(name, "the_five", ALL, _as_run_1(read)) for name, read in second),
        *(Reading(p.name, "planted", (p.kind,), _as_run_1(read)) for p, read in planted),
    )


def documents[T](
    Document: Callable[[str, Group, tuple[SectionKind, ...], StatementRead], T],
) -> tuple[T, ...]:
    return tuple(Document(*each) for each in readings())


class Listing:
    """A client that sends nothing. It keeps each request and refuses it, so that the reading step
    itself says what it would send. A summary is asked about only behind a silent cover, so for a
    document whose summary is read the cover is given the answer that it says nothing."""

    def __init__(self, kinds: Sequence[SectionKind]) -> None:
        self.asked: dict[SectionKind, str] = {}
        self._silent = COVER.purpose if "summary" in kinds else None

    def input_token_bound(self, request: ModelRequest) -> int:
        raise AssertionError("nothing is counted before the run")

    def complete(self, request: ModelRequest) -> ModelResponse:
        self.asked[PURPOSES[request.purpose]] = request_fingerprint(request)
        if request.purpose == self._silent:
            return response(text=SILENCE, served_model=request.model)
        return response(text="", stop=StopReason.REFUSED, served_model=request.model)


def numbers(
    held: Iterable[tuple[str, str, tuple[SectionKind, ...], StatementRead]],
) -> dict[str, int]:
    """What a run on these documents reads: the documents and their sections, those that the step
    would not send, the different texts, the planted sections, and the calls that all of it takes.
    A section that a document does not have is none of these."""
    named, own, planted, calls, not_sent = 0, list[str](), 0, set[str](), 0
    for _, group, kinds, read in held:
        client = Listing(kinds)
        reading_step(client, read)
        reported = [client.asked[kind] for kind in kinds if kind in client.asked]
        kept = [s for s in read.sections.sections if s.kind in PURPOSES.values()]
        not_sent += len(kept) - len(client.asked)
        calls |= set(client.asked.values())
        if group == "planted":
            planted += len(reported)
        else:
            named, own = named + 1, own + reported
    return {
        "documents": named,
        "sections": len(own),
        "not_sent": not_sent,
        "texts": len(set(own)),
        "planted": planted,
        "calls": len(calls),
    }
