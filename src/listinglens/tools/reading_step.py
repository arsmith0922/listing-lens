from __future__ import annotations

from collections.abc import Callable
from typing import Final, NamedTuple

from pydantic import BaseModel, ConfigDict, ValidationError

from listinglens.core.errors import (
    BudgetExceeded,
    InputValidationError,
    ProviderRejected,
    ProviderUnavailable,
    UnexpectedModelResponse,
)
from listinglens.domain.reading import (
    AuditorFacts,
    FactNotRead,
    StatementFacts,
    SummaryNotAsked,
    SummaryVie,
    UnderwritingFacts,
    Unread,
    VieFact,
    document_vie,
    summary_needed,
)
from listinglens.domain.statement import Section, SectionKind
from listinglens.llm.client import ModelClient
from listinglens.llm.models import (
    Effort,
    Message,
    ModelRequest,
    ModelResponse,
    ResponseFormat,
    StopReason,
)
from listinglens.llm.projector import project_model
from listinglens.reader.fact_checks import check_auditor, check_underwriting
from listinglens.reader.fact_forms import AuditorForm, UnderwritingForm, VieForm
from listinglens.reader.fact_words import READING_RULES, names_it
from listinglens.reader.quote_search import Searchable, Source, searchable
from listinglens.reader.quotes import Where
from listinglens.reader.sections import section_text
from listinglens.reader.vie_checks import check_summary, check_vie
from listinglens.tools.reading_prompt import (
    AUDITOR_SYSTEM,
    PROMPT_VERSION,
    UNDERWRITING_SYSTEM,
    VIE_SYSTEM,
    holds_marker,
    user_turn,
)
from listinglens.tools.statement_step import StatementRead

# The reading step (D98), called by nothing yet: from the document the read step gives to the facts
# a small model reads in five of its sections, each checked by code. One call for each section, with
# no tools and no retry. The fifth, the summary (D99), is asked about last, and only when the cover
# and the corporate structure say nothing of a VIE and it holds a word of one. The filing's words
# stand in the user turn and nowhere else: no error and no log of this module holds them. It takes
# any ModelClient and builds none, so whoever calls it counts and caps the calls. A section that
# gives no answer has its reason, and the others go on. Once the provider could not answer at all,
# nothing more is asked, because each further call could block the thread for minutes. Every other
# error is a fault in the program or its setup, and is not caught (D80).
STRICT: Final = ConfigDict(frozen=True, strict=True, extra="forbid")
FORMAT_NAME: Final = "reading"
_STOPS: Final[dict[StopReason, Unread]] = {
    StopReason.REFUSED: "refused",
    StopReason.TRUNCATED: "cut_off",
    StopReason.CONTEXT_FULL: "context_full",
}


class ReadingConfig(BaseModel):
    model_config = STRICT

    model: str = "claude-haiku-5-5"
    effort: Effort = "low"
    max_tokens: int = 4_000  # thinking is counted in it
    max_section: int = 120_000  # characters


DEFAULT_CONFIG: Final = ReadingConfig()


class Ask[F: BaseModel, A](NamedTuple):
    """What is asked of one kind of section: the call's purpose, its system text and its form, the
    check of a filled form, and the section's facts when it was not read."""

    kind: SectionKind
    purpose: str
    system: str
    form: type[F]
    check: Callable[[F, Searchable, Source], A]
    unread: Callable[[FactNotRead], A]


def _no_vie(why: FactNotRead) -> VieFact:
    return why


def _no_underwriting(why: FactNotRead) -> UnderwritingFacts:
    return UnderwritingFacts(underwriters=why, commitment=why)


def _no_auditor(why: FactNotRead) -> AuditorFacts:
    return AuditorFacts(auditor=why, location=why)


COVER: Final = Ask("cover", "reading.cover_vie", VIE_SYSTEM, VieForm, check_vie, _no_vie)
STRUCTURE: Final = Ask(
    "corporate_structure", "reading.structure_vie", VIE_SYSTEM, VieForm, check_vie, _no_vie
)
SUMMARY: Final = Ask("summary", "reading.summary_vie", VIE_SYSTEM, VieForm, check_summary, _no_vie)
UNDERWRITING: Final = Ask(
    "underwriting",
    "reading.underwriting",
    UNDERWRITING_SYSTEM,
    UnderwritingForm,
    check_underwriting,
    _no_underwriting,
)
AUDITOR: Final = Ask(
    "experts", "reading.auditor", AUDITOR_SYSTEM, AuditorForm, check_auditor, _no_auditor
)


def section_request[F: BaseModel, A](
    ask: Ask[F, A], text: str, config: ReadingConfig = DEFAULT_CONFIG
) -> ModelRequest:
    """The one request for a section. The filing's text is in the user turn alone."""
    schema = project_model(ask.form, order="declared").schema_text
    return ModelRequest(
        model=config.model,
        system=ask.system,
        system_cache=None,
        messages=(Message(role="user", text=user_turn(text)),),
        response_format=ResponseFormat(name=FORMAT_NAME, schema_text=schema),
        max_tokens=config.max_tokens,
        effort=config.effort,
        purpose=ask.purpose,
    )


def _text(read: StatementRead, section: Section) -> str:
    text = section_text(read.body, section)
    if text is None:  # the read step never gives a document whose bytes are not text
        raise InputValidationError(field="body", value=read.sections.accession_no.dashed)
    return text


def _to_send(read: StatementRead, kind: SectionKind, most: int) -> tuple[Section, str] | Unread:
    """The one section of the kind with its text, or why nothing is sent. A kind the contents list
    twice is not read: picking one would hide the other."""
    held = [section for section in read.sections.sections if section.kind == kind]
    if len(held) != 1:
        return "section_repeated" if held else "section_missing"
    text = _text(read, held[0])
    if len(text) > most:
        return "section_too_long"
    return "marker_in_section" if holds_marker(text) else (held[0], text)


class _Reader:
    """One document's calls, in the order they are asked for."""

    def __init__(self, client: ModelClient, read: StatementRead, config: ReadingConfig) -> None:
        self._client = client
        self._read = read
        self._config = config
        self._provider_is_down = False

    def facts[F: BaseModel, A](self, ask: Ask[F, A]) -> A:
        """The section's facts. A reason that needs no call comes before the provider's state."""
        found = _to_send(self._read, ask.kind, self._config.max_section)
        if isinstance(found, str):
            return ask.unread(FactNotRead(reason=found))
        section, text = found
        answer = self._answer(section_request(ask, text, self._config))
        if isinstance(answer, str):
            return ask.unread(FactNotRead(reason=answer))
        try:
            form = ask.form.model_validate_json(answer.text)
        except ValidationError:
            return ask.unread(FactNotRead(reason="answer_invalid"))
        held = self._read.sections
        where = Where(held.cik, held.accession_no, held.document_name)
        source = Source(where, section.label, (section.byte_start, section.byte_end))
        return ask.check(form, searchable(text), source)

    def _answer(self, request: ModelRequest) -> ModelResponse | Unread:
        """The completed response, or why there is none."""
        if self._provider_is_down:
            return "provider_failed"
        try:
            response = self._client.complete(request)
        except BudgetExceeded:
            return "budget_stopped"  # a smaller section may still fit
        except ProviderUnavailable:
            self._provider_is_down = True
            return "provider_failed"
        except (ProviderRejected, UnexpectedModelResponse):
            return "provider_failed"
        return response if response.stop is StopReason.COMPLETED else _STOPS[response.stop]


def _summary(
    reader: _Reader, read: StatementRead, cover: VieFact, structure: VieFact
) -> SummaryVie:
    """The summary's answer, or why the model was not asked. The search of its words is free, so it
    comes first, and it takes in every summary that the contents list."""
    if not summary_needed(cover, structure):
        return SummaryNotAsked(reason="not_needed")
    held = [section for section in read.sections.sections if section.kind == SUMMARY.kind]
    if not held:
        return SummaryNotAsked(reason="no_summary")
    if not any(names_it(_text(read, section)) for section in held):
        return SummaryNotAsked(reason="no_words")
    return reader.facts(SUMMARY)


def reading_step(
    client: ModelClient, read: StatementRead, config: ReadingConfig = DEFAULT_CONFIG
) -> StatementFacts:
    """The facts of one document, from at most five calls, with the versions they were read
    under."""
    reader, held = _Reader(client, read, config), read.sections
    cover, structure = reader.facts(COVER), reader.facts(STRUCTURE)
    underwriting, auditor = reader.facts(UNDERWRITING), reader.facts(AUDITOR)
    summary = _summary(reader, read, cover, structure)
    return StatementFacts(
        cik=held.cik,
        accession_no=held.accession_no,
        document_name=held.document_name,
        model=config.model,
        prompt_version=PROMPT_VERSION,
        reading_rules=READING_RULES,
        underwriting=underwriting,
        auditor=auditor,
        cover_vie=cover,
        structure_vie=structure,
        summary_vie=summary,
        vie=document_vie(cover, structure, summary),
    )
