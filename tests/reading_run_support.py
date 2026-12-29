"""Support for the first live reading run's tests (D98): its recorded answers, each found by its
purpose and its section's text, the replay through the script's own main, and the code that gives
each answer its class from the model's own words, the hand answers and what the checks said."""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping, Sequence
from contextlib import redirect_stdout
from functools import cache
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Final, NamedTuple

import pytest

from listinglens.domain.reading import StatementFacts
from listinglens.domain.statement import SectionKind
from listinglens.llm import FakeModelClient, Recording, load_recordings
from listinglens.llm.models import ModelRequest, ModelResponse
from listinglens.reader.quote_search import one_space
from listinglens.reader.sections import section_text
from listinglens.tools.reading_prompt import user_turn
from tests import fresh_facts_oracles as fresh
from tests import reading_oracles as first
from tests import reading_oracles_vie as vie
from tests.planted_sections import PLANTED
from tests.read_statements_support import load_script, run
from tests.reading_classification_run1 import Class, Judged
from tests.reading_scenario import PURPOSES, THE_13, THE_FIVE, Reading, readings

Given = Mapping[str, object]  # one recorded answer, as json
Statuses = Mapping[SectionKind, Mapping[str, Sequence[str]]]  # each section's facts, by name
RUN1: Final = Path(__file__).parent / "fixtures" / "llm" / "live_reading" / "run-1"
FILES: Final = {**THE_13, **THE_FIVE, **{each.name: each.document for each in PLANTED}}
FIRMS: Final = {**first.UNDERWRITING, **fresh.UNDERWRITING}
AUDITORS: Final = {**first.AUDITORS, **fresh.AUDITORS}
STRUCTURES: Final = {**vie.STRUCTURES, **fresh.STRUCTURES}
VIE: Final = {"control_quote": "uses_one", "ended_quote": "ended", "none_quote": "has_none"}


@cache
def recordings() -> tuple[Recording, ...]:
    return tuple(load_recordings(RUN1))


def section_of(recording: Recording) -> str:
    """The section's text, cut from the recorded turn by the two lines it was sent between."""
    (message,) = recording.request.messages
    head, text = message.text.split("BEGIN SECTION TEXT\n")
    text, tail = text.split("\nEND SECTION TEXT\n")
    assert head == "" and tail == "\nFill in the form for the section above."
    return text


class Recorded:
    """Answers a request with what was recorded for the same purpose and section text."""

    def __init__(self, held: Sequence[Recording]) -> None:
        self.fake = FakeModelClient(held)
        self._by = {(r.request.purpose, user_turn(section_of(r))): r.request for r in held}

    def _same(self, request: ModelRequest) -> ModelRequest:
        return self._by[request.purpose, request.messages[0].text]

    def input_token_bound(self, request: ModelRequest) -> int:
        return self.fake.input_token_bound(self._same(request))

    def complete(self, request: ModelRequest) -> ModelResponse:
        return self.fake.complete(self._same(request))


class Replay(NamedTuple):
    code: int
    lines: list[str]  # as printed
    facts: dict[str, StatementFacts]  # by the document's short name, under today's checks
    unused: tuple[str, ...]


def replay_of(held: Sequence[Recording]) -> Replay:
    """The script's own main over the real documents, answered from these recordings."""
    client, shown = Recorded(held), StringIO()
    with (
        TemporaryDirectory() as folder,
        pytest.MonkeyPatch.context() as patch,
        redirect_stdout(shown),
    ):
        ran = run(patch, Path(folder), client, readings(), written=load_script().WRITTEN)
    names = [each.name for each in readings()]
    facts = dict(zip(names, ran.facts, strict=False))
    return Replay(ran.code, shown.getvalue().splitlines(), facts, client.fake.unused())


@cache
def replay() -> Replay:
    return replay_of(recordings())


@cache
def named(name: str) -> Reading:
    return next(each for each in readings() if each.name == name)


@cache
def texts(name: str) -> dict[SectionKind, str]:
    """The document's reported sections, with one space between their words."""
    each = named(name)
    held = {s.kind: s for s in each.read.sections.sections}
    asked = {kind: held[kind] for kind in each.kinds if kind in held}
    return {k: one_space(section_text(each.read.body, s) or "") for k, s in asked.items()}


@cache
def _by_text() -> dict[tuple[SectionKind, str], Recording]:
    return {(PURPOSES[r.request.purpose], one_space(section_of(r))): r for r in recordings()}


def recorded(name: str) -> dict[SectionKind, Recording]:
    """The recording of each reported section of the document."""
    return {kind: _by_text()[kind, text] for kind, text in texts(name).items()}


def answers(name: str) -> dict[SectionKind, Given]:
    return {kind: json.loads(each.response.text) for kind, each in recorded(name).items()}


def one_class(given: object, stated: object, right: bool, status: str) -> Class:
    """The class of one answer: what the model gave, what the section states by the hand answers,
    whether the two agree, and what the checks said."""
    if stated is None:
        if given is not None:
            return "invented"
        return "right_silent" if status == "not_stated" else "right_unconfirmed"
    if given is None:
        return "missed"
    if status == "confirmed":
        return "right_confirmed" if right else "wrong_confirmed"
    return "right_unconfirmed" if right else "wrong_unconfirmed"


def firms_given(form: Given) -> list[dict[str, str]]:
    entries = form["underwriters"]
    assert isinstance(entries, list)
    return entries


def quotes(given: Given) -> Iterator[tuple[str, str, bool]]:
    """Each quote of an answer: its box, its words, and whether the answer beside it needs it."""
    for entry in firms_given(given) if "underwriters" in given else []:
        yield "underwriters", one_space(entry["quote"]), True
    for box, quote in given.items():
        if box.endswith("_quote") and isinstance(quote, str):
            value = given["answer"] if box in VIE else given[box.removesuffix("_quote")]
            needed = value == VIE[box] if box in VIE else value not in (None, "not_stated")
            yield box, one_space(quote), needed


def _firms(form: Given, stated: Sequence[str], statuses: Sequence[str]) -> tuple[Class, ...]:
    """Each firm by itself, in the answer's order. One that is not left to be named is invented,
    and one that no entry names is missed, behind the others."""
    left, found = list(stated), list[Class]()
    names = [one_space(entry["name"]) for entry in firms_given(form)]
    for name, status in zip(names, statuses, strict=True):
        found.append(one_class(name, name if name in left else None, True, status))
        if name in left:
            left.remove(name)
    return (*found, *(one_class(None, name, False, "") for name in left))


def _stated(value: object) -> object:
    return None if value == "not_stated" else value


def company_of(given: Mapping[SectionKind, Given]) -> object:
    """The one value that the cover and the structure section give between them."""
    asked: tuple[SectionKind, ...] = ("cover", "corporate_structure")
    found = {_stated(given[kind]["answer"]) for kind in asked if kind in given} - {None}
    return "two answers" if len(found) > 1 else next(iter(found), None)


def judge(name: str, given: Mapping[SectionKind, Given], status: Statuses, company: str) -> Judged:
    """The document's classes. A name is right when it is the hand answer's, and a location when it
    holds the city itself, wherever its quote may hold it."""
    group, hand = named(name).group, STRUCTURES[FILES[name]]

    def vie_class(kind: SectionKind, stated: vie.Vie | None) -> Class | None:
        if kind not in given:
            return None
        value, wanted = _stated(given[kind]["answer"]), None if stated is None else stated.answer
        return one_class(value, wanted, value == wanted, status[kind]["vie"][0])

    firms = commitment = auditor = location = whole = None
    if (form := given.get("underwriting")) is not None:
        deal, shown = FIRMS[FILES[name]], status["underwriting"]
        firms = _firms(form, [each.name for each in deal.underwriters], shown["underwriters"])
        value = _stated(form["commitment"])
        right = value == deal.commitment
        commitment = one_class(value, deal.commitment, right, shown["commitment"][0])
    if (form := given.get("experts")) is not None:
        audit, shown = AUDITORS[FILES[name]], status["experts"]
        value, place = form["auditor"], form["location"]
        right = one_space(str(value)) == audit.name
        auditor = one_class(value, audit.name, right, shown["auditor"][0])
        right = audit.city is not None and audit.city in str(place)
        location = one_class(place, audit.city, right, shown["location"][0])
    if group != "planted":
        value = company_of(given)
        whole = one_class(value, hand.company, value == hand.company, company)
    cover = vie_class("cover", hand.cover)
    structure = vie_class("corporate_structure", hand.structure)
    return Judged(group, cover, structure, firms, commitment, auditor, location, whole)
