"""The statements recorder's cases (D97): the filings, how much of each is kept, and what must be
true of each before anything is written. Every main document is the one file the filing's own index
page types as its form, never the file the record names. Fitness Fanatics' statements come from its
fetched record at DAY. The others are named here, by the architect's reads of 2026-12-22, and each
but CGL's is a row of a committed record."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Final, Literal, NamedTuple
from urllib.parse import parse_qs, urlsplit

from reading_cases import DAY, SUFFIXES, ReadingCase, Refused, _case, _new

from listinglens.domain.filing import FilingRef, ListedDocument
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.issuer import IssuerRecord
from listinglens.flags.notice_search import NoticeQuery, notice_query
from listinglens.flags.warning_search import auditor_query, going_concern_query
from listinglens.ingestion.endpoints import filing_document_url, full_text_search_url
from listinglens.routes.abandonment import AbandonmentQuery, abandonment_query
from listinglens.routes.events import counted
from listinglens.routes.registrations import entry_of, registrations

# page: the index page is committed. whole: also the main document, only in .scratch/statements/,
# which must begin with its committed window. record: the page and the main document are committed.
# apart: both are only in .scratch/statements/.
Keep = Literal["page", "whole", "record", "apart"]


class Statement(NamedTuple):
    stem: str
    cik: str
    accession: str
    form: str
    keep: Keep = "record"
    page: str | None = None  # its index page when committed already, read and never asked for
    typed: str | None = None  # the file its page must type, when the case names one
    in_record: bool = True  # False when no record names the filing, so its page must hold the CIK

    @property
    def at(self) -> str:
        return f"{self.stem}_{self.accession}"


# The 11 filings the settle step reads whose index page is not recorded.
SETTLED: Final = (
    Statement("aacg", "0001420529", "0001145549-08-000147", "F-1/A", "page"),
    Statement("agmh", "0001705402", "0001213900-17-012457", "F-1/A", "page"),
    Statement("aixi", "0001935172", "0001213900-23-017726", "F-1/A", "page"),
    Statement("luckin", "0001767582", "0001047469-19-002872", "F-1/A", "page"),
    Statement("trans_american", "0001990446", "0001683168-24-000829", "S-1/A", "whole"),
    Statement("coinbase", "0001679788", "0001628280-21-005373", "S-1/A", "whole"),
    Statement("coinbase", "0001679788", "0001628280-21-006850", "424B4", "whole"),
    Statement("spotify", "0001639920", "0001193125-18-092759", "F-1/A", "whole"),
    Statement("spotify", "0001639920", "0001193125-18-105231", "424B4", "whole"),
    Statement("amplitude", "0001866692", "0001193125-21-271522", "S-1/A", "whole"),
    Statement("amplitude", "0001866692", "0001193125-21-284799", "424B4", "whole"),
)
CNFINANCE: Final = _case("cnfinance", "0001733868")
CNFINANCE_ENTRY: Final = "333-226126"
STEPPED: Final = (  # its exhibit-only No. 4, and No. 3 before it
    Statement(
        "cnfinance",
        "0001733868",
        "0001193125-18-317180",
        "F-1/A",
        page="reading_indexpage_cnfinance_0001193125-18-317180.htm",
    ),
    Statement("cnfinance", "0001733868", "0001193125-18-314099", "F-1/A"),
)
FITNESS: Final = _new("fitness_fanatics", "0002065232", "FITNESS FANATICS")
FITNESS_ENTRY: Final = "333-298340"
FITNESS_LATEST: Final = "0001493152-26-053883"
OTHERS: Final = (
    Statement(  # its record names the fee exhibit (D95)
        "hacker_interstellar",
        "0002070237",
        "0001213900-26-015852",
        "F-1",
        page="reading_indexpage_hacker_interstellar_0001213900-26-015852.htm",
        typed="ea0243202-08.htm",
    ),
    Statement("cgl", "0001934387", "0001493152-26-017168", "F-1/A", in_record=False),
    Statement("cgl", "0001934387", "0001493152-26-011571", "F-1/A", in_record=False),
    Statement("agmh", "0001705402", "0001185185-25-002066", "F-1/A", "apart"),
)


def typed_file(case: Statement, listed: Sequence[ListedDocument]) -> str:
    """The file the filing's page types as its form, refused unless it is the only one, HTML or
    text, and the case's own where the case names one."""
    found = [document.filename for document in listed if document.document_type == case.form]
    said = f"not recorded: {case.stem}: the index page of {case.accession} types "
    said += f"{', '.join(found) or 'nothing'} as {case.form}"
    if len(found) != 1:
        raise Refused(f"{said}, not one file")
    if not found[0].casefold().endswith(SUFFIXES):
        raise Refused(f"{said}, not HTML or text")
    if case.typed is not None and found[0] != case.typed:
        raise Refused(f"{said}, not {case.typed}")
    return found[0]


def confirm_cik(case: Statement, page: bytes) -> None:
    """Refused when no record names the filing and its page does not hold the company's CIK."""
    if not case.in_record and case.cik.encode("ascii") not in page:
        said = f"the index page of {case.accession} does not hold CIK {case.cik}"
        raise Refused(f"not recorded: {case.stem}: {said}")


def _entry(company: ReadingCase, number: str, record: IssuerRecord) -> tuple[FilingRef, ...]:
    """The statements of the company's entry at DAY, oldest first, refused unless the entry is
    this registration."""
    entry = entry_of(registrations(counted(record, DAY)))
    found = "nothing" if entry is None else entry.file_number
    if entry is None or found != number:
        raise Refused(f"not recorded: {company.stem}: at {DAY} its entry is {found}, not {number}")
    return entry.statements


def confirm_stepped(record: IssuerRecord) -> None:
    """CNFinance's two are statements of its entry."""
    held = {ref.accession_no.dashed for ref in _entry(CNFINANCE, CNFINANCE_ENTRY, record)}
    for case in STEPPED:
        if case.accession not in held:
            said = f"{case.accession} is no statement of {CNFINANCE_ENTRY}"
            raise Refused(f"not recorded: {case.stem}: {said}")


def fitness_statements(record: IssuerRecord) -> tuple[Statement, ...]:
    """Every statement of Fitness Fanatics' entry at DAY, refused unless the entry is 333-298340,
    its latest is Amendment No. 3 and one came before. Its outcome and stage refuse nothing."""
    refs = _entry(FITNESS, FITNESS_ENTRY, record)
    latest = refs[-1].accession_no.dashed
    said = f"not recorded: {FITNESS.stem}: at {DAY} the latest statement of {FITNESS_ENTRY} is"
    if latest != FITNESS_LATEST:
        raise Refused(f"{said} {latest}, not {FITNESS_LATEST}")
    if len(refs) < 2:
        raise Refused(f"{said} its only one")
    return tuple(
        Statement(FITNESS.stem, FITNESS.cik, ref.accession_no.dashed, ref.form_type) for ref in refs
    )


def tool_file(company: ReadingCase, url: str) -> str:
    """The fixture of an answer only a tool asked for: a page of one of the two tools' searches, or
    a file of one of the company's filings. Refused unless the URL is exactly what the name says."""
    stem, cik = company.stem, Cik.parse(company.cik)
    asked = parse_qs(urlsplit(url).query)
    words, start = asked.get("q", [""])[0], asked.get("from", ["0"])[0]
    number = re.search(r'"([0-9]{3}-[0-9]+)"$', words)
    searches: list[tuple[str, NoticeQuery | AbandonmentQuery]] = [
        ("notices", notice_query(cik)),
        ("auditor", auditor_query(cik)),
        ("going_concern", going_concern_query(cik)),
        *([] if number is None else [(number[1], abandonment_query(cik, number[1]))]),
    ]
    for name, query in searches:
        page = int(start) if re.fullmatch("[0-9]+", start) else 0
        if url == full_text_search_url(
            query.query, forms=query.forms, ciks=query.ciks, from_offset=page
        ):
            tail = f"_from{page}" if page else ""
            return f"statement_search_{stem}_{name}{tail}.json"
    found = re.search(r"/([0-9]{10})([0-9]{2})([0-9]{6})/([A-Za-z0-9][A-Za-z0-9._-]*)$", url)
    if found is not None:
        accession = AccessionNumber.parse("-".join(found.groups()[:3]))
        if url == filing_document_url(cik, accession, found[4]):
            return f"statement_{stem}_{accession.dashed}_{found[4]}"
    raise Refused(f"not recorded: {stem}: a tool asked for {url}, which fits no file name")
