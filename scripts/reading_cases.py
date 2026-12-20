"""The reading recorder's cases (D94): the companies, the day, and the filings recorded for each.
The filing each case reads is the one the route layer names, routes/document.py's role_document on
the pure classifier's candidate set at DAY. The cases only say which other filings are recorded
beside it: CNFinance's and DDC's statements of hard case c (their registration statements read too,
as settling needs both), every statement of the three entries in registration, and Jingrui Wang
Pu's SEC STAFF ACTION, found by form and date."""

from __future__ import annotations

from datetime import date
from typing import Final, NamedTuple

from listinglens.core.errors import InputValidationError
from listinglens.domain.identifiers import AccessionNumber
from listinglens.domain.issuer import IssuerRecord
from listinglens.ingestion.endpoints import raw_document_name
from listinglens.issuer.build import build_issuer_structure
from listinglens.routes.classify import classify_route
from listinglens.routes.document import role_document
from listinglens.routes.events import counted
from listinglens.routes.registrations import entry_of, registrations

DAY: Final = date(2026, 12, 19)  # fixed, so a filing made after the plan changes nothing selected
OFFERING: Final = "offering_forms_alike"
STAFF_ACTION: Final = "SEC STAFF ACTION"
SUFFIXES: Final = (".htm", ".html", ".txt")


class ReadingCase(NamedTuple):
    stem: str
    cik: str
    words: str | None  # None when its record is committed, else held by the SEC's name for the CIK
    every: bool  # every statement of its entry indexed too (the three in registration)
    statements: tuple[str, ...]  # statements indexed by hand (hard case c), each its entry's own
    both: bool  # its registration statement's document read too, as settling needs (ruling 12)
    staff_action: date | None  # the day of the one SEC STAFF ACTION row recorded beside it


def _case(stem: str, cik: str, statements: tuple[str, ...] = ()) -> ReadingCase:
    """A company whose record is committed."""
    return ReadingCase(stem, cik, None, False, statements, bool(statements), None)


def _new(stem: str, cik: str, words: str, staff_action: date | None = None) -> ReadingCase:
    """A company in registration, its record fetched and checked against the SEC's name."""
    return ReadingCase(stem, cik, words, True, (), False, staff_action)


CASES: Final = (
    _case("aacg", "0001420529"),
    _case("agmh", "0001705402"),
    _case("aixi", "0001935172"),
    _case("luckin", "0001767582"),
    _case("cnfinance", "0001733868", ("0001193125-18-317180", "0001193125-18-318460")),
    _case("ddc", "0001808110", ("0001213900-23-087762",)),
    _new("hacker_interstellar", "0002070237", "HACKER INTERSTELLAR"),
    _new("jingrui_wang_pu", "0001998284", "JINGRUI WANG PU", date(2026, 7, 10)),
    _new("guitar_group", "0002127447", "GUITAR GROUP"),
)


class Refused(Exception):
    """Why a case is not recorded, in the words the run prints."""


class Filing(NamedTuple):
    accession: AccessionNumber
    raw: str | None  # the main document its row names, when it is fetched, else None


def _raw(stem: str, accession: AccessionNumber, listed: str | None, *, any_kind: bool) -> str:
    """The main document a row names, refused unless HTML or text (the staff action's excepted)."""
    if listed is None:
        raise Refused(f"not recorded: {stem}: {accession.dashed} names no main document")
    try:
        raw = raw_document_name(listed)
    except InputValidationError:
        raise Refused(f"not recorded: {stem}: {listed!a} is no document name") from None
    if not any_kind and not raw.casefold().endswith(SUFFIXES):
        raise Refused(f"not recorded: {stem}: {raw} is not HTML or text")
    return raw


def filings_of(case: ReadingCase, record: IssuerRecord) -> tuple[Filing, ...]:
    """The case's filings, each once: the one the route layer names, then the statements recorded
    beside it in filing order, then the staff action. Everything as of DAY."""
    filings = counted(record, DAY)
    result = classify_route(record, build_issuer_structure(record, DAY), DAY)
    found = result.candidates
    entry = entry_of(registrations(filings))
    if found is None or found.why != OFFERING or entry is None:
        reads = result.outcome if found is None else f"candidates {found.why}"
        reads += "" if result.route is None else f" {result.route}"
        raise Refused(f"not recorded: {case.stem}: at {DAY} it reads as {reads}")
    chosen = role_document(found)
    raw = _raw(case.stem, chosen.filing.accession_no, chosen.primary_document, any_kind=False)
    held = [Filing(chosen.filing.accession_no, raw)]
    statement = next(d for d in found.documents if d.role == "registration_statement")
    ours = {ref.accession_no.dashed: ref for ref in entry.statements}
    named = [*case.statements, *(ours if case.every else ())]
    for dashed in sorted(set(named), key=named.index):
        ref = ours.get(dashed)
        if ref is None:
            raise Refused(f"not recorded: {case.stem}: {dashed} is no statement of its entry")
        if ref.accession_no == chosen.filing.accession_no:
            continue
        read = case.both and ref.accession_no == statement.filing.accession_no
        listed = ref.primary_document
        document = _raw(case.stem, ref.accession_no, listed, any_kind=False) if read else None
        held.append(Filing(ref.accession_no, document))
    if case.both and statement.filing.accession_no.dashed not in named:
        raise Refused(f"not recorded: {case.stem}: its registration statement is not named")
    if case.staff_action is not None:
        day = case.staff_action
        rows = [r for r in filings if r.form_type == STAFF_ACTION and r.filed_date == day]
        if len(rows) != 1:
            raise Refused(f"not recorded: {case.stem}: {len(rows)} {STAFF_ACTION} rows on {day}")
        (row,) = rows
        raw = _raw(case.stem, row.accession_no, row.primary_document, any_kind=True)
        held.append(Filing(row.accession_no, raw))
    return tuple(held)
