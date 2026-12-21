"""The abandonment recorder's cases (D96): the companies, the day, and what each search must show
before anything is written. Which registration is searched, what the search asks and what a hit
shows are routes/abandonment.py's own answers at DAY. The cases only say what those answers must
be, by the architect's reads of 2026-12-20, so a record or a search that disagrees is refused."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final, NamedTuple
from urllib.parse import parse_qs, urlsplit

from reading_cases import DAY, ReadingCase, Refused, _case, _new, _raw

from listinglens.domain.filing import ListedDocument
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.issuer import IssuerRecord
from listinglens.domain.search import FullTextSearchResult
from listinglens.flags.notice_search import notice_query
from listinglens.flags.warning_search import auditor_query, going_concern_query
from listinglens.routes.abandonment import (
    AbandonmentCheck,
    abandonment_found,
    abandonment_to_check,
)


class AbandonmentCase(NamedTuple):
    company: ReadingCase  # its record committed, or fetched and held by the SEC's name (D94)
    searched: str  # the one file number the rule searches at DAY
    order: str  # the SEC order that search must match
    unmatched: tuple[str, ...]  # file numbers no tool searches, whose search must match nothing
    statement: bool  # its entry's latest statement recorded, and classify_pathway run too


CASES: Final = (
    AbandonmentCase(
        _case("jingrui_wang_pu", "0001998284"),
        "333-285871",
        "9999999997-26-001188",
        ("333-298785",),
        False,  # D95 recorded what classify_pathway reads for it
    ),
    AbandonmentCase(
        _new("lafayette_energy", "0001936031", "LAFAYETTE ENERGY"),
        "333-276319",
        "9999999997-26-001309",
        (),
        True,
    ),
)


def check_of(case: AbandonmentCase, record: IssuerRecord) -> AbandonmentCheck:
    """The one registration the rule searches at DAY, refused unless it is the case's, alone."""
    plan = abandonment_to_check(record, DAY)
    found = (*plan.to_search, *plan.limit_reached)
    numbers = [check.file_number for check in found]
    if numbers != [case.searched]:
        said = f"at {DAY} the rule searches {', '.join(numbers) or 'nothing'}"
        raise Refused(f"not recorded: {case.company.stem}: {said}, not {case.searched} alone")
    return found[0]


def confirm(
    case: AbandonmentCase, check: AbandonmentCheck, number: str, found: FullTextSearchResult
) -> None:
    """Refused unless the search fits its page and shows what the case expects: its order for the
    number searched, and no hit at all for another. Each is read by abandonment_found against the
    searched registration's own rows, so the negative case could match the same order."""
    said = f"not recorded: {case.company.stem}: the search for {number}"
    if found.truncated:
        raise Refused(f"{said} fills its page of {len(found.hits)} hits")
    order = abandonment_found(check._replace(file_number=number), found.hits).order
    matched = None if order is None else order.accession_no.dashed
    wanted = case.order if number == case.searched else None
    if matched != wanted or (wanted is None and found.hits):
        named = ", ".join(sorted({hit.accession.dashed for hit in found.hits}))
        raise Refused(f"{said} matches {named or 'nothing'}, not {wanted or 'nothing'}")


def statement_name(case: AbandonmentCase, check: AbandonmentCheck) -> str:
    """The main document the record names for the entry's latest statement, HTML or text."""
    latest = check.latest
    return _raw(case.company.stem, latest.accession_no, latest.primary_document, any_kind=False)


def confirm_typed(
    case: AbandonmentCase, check: AbandonmentCheck, raw: str, listed: Sequence[ListedDocument]
) -> None:
    """Refused unless the file the record names is the one file the filing's own page types as
    its form, so the window is both what the settle step reads and the typed file (fold-in 2)."""
    form = check.latest.form_type
    typed = [document.filename for document in listed if document.document_type == form]
    if typed != [raw]:
        said = f"the index page types {', '.join(typed) or 'nothing'} as {form}"
        raise Refused(f"not recorded: {case.company.stem}: {said}, and the record names {raw}")


def extra_name(case: AbandonmentCase, url: str) -> str:
    """The fixture of an answer only a tool asked for: a page of one of list_red_flags' searches,
    named by the search, or a file of a filing, named by its accession and its own name."""
    parts, stem, cik = urlsplit(url), case.company.stem, Cik.parse(case.company.cik)
    asked = parse_qs(parts.query)
    if "q" in asked:
        searches = {
            notice_query(cik).query: "notices",
            auditor_query(cik).query: "auditor",
            going_concern_query(cik).query: "going_concern",
        }
        tail = f"_from{asked['from'][0]}" if "from" in asked else ""
        return f"abandonment_search_{stem}_{searches[asked['q'][0]]}{tail}.json"
    folder, name = parts.path.split("/")[-2:]
    return f"abandonment_{stem}_{AccessionNumber.parse(folder).dashed}_{name}"
