"""classify_pathway's projection (D80) on the pure route layer and the settle step over the
recorded documents (D86): Coinbase on the tool day as a whole result written by hand; Lucid with
its IPO header and Lotus with its counterparty, each lookup shown as it was made; for all twelve
recorded companies, every value and every filing of the route layer's answer, as settled,
reaching the view unchanged and in order; and a hand-built shell merger's successor filing, which
no recorded company has, reaching the view cited."""

from __future__ import annotations

from datetime import date

import pytest
from pydantic import BaseModel

from listinglens.domain.company import CompanyRef, ResolvedCompany
from listinglens.domain.identifiers import Cik
from listinglens.domain.pathway import Pathway
from listinglens.routes.history import History, other_registrations
from listinglens.routes.models import CitedFiling, RouteResult
from listinglens.routes.removals import removal_to_check
from listinglens.routes.statements import earlier_statements
from listinglens.tools.echo import CompanyEcho, echo_of
from listinglens.tools.models_abandonment import Abandonments
from listinglens.tools.models_route import (
    ClassifyPathwayResult,
    CounterpartyLookupView,
    IpoHeaderLookupView,
    SpacEvidenceView,
)
from listinglens.tools.models_settle import SettlementView
from listinglens.tools.models_structure import SecRecordCitationView
from listinglens.tools.project_abandonment import AbandonmentStep, abandonments_view
from listinglens.tools.project_route import NOT_NEEDED, Form25Lookup, Lookup, cite, route_result
from listinglens.tools.project_settle import settlement_view
from listinglens.tools.settle_step import SettleStep, settle_step
from tests.conftest import RepositoryFactory
from tests.issuer_support import HAND, RECORDED, record_of
from tests.route_tool_literals import COINBASE
from tests.routes_oracle_support import at
from tests.routes_records import (
    FORM25,
    D,
    classify,
    counterparty,
    hand,
    reading_of,
    row,
    run,
    run_as_served,
)
from tests.settle_stack import RecordedDocuments

TODAY = "2026-10-31"  # the tool stack's day (tests/tools_stack.py)
S1 = at("lucid", "0001104659-20-083464", "S-1", "2020-07-14")  # Lucid's IPO S-1
T425 = at("lotus", "0001104659-23-008580", "425", "2023-01-31")  # Lotus's first 425
LCAA = Cik.parse(RECORDED["lcaa"])


NOT_SETTLED: SettlementView = settlement_view(SettleStep("not_needed"))
NO_OTHERS = Abandonments((), 0, ())  # no other registration and no search (D96)


def company_of(stem: str) -> ResolvedCompany:
    cik = Cik.parse(RECORDED[stem])
    return ResolvedCompany(cik=cik, issuer_name=stem, ref=CompanyRef(cik=cik))


def echo(stem: str) -> CompanyEcho:
    return echo_of(company_of(stem))


def form25_of(factory: RepositoryFactory, stem: str) -> tuple[Form25Lookup, ...]:
    """The Form 25 the service reads for the company (D81): the one its delisted stage rests on,
    read from the recorded bytes. Each recorded company has at most one."""
    if stem not in FORM25:
        return ()
    named = removal_to_check(run_as_served(factory, stem, TODAY), ())
    assert named is not None
    return (Form25Lookup(named, "read", reading_of(stem)),)


def served(factory: RepositoryFactory, stem: str) -> tuple[RouteResult, Lookup, Lookup]:
    """The route layer's answer on the tool day as the service will ask for it, and the lookups
    it would make: Lucid's IPO header, the Form 25 readings, Lotus's 425 header and L Catterton's
    record."""
    if stem == "lotus":
        found = run(factory, "lotus", TODAY, counterparty(factory, TODAY))
        return found, NOT_NEEDED, Lookup(T425, LCAA)
    readings = [read.reading for read in form25_of(factory, stem) if read.reading is not None]
    found = run_as_served(factory, stem, TODAY, readings)
    return found, Lookup(S1) if stem == "lucid" else NOT_NEEDED, NOT_NEEDED


def settled_as_served(
    factory: RepositoryFactory, stem: str
) -> tuple[RouteResult, Lookup, Lookup, SettleStep]:
    """The answer the service gives on the tool day: the route layer's, then the settle step over
    the recorded documents."""
    found, ipo, party = served(factory, stem)
    form25 = form25_of(factory, stem)
    earlier = earlier_statements(record_of(factory, stem), found)
    done, step = settle_step(RecordedDocuments(), company_of(stem), found, ipo, form25, earlier)
    return done, ipo, party, step


def history_of(factory: RepositoryFactory, stem: str, found: RouteResult) -> History:
    """The registrations beside the answer's entry (D96). No company here is ever searched."""
    entry = None if found.registration is None else found.registration.file_number
    return other_registrations(record_of(factory, stem), D(TODAY), (), entry)


def others_of(factory: RepositoryFactory, stem: str, found: RouteResult) -> Abandonments:
    return abandonments_view(history_of(factory, stem, found), AbandonmentStep())


def projected(factory: RepositoryFactory, stem: str) -> ClassifyPathwayResult:
    done, ipo, party, step = settled_as_served(factory, stem)
    form25 = form25_of(factory, stem)
    others = others_of(factory, stem, done)
    return route_result(
        echo(stem), D(TODAY), done, ipo, party, form25, settlement_view(step), others
    )


def test_coinbase_on_the_tool_day_projects_to_the_hand_written_result(
    repository_factory: RepositoryFactory,
) -> None:
    found = run(repository_factory, "coinbase", TODAY)
    cik = Cik.parse(RECORDED["coinbase"])
    company = ResolvedCompany(cik=cik, issuer_name="Coinbase Global, Inc.", ref=CompanyRef(cik=cik))
    earlier = earlier_statements(record_of(repository_factory, "coinbase"), found)
    done, step = settle_step(RecordedDocuments(), company, found, NOT_NEEDED, (), earlier)
    result = route_result(
        echo_of(company), D(TODAY), done, NOT_NEEDED, NOT_NEEDED, (), settlement_view(step),
        NO_OTHERS,
    )  # fmt: skip
    dumped = result.model_dump(mode="json")
    assert dumped == COINBASE
    assert list(dumped) == list(COINBASE)  # the published order


def test_lucid_shows_its_header_evidence_and_the_lookup_that_read_it(
    repository_factory: RepositoryFactory,
) -> None:
    result = projected(repository_factory, "lucid")
    assert (result.route, result.stage) == (Pathway.DE_SPAC, "merger_completed")  # D81
    assert result.spac_evidence == SpacEvidenceView(
        cik="0001811210", sic="6770", as_of="cutoff", source="registration_header", filing=cite(S1)
    )
    assert result.ipo_header_lookup == IpoHeaderLookupView(
        status="read", filing=cite(S1), error=None
    )
    assert result.counterparty_lookup.status == "not_needed"


def test_lotus_shows_its_counterparty_and_the_lookup_that_named_it(
    repository_factory: RepositoryFactory,
) -> None:
    result = projected(repository_factory, "lotus")
    assert result.route == Pathway.DE_SPAC and result.counterparty is not None
    assert (result.counterparty.cik, result.counterparty.link) == ("0001841024", cite(T425))
    assert result.counterparty_lookup == CounterpartyLookupView(
        status="read", filing=cite(T425), named_cik="0001841024", error=None
    )
    assert result.ipo_header_lookup.status == "not_needed"


def leaves(value: object) -> list[object]:
    """Every value of a route model or a view in field order, a filing as its four parts and a
    CIK as its ten digits, so the route layer's answer and its view compare leaf by leaf."""
    if isinstance(value, CitedFiling):
        return [(value.cik.padded, value.accession_no.dashed, value.form_type, value.filed_date)]
    if isinstance(value, SecRecordCitationView):
        return [(value.cik, value.accession_no, value.form_type, value.filed_date)]
    if isinstance(value, Cik):
        return [value.padded]
    if isinstance(value, BaseModel):
        return [leaf for name in type(value).model_fields for leaf in leaves(getattr(value, name))]
    if isinstance(value, tuple):
        return [("items", len(value)), *(leaf for item in value for leaf in leaves(item))]
    return [value]


@pytest.mark.parametrize("stem", list(RECORDED))
def test_every_value_of_the_route_layer_s_answer_reaches_the_view(
    repository_factory: RepositoryFactory, stem: str
) -> None:
    found, ipo, party, step = settled_as_served(repository_factory, stem)
    history = history_of(repository_factory, stem, found)
    others = abandonments_view(history, AbandonmentStep())
    view = route_result(echo(stem), D(TODAY), found, ipo, party, (), settlement_view(step), others)
    # settled_by is shown once, as the settlement's quotes (ruling 4), so it is not a view field.
    fields = [name for name in RouteResult.model_fields if name not in ("cik", "settled_by")]
    assert [leaves(getattr(view, name)) for name in fields] == [
        leaves(getattr(found, name)) for name in fields
    ]
    assert leaves(view.other_registrations) == leaves(history.registrations)  # D96
    assert (view.other_registrations_omitted, view.abandonment_lookups) == (history.omitted, ())
    assert (view.evaluated_on, view.cutoff, view.company.cik) == (
        date(2026, 10, 31),
        found.cutoff,
        found.cik.padded,
    )


def test_a_shell_merger_s_successor_filing_reaches_the_view_cited() -> None:
    # A reporting company (its 10-K), its shell merger (an 8-K with 5.06) and an 8-K12G3 after it.
    shell = (
        row(1, "10-K", "2016-03-30"),
        row(2, "8-K", "2017-02-01", items="2.01,5.06,9.01"),
        row(3, "10-Q", "2017-05-15"),
        row(4, "8-K12G3", "2017-03-01"),
    )
    company = ResolvedCompany(cik=HAND, issuer_name="HAND-BUILT CO", ref=CompanyRef(cik=HAND))
    view = route_result(
        echo_of(company), D(TODAY), classify(hand(*shell), TODAY), NOT_NEEDED, NOT_NEEDED, (),
        NOT_SETTLED, NO_OTHERS,
    )  # fmt: skip
    assert view.route == Pathway.REVERSE_MERGER and view.shell is not None
    assert view.shell.successors == (
        SecRecordCitationView(
            cik="0001234567",
            field="filing",
            accession_no="0001234567-17-000004",
            form_type="8-K12G3",
            filed_date=date(2017, 3, 1),
            index_url="https://www.sec.gov/Archives/edgar/data/1234567/000123456717000004/",
        ),
    )
