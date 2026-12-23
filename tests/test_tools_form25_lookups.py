"""classify_pathway's Form 25 lookups through the tool service (D81), on the recorded stack at
2026-11-25: each company asking for exactly its documents in order (the IPO header, then the Form
25 its delisted stage rests on, then the counterparty); each status (read, unavailable,
no_document and limit_reached), every unread Form 25 staying an end; any other error not
swallowed; and the order ruling B set, shown on records with rows added by hand."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from listinglens.core.errors import InputValidationError
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.pathway import Pathway
from listinglens.ingestion.endpoints import filing_document_url, submissions_url
from listinglens.ingestion.service import IngestionService
from listinglens.tools.args import ClassifyPathwayArgs, GetIssuerStructureArgs
from listinglens.tools.models_route import ClassifyPathwayResult
from tests import settling_oracles as o
from tests.conftest import EDGAR_FIXTURES_DIR, Route
from tests.form25_oracles import ORACLES
from tests.issuer_support import RECORDED
from tests.routes_records import FORM25
from tests.settle_stack import settle_urls
from tests.test_tools_classify_pathway import A425, LCAA, LOTUS, LUCID, S1, header_requests
from tests.tools_stack import FORM25_FILINGS, form25_url, recorded_service

DAY = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)
W = "0001354457-21-001150"  # Lucid's warrants' 25-NSE
WARRANTS = (EDGAR_FIXTURES_DIR / "form25_lucid_25nse.xml").read_bytes()
COMMON = (EDGAR_FIXTURES_DIR / "form25_puda_25nse.xml").read_bytes()
NUMBERS = {stem: number for stem, number, _ in FORM25_FILINGS}
CANDIDATES = ("trans_american", "luckin", "aixi", "aacg", "agmh", "coinbase")


def documents_of(stem: str) -> list[str]:
    """What the settle step asks for, last and in the set's order (D86): each candidate filing's
    index page, then the document it types (D97)."""
    return [url for d in o.DOCUMENTS if d.stem == stem for url in settle_urls(stem, d.filing)]


# What each company asks for beyond get_issuer_structure's reads, in order (D81's bound, and by
# D86's at most two documents more, each after its index page: no recorded one is stepped over).
EXTRA: dict[str, list[str]] = {
    "lucid": [*header_requests(LUCID, S1), form25_url("lucid", W)],
    "lotus": [*header_requests(LOTUS, A425), submissions_url(LCAA)],
    **{stem: [form25_url(stem, NUMBERS[stem])] for stem in ("lcaa", "puda")},
    "luckin": [form25_url("luckin", NUMBERS["luckin"]), *documents_of("luckin")],
    "credit_suisse": [form25_url("credit_suisse", NUMBERS["credit_suisse"])],
    **{stem: documents_of(stem) for stem in CANDIDATES if stem != "luckin"},
}

COUNTS = {
    "lucid": 3, "lotus": 3, "lcaa": 1, "luckin": 5, "puda": 1, "credit_suisse": 1,
    "trans_american": 2, "aixi": 4, "aacg": 4, "agmh": 4, "coinbase": 4,
}  # fmt: skip


def call(
    tmp_path: Path, stem: str, overrides: dict[str, Route] | None = None
) -> tuple[ClassifyPathwayResult, list[str]]:
    with recorded_service(tmp_path, overrides=overrides, start=DAY) as (service, routed, _):
        result = service.classify_pathway(ClassifyPathwayArgs(cik=str(RECORDED[stem])))
    return result, list(routed.requested)


def with_rows(stem: str, rows: list[dict[str, str]], change: dict[str, dict[str, str]]) -> bytes:
    """The company's recorded submissions with rows added and a row's fields changed."""
    document = json.loads((EDGAR_FIXTURES_DIR / f"submissions_{stem}.json").read_bytes())
    recent = document["filings"]["recent"]
    for fields in rows:
        for key, column in recent.items():
            column.append(fields.get(key, 0 if isinstance(column[0], int) else ""))
    for accession, fields in change.items():
        at = recent["accessionNumber"].index(accession)
        for key, value in fields.items():
            recent[key][at] = value
    return json.dumps(document).encode()


def form_row(accession: str, filed: str, form: str = "25-NSE", items: str = "") -> dict[str, str]:
    document = "xslF25X02/primary_doc.xml" if form == "25-NSE" else "x.htm"
    return {
        "accessionNumber": accession,
        "filingDate": filed,
        "acceptanceDateTime": f"{filed}T12:00:00.000Z",
        "form": form,
        "items": items,
        "primaryDocument": document,
    }


def raw_url(stem: str, accession: str) -> str:
    cik = Cik.parse(RECORDED[stem])
    return filing_document_url(cik, AccessionNumber.parse(accession), "primary_doc.xml")


@pytest.mark.parametrize("stem", list(RECORDED))
def test_each_company_asks_for_its_documents_in_order_and_reads_its_form_25(
    tmp_path: Path, stem: str
) -> None:
    cik = str(RECORDED[stem])
    with recorded_service(tmp_path / "s", start=DAY) as (service, routed, _):
        service.get_issuer_structure(GetIssuerStructureArgs(cik=cik))
        asked = list(routed.requested)
    result, requested = call(tmp_path / "p", stem)
    assert requested == [*asked, *EXTRA.get(stem, [])]
    assert len(requested) - len(asked) == COUNTS.get(stem, 0)  # within 6 + p, and 4 more
    shown = [(f.status, f.effect, f.filing.accession_no) for f in result.form25_lookups]
    if stem in FORM25:
        oracle = ORACLES[FORM25[stem]]
        assert shown == [("read", oracle.effect, oracle.accession.dashed)]
    else:
        assert shown == []
    stage = {"lucid": "merger_completed", "credit_suisse": "listed", "luckin": "delisted"}
    assert stage.get(stem, result.stage) == result.stage


@pytest.mark.parametrize(
    ("overrides", "kind", "fetched"),
    [
        ({raw_url("lucid", W): (404, b"not found")}, "filing_not_found", True),
        ({raw_url("lucid", W): (503, b"busy")}, "upstream_error", True),
        (
            {submissions_url(LUCID): with_rows("lucid", [], {W: {"primaryDocument": "../x.xml"}})},
            "malformed_payload",
            False,
        ),
    ],
    ids=["404", "503", "refused_name"],
)
def test_a_form_25_that_cannot_be_fetched_is_unavailable_and_stays_an_end(
    tmp_path: Path, overrides: dict[str, Route], kind: str, fetched: bool
) -> None:
    result, requested = call(tmp_path, "lucid", overrides)
    assert [(f.status, f.error, f.effect) for f in result.form25_lookups] == [
        ("unavailable", kind, None)
    ]
    assert (raw_url("lucid", W) in requested) == fetched
    assert (result.route, result.stage) == (Pathway.DE_SPAC, "delisted")


def test_a_form_25_with_no_document_is_no_document_and_stays_an_end(tmp_path: Path) -> None:
    record = with_rows("lucid", [], {W: {"primaryDocument": ""}})
    result, requested = call(tmp_path, "lucid", {submissions_url(LUCID): record})
    assert [(f.status, f.error) for f in result.form25_lookups] == [("no_document", None)]
    assert raw_url("lucid", W) not in requested
    assert result.stage == "delisted"


def test_a_fourth_form_25_is_limit_reached_unfetched_and_stays_an_end(tmp_path: Path) -> None:
    later = ["0001354457-22-000001", "0001354457-22-000002", "0001354457-22-000003"]
    days = ["2022-01-03", "2022-02-01", "2022-03-01"]
    rows = [form_row(a, d) for a, d in zip(later, days, strict=True)]
    overrides: dict[str, Route] = {submissions_url(LUCID): with_rows("lucid", rows, {})}
    overrides |= {raw_url("lucid", accession): WARRANTS for accession in later}
    result, requested = call(tmp_path, "lucid", overrides)
    assert [(f.status, f.filing.accession_no) for f in result.form25_lookups] == [
        ("read", W), ("read", later[0]), ("read", later[1]), ("limit_reached", later[2])
    ]  # fmt: skip
    documents = [url for url in requested if url.endswith("primary_doc.xml")]
    assert documents == [raw_url("lucid", a) for a in (W, later[0], later[1])]
    assert result.stage == "delisted"
    assert result.stages[-1].filings[0].accession_no == later[2]


def test_an_unexpected_error_in_a_form_25_lookup_is_not_swallowed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*_: object) -> None:
        raise InputValidationError(field="primary_document", value="x")

    monkeypatch.setattr(IngestionService, "primary_document", refuse)
    with pytest.raises(InputValidationError):
        call(tmp_path, "lucid")


X = "0001354457-24-000999"  # a 25-NSE added to Lotus's record by hand


def test_a_class_removal_that_uncovers_a_shell_merger_ends_the_partner_wait(
    tmp_path: Path,
) -> None:
    rows = [
        form_row("0001104659-24-000777", "2024-06-03", "8-K", "5.06"),
        form_row(X, "2024-06-10"),
    ]
    overrides: dict[str, Route] = {submissions_url(LOTUS): with_rows("lotus", rows, {})}
    result, requested = call(tmp_path, "lotus", overrides | {raw_url("lotus", X): WARRANTS})
    assert requested == [submissions_url(LOTUS), raw_url("lotus", X)]  # no 425 header, no partner
    assert result.route == Pathway.REVERSE_MERGER
    assert result.counterparty_lookup.status == "not_needed"
    assert [(f.status, f.effect) for f in result.form25_lookups] == [("read", "class_removal")]


def test_lotus_after_a_class_removal_still_makes_its_counterparty_lookup(tmp_path: Path) -> None:
    overrides: dict[str, Route] = {
        submissions_url(LOTUS): with_rows("lotus", [form_row(X, "2024-06-10")], {}),
        raw_url("lotus", X): WARRANTS,
    }
    result, requested = call(tmp_path, "lotus", overrides)
    assert requested == [
        submissions_url(LOTUS),
        raw_url("lotus", X),  # the reading comes before the counterparty (ruling B)
        *header_requests(LOTUS, A425),
        submissions_url(LCAA),
    ]
    assert (result.route, result.counterparty_lookup.status) == (Pathway.DE_SPAC, "read")
    assert "delisted" not in [fact.stage for fact in result.stages]


def test_the_ipo_header_decides_which_form_25_is_read(tmp_path: Path) -> None:
    """An earlier Form 25 (warrants) before Lucid's merger and a later one (common stock) after it,
    with no periodic report between and over 10 days after its exchange transfer (D79): with its
    header Lucid was an absorbed SPAC, whose delisted stage rests on the later one, so only that
    one is read."""
    early, late = "0001354457-21-000111", "0001354457-21-000222"
    rows = [form_row(early, "2021-03-01"), form_row(late, "2021-08-05")]
    overrides: dict[str, Route] = {
        submissions_url(LUCID): with_rows("lucid", rows, {}),
        raw_url("lucid", early): WARRANTS,
        raw_url("lucid", late): COMMON,
    }
    result, requested = call(tmp_path, "lucid", overrides)
    assert requested == [
        submissions_url(LUCID),
        *header_requests(LUCID, S1),
        raw_url("lucid", late),
    ]
    assert [(f.effect, f.filing.accession_no) for f in result.form25_lookups] == [
        ("delisting", late)
    ]
    assert (result.route, result.stage) == (Pathway.SPAC_IPO, "delisted")


def _credit_suisse(tmp_path: Path, description: str) -> ClassifyPathwayResult:
    """Credit Suisse's recorded 25-NSE served by hand with another class (D83)."""
    body = (
        '<?xml version="1.0"?>\n<notificationOfRemoval><descriptionClassSecurity>'
        f"{description}</descriptionClassSecurity><ruleProvision>17 CFR 240.12d2-2(a)(2)"
        "</ruleProvision></notificationOfRemoval>"
    ).encode()
    overrides: dict[str, Route] = {raw_url("credit_suisse", NUMBERS["credit_suisse"]): (200, body)}
    result, _ = call(tmp_path, "credit_suisse", overrides)
    return result


def test_a_class_not_read_reaches_the_tool_with_its_quote_and_stays_an_end(tmp_path: Path) -> None:
    result = _credit_suisse(tmp_path, "Gizmos")
    lookup = result.form25_lookups[0]
    assert (lookup.status, lookup.effect, lookup.not_read, lookup.classes) == (
        "read",
        "not_read",
        "unknown_class",
        (),
    )
    assert [(u.reason, u.quote and u.quote.anchor_text) for u in lookup.unread] == [
        ("unknown_class", "Gizmos")
    ]
    assert result.stage == "delisted"


def test_a_maturing_class_naming_no_kind_is_a_class_removal_through_the_tool(
    tmp_path: Path,
) -> None:
    text = "Five-Year Contingent Protection Securities linked to the S&P 500 Index, maturing "
    result = _credit_suisse(tmp_path, text.replace("&", "&amp;") + "September 30, 2008")
    lookup = result.form25_lookups[0]
    assert (lookup.effect, [c.kind for c in lookup.classes], lookup.unread) == (
        "class_removal",
        ["notes"],
        (),
    )
    assert lookup.classes[0].quote.anchor_text == text + "September 30, 2008"
    assert result.stage == "listed"
