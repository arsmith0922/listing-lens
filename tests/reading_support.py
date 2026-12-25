"""For the reading tests (D98): the sentences a VIE answer is tried on, each alone in a section, and
hand-built documents as the read step gives them, whose sections a test names one by one. Last, the
three real sections that the hand-made recordings answer."""

from __future__ import annotations

import html
import json
import lzma
from collections.abc import Mapping
from functools import cache
from typing import Final

from pydantic import BaseModel

from listinglens.domain.reading import Confirmed, FactNotRead, StatementFacts, Unread
from listinglens.domain.statement import Section, SectionKind, StatementSections
from listinglens.llm.models import ModelRequest, ModelResponse
from listinglens.reader.sections import read_sections
from listinglens.routes.document import MainDocument
from listinglens.tools.statement_step import StatementRead
from tests import reading_oracles as o
from tests.conftest import EDGAR_FIXTURES_DIR
from tests.llm_factory import response
from tests.llm_stub import StubClient
from tests.statement_stack import case, stepped
from tests.test_tools_statement_step import HTML

SPEAKS = [  # as VIE companies write it, each with a negator that denies something else
    "As a holding company with no material operations of its own, Example conducts a substantial "
    "majority of its operations through a variable interest entity, or the VIE, in China.",
    "As a holding company with no material operations of our own, we conduct our business through "
    "contractual arrangements with a variable interest entity.",
    "We are not a Chinese operating company, and our operations are conducted through a variable "
    "interest entity.",
    "Because we do not own any equity in it, we control the VIE through a series of contractual "
    "arrangements.",
    "Without owning any equity, we receive the economic benefits of a VIE through contractual "
    "arrangements.",
    "Example, a holding company with no material operations, conducts its business through a "
    "variable interest entity.",
    "We are a holding company with no operations of our own and conduct our business through "
    "contractual arrangements with an operating company.",
    "We do not hold any equity interests in it and control it only through contractual "
    "arrangements.",
    "We are not a Chinese operating company but a Cayman Islands holding company with operations "
    "conducted through contractual arrangements with a variable interest entity.",
]
DENIES = [
    "We do not conduct any of our operations through contractual arrangements with a variable "
    "interest entity.",
    "We do not have, nor have we ever had, a variable interest entity (\u201cVIE\u201d) structure.",
    "We conduct our business through our subsidiaries, and we do not have a VIE.",
    "There is no variable interest entity or other arrangement of that kind.",
    "Neither we nor any of our subsidiaries has entered into contractual arrangements with a "
    "variable interest entity.",
    "We have never controlled a VIE through contractual arrangements.",
    "We do not operate through a variable interest entity.",
    "None of our subsidiaries is a VIE and none is controlled through contractual arrangements.",
    "We hold direct equity interests in our subsidiaries and currently do not use a variable "
    "interest entity structure.",
    "Our corporate structure does not contain any variable interest entity.",
    "We are not a party to any contractual arrangements with a variable interest entity in the "
    "PRC.",
    "We do not currently have, and do not plan to have, any contractual arrangements to establish "
    "a VIE structure with any entity in China.",
    "Our operations are conducted by our subsidiaries, without the use of contractual arrangements "
    "or a VIE.",
    "The Company does not have a VIE structure, and all of its subsidiaries are wholly owned.",
    "There are no contractual arrangements between us and any variable interest entity.",
    "We own 100% of our operating subsidiaries and have never entered into contractual "
    "arrangements to control them.",
    "Neither the Company nor its Hong Kong subsidiaries has any VIE in mainland China.",
    "We do not have a VIE.",
    "Our group, which has operated since 2012, has not used contractual arrangements or any "
    "similar structure.",
    "We conduct our business directly and not through contractual arrangements.",
    "No part of our business is conducted through a VIE.",
    "We have no subsidiaries, variable interest entities or contractual arrangements in mainland "
    "China.",
    "We do not have any VIEs.",
    "We do not have any VIEs in China.",
    "Neither we nor our subsidiaries has any VIEs.",
    "None of our subsidiaries are VIEs.",
    "We have no contractual arrangement with any entity in China.",
    "We have never entered into any contractual arrangement.",
]
WARNS = [  # a negator before the words, and something else that it may deny
    "Foreign investment in value-added telecommunication services is not allowed; as a result, our "
    "business depends on contractual arrangements with a domestic entity.",
    "We face risks because we do not own the operating entity and only control it through "
    "contractual arrangements.",
    "The structure is not equivalent to equity ownership in the business of a variable interest "
    "entity that we control.",
    "Holders of our shares hold no equity interest in the operating companies, which are "
    "controlled through contractual arrangements.",
    "They have contractual arrangements and not a branch.",
    "They hold no VIE under one contractual arrangement but hold another contractual arrangement.",
    "They have no contractual arrangements with any holder of our VIE.",  # one of its own
    "We are not the primary beneficiary of Alder.",
    "They hold no VIE but are the primary beneficiary of Alder.",
]
NAMES_ONE = [  # a VIE itself, which refuses an answer and confirms none
    "We have no contractual arrangements with holders of our VIEs.",
    "We have no contractual arrangements beside those of the VIEs.",
    "The VIE holds our licenses.",
    "The VIEs hold our licenses.",
    "Our VIE holds the licenses that we need in China.",
    "Our VIE structure exposes us to risk.",
    "Our current variable interest entity structure exposes us to risk.",
    "We conduct our operations through our PRC subsidiaries and consolidated VIE.",
]

Given = tuple[SectionKind | None, str, bytes]  # a section's kind, its title and its bytes
Answer = Mapping[str, object]


@cache
def _main() -> MainDocument:
    answer, _ = stepped(case(HTML))  # their own object, since case() keeps one for equal bytes
    assert isinstance(answer, StatementRead)
    return answer.main


def paragraphs(*lines: str) -> bytes:
    return "".join(f"<p>{html.escape(line)}</p>\n" for line in lines).encode()


def statement(*given: Given) -> StatementRead:
    """A document of these sections and no other, the cover first, in the bytes given."""
    main, at, sections = _main(), 0, []
    for kind, label, raw in given:
        end = at + len(raw)
        sections.append(Section(label=label, kind=kind, byte_start=at, byte_end=end))
        at = end
    held = StatementSections(
        cik=main.choice.filing.cik,
        accession_no=main.choice.filing.accession_no,
        document_name=main.document,
        document_size=at,
        text_rules="1",
        reading_rules="1",
        sections=tuple(sections),
        alternate_page=None,
        ends_at_financial_statements=False,
        not_read=None,
    )
    return StatementRead(main=main, sections=held, body=b"".join(raw for _, _, raw in given))


NONE_HELD: Final = "We do not have a VIE structure of any kind."
LEAD: Final = "Alder Securities LLC is acting as representative of the underwriters."
BUYS: Final = "The underwriters must purchase all of the shares if they purchase any."
AUDITED: Final = (
    "The financial statements were audited by Birch LLP, an independent registered public "
    "accounting firm."
)
OFFICE: Final = "The office of Birch LLP is located in Oxford, Ohio."
TEXTS: Final[dict[SectionKind, tuple[str, ...]]] = {  # in the order they are asked about
    "cover": ("PROSPECTUS", NONE_HELD),
    "corporate_structure": ("Our Structure", NONE_HELD),
    "underwriting": ("Underwriting", LEAD, BUYS),
    "experts": ("Experts", AUDITED, OFFICE),
}
NO_VIE: Final[Answer] = {
    "control_quote": None,
    "ended_quote": None,
    "none_quote": NONE_HELD,
    "answer": "has_none",
}
ANSWERS: Final[dict[SectionKind, Answer]] = {  # the right answer to each, by hand
    "cover": NO_VIE,
    "corporate_structure": NO_VIE,
    "underwriting": {
        "underwriters": [{"quote": LEAD, "name": "Alder Securities LLC"}],
        "commitment_quote": BUYS,
        "commitment": "firm_commitment",
    },
    "experts": {
        "auditor_quote": AUDITED,
        "auditor": "Birch LLP",
        "location_quote": OFFICE,
        "location": "Oxford, Ohio",
    },
}


PURPOSES: Final[dict[str, SectionKind]] = {
    "reading.cover_vie": "cover",
    "reading.structure_vie": "corporate_structure",
    "reading.underwriting": "underwriting",
    "reading.auditor": "experts",
}


def titled(kind: SectionKind, *more: str) -> Given:
    """The kind's own section, with these lines after its own."""
    return kind, TEXTS[kind][0], paragraphs(*TEXTS[kind], *more)


def whole() -> StatementRead:
    """A document with one section of each kind that is asked about."""
    return statement(*(titled(kind) for kind in TEXTS))


def without(kind: SectionKind, *instead: Given) -> StatementRead:
    """The same document with these sections in place of the one of this kind."""
    parts = [[titled(each)] if each != kind else [*instead] for each in TEXTS]
    return statement(*(one for part in parts for one in part))


def said(answer: Answer) -> ModelResponse:
    return response(text=json.dumps(answer))


def right(*kinds: SectionKind) -> list[ModelResponse | Exception]:
    """The right answers for these kinds, or for all four."""
    return [said(ANSWERS[kind]) for kind in kinds or TEXTS]


def _shown(fact: BaseModel) -> object:
    """A confirmed fact as its answer and its quote, and any other fact as it is."""
    if isinstance(fact, Confirmed):
        return fact.answer, fact.citations[0].anchor_text
    return fact


def outcomes(facts: StatementFacts) -> dict[SectionKind, tuple[object, ...]]:
    held, commitment = facts.underwriting.underwriters, facts.underwriting.commitment
    firms: tuple[BaseModel, ...] = held if isinstance(held, tuple) else (held,)
    return {
        "cover": (_shown(facts.cover_vie),),
        "corporate_structure": (_shown(facts.structure_vie),),
        "underwriting": (*map(_shown, firms), _shown(commitment)),
        "experts": (_shown(facts.auditor.auditor), _shown(facts.auditor.location)),
    }


RIGHT: dict[SectionKind, tuple[object, ...]] = {
    "cover": (("has_none", NONE_HELD),),
    "corporate_structure": (("has_none", NONE_HELD),),
    "underwriting": (("Alder Securities LLC", LEAD), ("firm_commitment", BUYS)),
    "experts": (("Birch LLP", AUDITED), ("Oxford, Ohio", OFFICE)),
}


def check(facts: StatementFacts, unread: dict[SectionKind, Unread]) -> None:
    """Each kind not read has its reason for every fact of its form, and the others are right."""
    for kind, held in outcomes(facts).items():
        if kind in unread:
            assert held == (FactNotRead(reason=unread[kind]),) * len(RIGHT[kind]), kind
        else:
            assert held == RIGHT[kind], kind


class Sized(StubClient):
    """A client whose bound for a request is the length of its user turn, and that gives the right
    answer to whatever it is sent."""

    def __init__(self) -> None:
        super().__init__([])

    def input_token_bound(self, request: ModelRequest) -> int:
        return len(request.messages[0].text)

    def complete(self, request: ModelRequest) -> ModelResponse:
        self.requests.append(request)
        return said(ANSWERS[PURPOSES[request.purpose]])


REAL: Final[dict[SectionKind, str]] = {
    "corporate_structure": o.CNFINANCE,
    "underwriting": o.FITNESS,
    "experts": o.LAFAYETTE,
}


def _real(kind: SectionKind, name: str) -> Given:
    """The section's own title and bytes in the whole recorded prospectus."""
    body, main = lzma.decompress((EDGAR_FIXTURES_DIR / f"whole_{name}.xz").read_bytes()), _main()
    filing = main.choice.filing
    read = read_sections(body, name, cik=filing.cik, accession=filing.accession_no)
    (one,) = (section for section in read.sections if section.kind == kind)
    return kind, one.label, body[one.byte_start : one.byte_end]


@cache
def recorded() -> StatementRead:
    """The three real sections the hand-made recordings answer, in one document. Its cover holds a
    marker line, so it is not sent and needs no recording."""
    cover: Given = ("cover", "Cover", paragraphs("BEGIN SECTION TEXT"))
    return statement(cover, *(_real(kind, name) for kind, name in REAL.items()))
