"""list_red_flags' two new searches on built filings (D87 commit 3, ruling 1), through the tool on
AGM Group's recorded stack with built search pages, documents and record rows: a filing read on
past a cover that only points at its exhibit, a deciding cover leaving its release unread, a
failed fetch listed and read on past, the limit counted in documents and stopping a filing part
way, the going-concern groups limited apart, a letter-only filing reading its cover, a document
not read, an alleviation beside existing doubt and alone, and each search failing alone."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple

import pytest

from listinglens.domain.identifiers import Cik
from listinglens.ingestion.endpoints import submissions_url
from listinglens.tools.args import ListRedFlagsArgs
from listinglens.tools.models_flags import ListRedFlagsResult
from tests.conftest import Route
from tests.notice_stack import document_url
from tests.test_tools_form25_lookups import with_rows
from tests.test_tools_notices_failures import hit, page_of
from tests.tools_stack import recorded_service
from tests.warning_stack import page_url

AGM = 1705402
DAY = datetime(2026, 11, 25, 12, tzinfo=UTC)
FIRM = "independent registered public accounting firm"
CHANGE = f"On November 2, 2026, the Company dismissed its {FIRM}, X LLP."
POINTER = "See Exhibit 99.1, a press release about the Company's auditor."
DOUBT = (
    "These conditions raise substantial doubt about the Company's ability to continue as a going "
    "concern."
)
NEGATED = "There is no substantial doubt about our ability to continue as a going concern."
LIFTED = (
    "The substantial doubt about our ability to continue as a going concern has been alleviated "
    "by the sponsor's commitment."
)
EASED = (
    "Management concluded that there is substantial doubt about the Company's ability to "
    "continue as a going concern, however, the sponsor's commitment is alleviating the "
    "substantial doubt."
)
RISK = "There is substantial doubt as to our ability to continue as a going concern."


def html(*paragraphs: str) -> bytes:
    return ("<html><body>" + "".join(f"<p>{p}</p>" for p in paragraphs) + "</body></html>").encode()


class Doc(NamedTuple):
    name: str
    file_type: str
    body: bytes | None  # None: the document fails to fetch


class Filing(NamedTuple):
    n: int
    filed: str
    docs: tuple[Doc, ...]
    form: str = "6-K"
    cover: bytes | None = None  # the row's own document, read when only its letter matched

    @property
    def accession(self) -> str:
        return f"0009999999-26-{self.n:06d}"


def call(
    tmp_path: Path, auditor: Sequence[Filing] = (), concern: Sequence[Filing] = (),
    extra: dict[str, Route] | None = None,
) -> tuple[ListRedFlagsResult, list[str]]:  # fmt: skip
    """AGM Group's result with these filings added to its record and the searches' pages built
    from them; every other recording as recorded."""
    filings = {f.n: f for f in (*auditor, *concern)}.values()
    rows = [
        {"accessionNumber": f.accession, "filingDate": f.filed, "form": f.form,
         "acceptanceDateTime": f"{f.filed}T12:00:00.000Z", "primaryDocument": f"p{f.n}.htm",
         "reportDate": "2025-12-31" if f.form == "20-F" else ""}
        for f in filings
    ]  # fmt: skip
    routes: dict[str, Route] = {submissions_url(Cik.parse(AGM)): (200, with_rows("agmh", rows, {}))}
    for search, found in (("auditor", auditor), ("going_concern", concern)):
        hits = [hit(f.accession, d.name, f.filed, d.file_type) for f in found for d in f.docs]
        routes[page_url(search, "agmh")] = (200, page_of(hits))
    for f in (*auditor, *concern):  # a filing both searches match routes each one's documents
        for d in f.docs:
            routes[document_url(AGM, f.accession, d.name)] = d.body or (404, b"not found")
        if f.cover is not None:
            routes[document_url(AGM, f.accession, f"p{f.n}.htm")] = f.cover
    routes |= extra or {}
    with recorded_service(tmp_path, overrides=routes, start=DAY) as (service, routed, _):
        result = service.list_red_flags(ListRedFlagsArgs(cik=str(AGM)))
    return result, list(routed.requested)


def built(result: ListRedFlagsResult, kind: str) -> list[tuple[str, str | None, str | None]]:
    """The built filings' flags of the kind: accession, detail and the quote's document."""
    return [
        (f.filing.accession_no or "", f.detail, f.quote.document_name if f.quote else None)
        for f in (*result.flags, *result.history)
        if f.kind == kind and (f.filing.accession_no or "").startswith("0009999999")
    ]


def asked(requested: list[str], f: Filing, name: str) -> bool:
    return document_url(AGM, f.accession, name) in requested


def test_a_filing_reads_on_past_a_cover_that_only_points_at_its_exhibit(tmp_path: Path) -> None:
    f = Filing(
        1, "2026-11-03", (Doc("c.htm", "6-K", html(POINTER)), Doc("r.htm", "EX-99.1", html(CHANGE)))
    )
    result, requested = call(tmp_path, auditor=[f])
    assert built(result, "reported_auditor_change") == [(f.accession, "dismissed", "r.htm")]
    s = result.auditor_search
    assert (s.matched, s.read, s.after_decision, s.limit_reached, s.readings) == (2, 2, 0, 0, 1)
    assert requested.index(document_url(AGM, f.accession, "c.htm")) < requested.index(
        document_url(AGM, f.accession, "r.htm")
    )


def test_a_deciding_cover_leaves_its_release_unread(tmp_path: Path) -> None:
    f = Filing(
        1, "2026-11-03", (Doc("c.htm", "6-K", html(CHANGE)), Doc("r.htm", "EX-99.1", html(CHANGE)))
    )
    result, requested = call(tmp_path, auditor=[f])
    assert built(result, "reported_auditor_change") == [(f.accession, "dismissed", "c.htm")]
    s = result.auditor_search
    assert (s.matched, s.read, s.after_decision, s.readings) == (2, 1, 1, 1)
    assert asked(requested, f, "c.htm") and not asked(requested, f, "r.htm")


def test_a_failed_fetch_is_listed_counted_and_read_on_past(tmp_path: Path) -> None:
    f = Filing(1, "2026-11-03", (Doc("c.htm", "6-K", None), Doc("r.htm", "EX-99.1", html(CHANGE))))
    result, _ = call(tmp_path, auditor=[f])
    assert built(result, "reported_auditor_change") == [(f.accession, "dismissed", "r.htm")]
    s = result.auditor_search
    assert (s.matched, s.read, s.after_decision, s.readings) == (2, 1, 0, 1)
    assert [(x.status, x.document, x.error) for x in s.lookups] == [
        ("unavailable", "c.htm", "filing_not_found")
    ]


def test_the_limit_counts_documents_and_stops_a_filing_part_way(tmp_path: Path) -> None:
    """The newest filing read on through both its documents counts two, seven more count one each,
    and the tenth fetched is a filing's cover, so its release and the last filing are past it."""
    both = (Doc("c1.htm", "6-K", html(POINTER)), Doc("r1.htm", "EX-99.1", html(POINTER)))
    seven = [
        Filing(n, f"2026-11-{10 + n}", (Doc(f"c{n}.htm", "6-K", html(POINTER)),))
        for n in range(2, 9)
    ]
    part = Filing(
        10,
        "2026-11-05",
        (Doc("c10.htm", "6-K", html(POINTER)), Doc("r10.htm", "EX-99.1", html(CHANGE))),
    )
    last = Filing(11, "2026-11-04", (Doc("c11.htm", "6-K", html(CHANGE)),))
    result, requested = call(tmp_path, auditor=[Filing(1, "2026-11-20", both), *seven, part, last])
    s = result.auditor_search
    assert (s.matched, s.read, s.limit_reached, s.readings) == (12, 10, 2, 9)
    assert built(result, "reported_auditor_change") == []  # the part-read filing keeps its cover's
    assert (len(s.mentions), s.mentions_omitted) == (3, 6)
    assert [str(m.filing.filed_date) for m in s.mentions] == [
        "2026-11-20",
        "2026-11-18",
        "2026-11-17",
    ]
    assert [(x.status, x.document) for x in s.lookups] == [
        ("limit_reached", "r10.htm"), ("limit_reached", "c11.htm"),
    ]  # fmt: skip
    assert not asked(requested, part, "r10.htm") and not asked(requested, last, "c11.htm")


def test_the_going_concern_groups_are_limited_apart(tmp_path: Path) -> None:
    six = [
        Filing(n, f"2026-11-{10 + n}", (Doc(f"g{n}.htm", "EX-99.1", html(NEGATED)),))
        for n in range(1, 8)
    ]
    annual = [
        Filing(20 + n, f"2026-10-{10 + n}", (Doc(f"a{n}.htm", "20-F", html(DOUBT)),), form="20-F")
        for n in range(1, 5)
    ]
    result, _ = call(tmp_path, concern=[*six, *annual])
    s = result.going_concern_search
    assert (s.matched, s.read, s.limit_reached, s.readings) == (11, 9, 2, 9)
    assert [(x.status, x.document) for x in s.lookups] == [
        ("limit_reached", "g1.htm"),
        ("limit_reached", "a1.htm"),
    ]
    doubts = built(result, "going_concern_doubt")
    assert [(d, q) for _, d, q in doubts] == [("company", f"a{n}.htm") for n in (4, 3, 2)]
    periods = {
        f.period
        for f in result.flags
        if f.kind == "going_concern_doubt"
        and f.filing.accession_no in {a.accession for a in annual}
    }
    assert {str(p) for p in periods} == {"2025-12-31"}


def test_a_letter_only_filing_reads_its_cover_and_names_the_letter(tmp_path: Path) -> None:
    f = Filing(1, "2026-11-03", (Doc("l.htm", "EX-16.1", None),), cover=html(CHANGE))
    result, requested = call(tmp_path, auditor=[f])
    assert built(result, "reported_auditor_change") == [(f.accession, "dismissed", "p1.htm")]
    flag = next(x for x in result.flags if x.filing.accession_no == f.accession)
    assert flag.auditor_letter == "l.htm" and not asked(requested, f, "l.htm")
    # The same filing's going-concern flag never carries the auditor search's letter.
    doubt = Filing(1, "2026-11-03", (Doc("g.htm", "EX-99.1", html(DOUBT)),))
    result, _ = call(tmp_path / "both", auditor=[f], concern=[doubt])
    mine = [x for x in result.flags if x.filing.accession_no == f.accession]
    assert sorted((x.kind, x.auditor_letter) for x in mine) == [
        ("going_concern_doubt", None), ("reported_auditor_change", "l.htm"),
    ]  # fmt: skip


def test_a_failed_fetch_counts_against_the_limit(tmp_path: Path) -> None:
    """Eleven filings of one document each, the newest failing: nine read, one unavailable and
    one past the limit of ten fetched."""
    found = [
        Filing(
            n, f"2026-11-{10 + n}", (Doc(f"c{n}.htm", "6-K", None if n == 11 else html(POINTER)),)
        )
        for n in range(1, 12)
    ]
    result, _ = call(tmp_path, auditor=found)
    s = result.auditor_search
    assert (s.matched, s.read, s.limit_reached, s.readings) == (11, 9, 1, 9)
    assert [(x.status, x.document) for x in s.lookups] == [
        ("unavailable", "c11.htm"), ("limit_reached", "c1.htm"),
    ]  # fmt: skip


def test_a_document_not_read_is_a_lookup_and_nothing_else(tmp_path: Path) -> None:
    f = Filing(1, "2026-11-03", (Doc("x.pdf", "EX-99.1", b"%PDF-1.4 substantial doubt"),))
    result, _ = call(tmp_path, concern=[f])
    s = result.going_concern_search
    assert (s.read, s.readings, s.mentions) == (1, 1, ())
    assert [(x.status, x.document, x.not_read) for x in s.lookups] == [
        ("not_read", "x.pdf", "not_text")
    ]


def test_an_alleviation_is_context_beside_existing_doubt_and_alone(tmp_path: Path) -> None:
    both = Filing(1, "2026-11-04", (Doc("b.htm", "EX-99.1", html(EASED, RISK)),))
    alone = Filing(2, "2026-11-03", (Doc("a.htm", "EX-99.1", html(LIFTED)),))
    result, _ = call(tmp_path, concern=[both, alone])
    assert built(result, "going_concern_doubt") == [(both.accession, "company", "b.htm")]
    (context,) = [k for k in result.context if k.kind == "going_concern_alleviated"]
    quotes = [
        (e.filing.accession_no, e.quote.anchor_text if e.quote else "") for e in context.cited
    ]
    assert [a for a, _ in quotes] == [both.accession, alone.accession]
    assert "alleviating" in quotes[0][1] and "alleviated" in quotes[1][1]
    assert result.going_concern_search.alleviations_beside == 1


@pytest.mark.parametrize("search", ["auditor", "going_concern"])
def test_each_search_failing_alone_leaves_the_other_and_its_kinds(
    tmp_path: Path, search: str
) -> None:
    result, _ = call(tmp_path, extra={page_url(search, "agmh"): (503, b"busy")})
    failed, other = (
        (result.auditor_search, result.going_concern_search)
        if search == "auditor"
        else (result.going_concern_search, result.auditor_search)
    )
    assert (failed.status, failed.error, other.status) == ("unavailable", "upstream_error", "read")
    kind = "reported_auditor_change" if search == "auditor" else "going_concern_doubt"
    assert {c.kind for c in result.flag_counts if not c.looked_for} == {kind}
