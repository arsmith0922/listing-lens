from __future__ import annotations

from datetime import date
from typing import Final, NamedTuple

from listinglens.domain.company import CompanyRef, ResolvedCompany
from listinglens.domain.filing import FilingHeader
from listinglens.domain.issuer import IssuerRecord
from listinglens.domain.profile import CompanyProfile
from listinglens.domain.removal import RemovalReading
from listinglens.extraction.service import ExtractionService
from listinglens.flags.build import red_flags
from listinglens.ingestion.nasdaq_directory import NasdaqDirectoryRepository
from listinglens.ingestion.service import IngestionService
from listinglens.ingestion.throttle import Clock
from listinglens.issuer.build import build_issuer_structure
from listinglens.issuer.models import IssuerStructure
from listinglens.reader.form25 import read_form25
from listinglens.routes.classify import (
    CounterpartyRecord,
    classify_route,
    link_to_check,
    named_counterparty,
)
from listinglens.routes.models import CitedFiling, RouteResult
from listinglens.routes.removals import removal_to_check
from listinglens.routes.spac import ipo_header_to_check
from listinglens.standards.ruleset import Ruleset
from listinglens.tools.args import (
    CheckStandardsArgs,
    ClassifyPathwayArgs,
    CompanySelector,
    ExtractFinancialsArgs,
    GetIssuerStructureArgs,
    ListFilingsArgs,
    ListRedFlagsArgs,
    ResolveCompanyArgs,
    company_ref_of,
    form_matches,
    wanted_forms,
)
from listinglens.tools.check_flow import check_standards
from listinglens.tools.echo import echo_of, today_utc
from listinglens.tools.facts import load_snapshot
from listinglens.tools.models_basic import ListFilingsResult, ResolveCompanyResult
from listinglens.tools.models_check import CheckStandardsResult
from listinglens.tools.models_financials import ExtractFinancialsResult
from listinglens.tools.models_flags import ListRedFlagsResult
from listinglens.tools.models_route import ClassifyPathwayResult
from listinglens.tools.models_structure import GetIssuerStructureResult
from listinglens.tools.notices_step import notice_step
from listinglens.tools.project_financials import filing_view, fiscal_year_view, snapshot_views
from listinglens.tools.project_flags import flags_result
from listinglens.tools.project_route import (
    LOOKUP_FAILURES,
    NOT_NEEDED,
    Form25Lookup,
    Lookup,
    route_result,
)
from listinglens.tools.project_settle import settlement_view
from listinglens.tools.project_structure import structure_result
from listinglens.tools.settle_step import settle_step
from listinglens.tools.warnings_step import auditor_step, going_concern_step

FORM25_LIMIT: Final = 3  # Form 25 documents read in one call (D81)


class Removals(NamedTuple):
    """What the shared step found (D82): the IPO header and its lookup, the route as classified
    with the header and every reading, the readings and the Form 25 lookups."""

    header: FilingHeader | None
    ipo: Lookup
    result: RouteResult
    readings: list[RemovalReading]
    form25: list[Form25Lookup]


class ToolService:
    """The seven tools as plain methods (D46, D77, D80, D81, D82). Each takes a validated argument
    model and returns a result model; none takes a price or a date, and today comes from the
    injected clock in UTC. Nothing here recomputes what the engine measured."""

    def __init__(
        self,
        *,
        ingestion: IngestionService,
        extraction: ExtractionService,
        directory: NasdaqDirectoryRepository,
        ruleset: Ruleset,
        clock: Clock,
    ) -> None:
        self._ingestion = ingestion
        self._extraction = extraction
        self._directory = directory
        self._ruleset = ruleset
        self._clock = clock

    def _resolve(self, selector: CompanySelector) -> ResolvedCompany:
        return self._ingestion.resolve_company(company_ref_of(selector))

    def resolve_company(self, args: ResolveCompanyArgs) -> ResolveCompanyResult:
        company = self._resolve(args)
        profile = self._ingestion.company_profile(company)
        return ResolveCompanyResult(
            company=echo_of(company),
            evaluated_on=today_utc(self._clock),
            tickers=profile.tickers,
            exchanges=profile.exchanges,
            entity_type=profile.entity_type,
        )

    def list_filings(self, args: ListFilingsArgs) -> ListFilingsResult:
        company = self._resolve(args)
        wanted = wanted_forms(args.forms)
        matching = [
            ref
            for ref in self._ingestion.list_filings(company)
            if form_matches(ref.form_type, wanted)
        ]
        # Newest first; the sort is stable, so filings of one day keep the SEC's order.
        matching.sort(key=lambda ref: ref.filed_date, reverse=True)
        shown = matching[: args.limit]
        return ListFilingsResult(
            company=echo_of(company),
            evaluated_on=today_utc(self._clock),
            forms_filter=args.forms,
            returned=len(shown),
            total_matching=len(matching),
            omitted=len(matching) - len(shown),
            filings=tuple(filing_view(ref) for ref in shown),
        )

    def extract_financials(self, args: ExtractFinancialsArgs) -> ExtractFinancialsResult:
        company = self._resolve(args)
        snapshot, status = load_snapshot(self._extraction, company)
        figures, gaps = snapshot_views(snapshot)
        return ExtractFinancialsResult(
            company=echo_of(company),
            evaluated_on=today_utc(self._clock),
            facts_status=status,
            latest_fiscal_year=fiscal_year_view(snapshot.latest_fiscal_year),
            figures=figures,
            gaps=gaps,
        )

    def check_standards(self, args: CheckStandardsArgs) -> CheckStandardsResult:
        company = self._resolve(args)
        profile: CompanyProfile = self._ingestion.company_profile(company)
        return check_standards(
            args,
            company=company,
            profile=profile,
            extraction=self._extraction,
            directory=self._directory,
            ruleset=self._ruleset,
            today=today_utc(self._clock),
        )

    def get_issuer_structure(self, args: GetIssuerStructureArgs) -> GetIssuerStructureResult:
        """The issuer-structure facts as of today (D77): no tool takes a date."""
        company = self._resolve(args)
        today = today_utc(self._clock)
        facts = build_issuer_structure(self._ingestion.issuer_record(company), today)
        return structure_result(echo_of(company), today, facts)

    def classify_pathway(self, args: ClassifyPathwayArgs) -> ClassifyPathwayResult:
        """How the company entered, or is entering, the US public markets as of today (D80, D81),
        in this order: the shared step (the IPO header, then the Form 25s); then the SEC header of
        the 425 link_to_check names, asked of the result with every reading in place, and the
        record of the company it names, which never changes which Form 25 sets the stage. The two
        header lookups never both apply: the first needs an offering entry, the second a merger
        registration, and a reading never changes the entry. Last, the settle step reads the
        candidates' documents when it may (D86), and never changes the stage."""
        company = self._resolve(args)
        today = today_utc(self._clock)
        record = self._ingestion.issuer_record(company)
        facts = build_issuer_structure(record, today)
        found = self._removals(company, record, facts, today)
        result = found.result
        given, party = self._counterparty(company, link_to_check(result), today)
        if given is not None:
            result = classify_route(record, facts, today, given, found.header, found.readings)
        result, step = settle_step(self._ingestion, company, result, found.ipo, found.form25)
        return route_result(
            echo_of(company), today, result, found.ipo, party, found.form25, settlement_view(step)
        )

    def list_red_flags(self, args: ListRedFlagsArgs) -> ListRedFlagsResult:
        """The red flags in the company's own filings as of today (D82), from the record, its
        issuer facts, the Form 25 readings of the shared step, then the 6-K notice readings (D84)
        and the auditor-change and going-concern readings (D87). The counterparty is never asked
        for: it never changes which Form 25 is read."""
        company = self._resolve(args)
        today = today_utc(self._clock)
        record = self._ingestion.issuer_record(company)
        facts = build_issuer_structure(record, today)
        found = self._removals(company, record, facts, today)
        notices = notice_step(self._ingestion, company, record, today)
        auditor = auditor_step(self._ingestion, company, record, today)
        concern = going_concern_step(self._ingestion, company, record, today)
        readings = (found.readings, notices.readings(), auditor.readings(), concern.readings())
        flags = red_flags(record, facts, today, *readings)
        return flags_result(
            echo_of(company), today, flags, found.ipo, found.form25, notices, auditor, concern
        )

    def _removals(
        self, company: ResolvedCompany, record: IssuerRecord, facts: IssuerStructure, today: date
    ) -> Removals:
        """The step classify_pathway and list_red_flags share (D82), so both read the same Form
        25s: the IPO header ipo_header_to_check names, which can change the delisted stage
        through the absorbed-SPAC rule, then the Form 25s the delisted stage rests on."""
        header, ipo = self._ipo_header(company, ipo_header_to_check(record, facts, today))
        result, readings, form25 = self._form25s(company, record, facts, today, header)
        return Removals(header, ipo, result, readings, form25)

    def _form25s(
        self,
        company: ResolvedCompany,
        record: IssuerRecord,
        facts: IssuerStructure,
        today: date,
        header: FilingHeader | None,
    ) -> tuple[RouteResult, list[RemovalReading], list[Form25Lookup]]:
        """Each Form 25 removal_to_check names, read in filing order: a later one becomes the
        delisted stage only once the one before it reads as a class removal. At most three are
        fetched; a fourth is limit_reached and stays an end, as an unread Form 25 does."""
        readings: list[RemovalReading] = []
        lookups: list[Form25Lookup] = []
        result = classify_route(record, facts, today, ipo_header=header)
        while (
            named := removal_to_check(result, {done.filing.accession_no for done in lookups})
        ) is not None:
            if len(lookups) == FORM25_LIMIT:
                lookups.append(Form25Lookup(named, "limit_reached"))
                break
            lookup = self._form25(company, record, named)
            lookups.append(lookup)
            if lookup.reading is not None:
                readings.append(lookup.reading)
                result = classify_route(record, facts, today, ipo_header=header, readings=readings)
        return result, readings, lookups

    def _form25(
        self, company: ResolvedCompany, record: IssuerRecord, named: CitedFiling
    ) -> Form25Lookup:
        """One Form 25's primary document, by the name the record gives: no_document when it names
        none, unavailable on one of the seven caught failures (D80), and read otherwise."""
        listed = next(
            r.primary_document for r in record.filings if r.accession_no == named.accession_no
        )
        if listed is None:
            return Form25Lookup(named, "no_document")
        try:
            raw = self._ingestion.primary_document(company, named.accession_no, listed)
        except LOOKUP_FAILURES as error:
            return Form25Lookup(named, "unavailable", error=error)
        reading = read_form25(raw.content, raw.document_name, company.cik, named.accession_no)
        return Form25Lookup(named, "read", reading)

    def _ipo_header(
        self, company: ResolvedCompany, named: CitedFiling | None
    ) -> tuple[FilingHeader | None, Lookup]:
        if named is None:
            return None, NOT_NEEDED
        try:
            return self._ingestion.filing_header(company, named.accession_no), Lookup(named)
        except LOOKUP_FAILURES as error:
            return None, Lookup(named, error=error)

    def _counterparty(
        self, company: ResolvedCompany, link: CitedFiling | None, today: date
    ) -> tuple[CounterpartyRecord | None, Lookup]:
        """The 425's SEC header, and the record and facts at today of the company it names. A
        header that names no other company is read and gives no counterparty."""
        if link is None:
            return None, NOT_NEEDED
        try:
            header = self._ingestion.filing_header(company, link.accession_no)
        except LOOKUP_FAILURES as error:
            return None, Lookup(link, error=error)
        named = named_counterparty(header, company.cik)
        if named is None:
            return None, Lookup(link)
        try:
            theirs = self._ingestion.resolve_company(CompanyRef(cik=named))
            record = self._ingestion.issuer_record(theirs)
        except LOOKUP_FAILURES as error:
            return None, Lookup(link, named, error)
        facts = build_issuer_structure(record, today)
        return CounterpartyRecord(header, record, facts), Lookup(link, named)
