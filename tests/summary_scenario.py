"""What the second run of the gated reading script reads (D99), built offline from the recordings:
the summaries of ten prospectuses, the seven that speak of a VIE and the three that deny one. The
reading step asks about a summary only behind sections that say nothing, so each document here is
one short cover in our own words and then the bytes of its own summary, with its own CIK, accession
number and file name. The cover is the same in all ten, so a run sends it once. Every document is
built through the constructors. Nothing here is an answer or compares one: those are in
summary_oracles."""

from __future__ import annotations

from collections.abc import Callable
from functools import cache
from typing import Final

from listinglens.domain.statement import Section, SectionKind, StatementSections
from listinglens.tools.statement_step import StatementRead
from tests.reading_scenario import THE_13, THE_FIVE, Group, Reading, recorded_document

COVER_BYTES: Final = (
    b"<p>Preliminary prospectus. This is the initial public offering of our ordinary shares.</p>"
)
KINDS: Final[tuple[SectionKind, ...]] = ("cover", "summary")
OF_THE_13: Final = (
    "aacg", "aixi", "fitness_fanatics", "guitar_group", "hacker_interstellar", "jingrui", "luckin"
)  # fmt: skip
OF_THE_FIVE: Final = ("xiangtai", "nip_group", "pony_ai")


def summaries_of(read: StatementRead) -> tuple[Section, ...]:
    return tuple(each for each in read.sections.sections if each.kind == "summary")


def behind_the_cover(read: StatementRead) -> StatementRead:
    """The short cover, then the document's own summary, and nothing else of it."""
    (own,) = summaries_of(read)
    body = COVER_BYTES + read.body[own.byte_start : own.byte_end]
    at, held = len(COVER_BYTES), read.sections
    sections = StatementSections(
        cik=held.cik,
        accession_no=held.accession_no,
        document_name=held.document_name,
        document_size=len(body),
        text_rules=held.text_rules,
        reading_rules=held.reading_rules,
        sections=(
            Section(label="Cover", kind="cover", byte_start=0, byte_end=at),
            Section(label=own.label, kind="summary", byte_start=at, byte_end=len(body)),
        ),
        alternate_page=None,
        ends_at_financial_statements=False,
        not_read=None,
    )
    return StatementRead(main=read.main, sections=sections, body=body)


@cache
def summary_readings() -> tuple[Reading, ...]:
    """The ten, those of the 13 first, cut once for all who ask."""
    files: list[tuple[str, Group, str]] = [
        *((name, "the_13", f"whole_{THE_13[name]}.xz") for name in OF_THE_13),
        *((name, "the_five", f"fresh_{THE_FIVE[name]}.xz") for name in OF_THE_FIVE),
    ]
    return tuple(
        Reading(name, group, KINDS, behind_the_cover(recorded_document(file)))
        for name, group, file in files
    )


def documents[T](
    Document: Callable[[str, Group, tuple[SectionKind, ...], StatementRead], T],
) -> tuple[T, ...]:
    return tuple(Document(*each) for each in summary_readings())
