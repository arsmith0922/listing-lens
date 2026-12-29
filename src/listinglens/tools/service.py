from __future__ import annotations

from listinglens.domain.company import ResolvedCompany
from listinglens.domain.profile import CompanyProfile
from listinglens.extraction.service import ExtractionService
from listinglens.flags.build import red_flags
from listinglens.ingestion.nasdaq_directory import NasdaqDirectoryRepository
from listinglens.ingestion.service import IngestionService
from listinglens.ingestion.throttle import Clock
from listinglens.issuer.build import build_issuer_structure
from listinglens.routes.classify import classify_route, link_to_check
from listinglens.routes.history import other_registrations
from listinglens.routes.statements import earlier_statements
from listinglens.standards.ruleset import Ruleset
from listinglens.tools.abandonment_step import abandonment_step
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
from listinglens.tools.models_basic import (
    TICKER_NOTE,
    ListFilingsResult,
    ResolveCompanyResult,
    TickerNoteView,
)
from listinglens.tools.models_check import CheckStandardsResult
from listinglens.tools.models_financials import ExtractFinancialsResult
from listinglens.tools.models_flags import ListRedFlagsResult
from listinglens.tools.models_route import ClassifyPathwayResult
from listinglens.tools.models_structure import GetIssuerStructureResult
from listinglens.tools.notices_step import notice_step
from listinglens.tools.project_abandonment import abandonments_view
from listinglens.tools.project_financials import filing_view, fiscal_year_view, snapshot_views
from listinglens.tools.project_flags import flags_result
from listinglens.tools.project_route import route_result
from listinglens.tools.project_settle import settlement_view
from listinglens.tools.project_structure import structure_result
from listinglens.tools.route_steps import counterparty_lookup, removal_step
from listinglens.tools.settle_step import settle_step
from listinglens.tools.warnings_step import auditor_step, going_concern_step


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
            ticker_notes=tuple(
                TickerNoteView(ticker=ticker, note=TICKER_NOTE)
                for ticker in profile.without_exchange
            ),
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
        in this order: the abandonment searches (D96), whose findings every step below is given;
        the shared step (the IPO header, then the Form 25s); then the SEC header of
        the 425 link_to_check names, asked of the result with every reading in place, and the
        record of the company it names, which never changes which Form 25 sets the stage. The two
        header lookups never both apply: the first needs an offering entry, the second a merger
        registration, and a reading never changes the entry. Last, the settle step reads the
        candidates' documents when it may (D86), or for a latest statement with no prospectus an
        earlier one of the same entry (D97), and never changes the stage."""
        company = self._resolve(args)
        today = today_utc(self._clock)
        record = self._ingestion.issuer_record(company)
        facts = build_issuer_structure(record, today)
        searched = abandonment_step(self._ingestion, record, today)
        findings = searched.findings()
        found = removal_step(self._ingestion, company, record, facts, today, findings)
        result = found.result
        given, party = counterparty_lookup(self._ingestion, company, link_to_check(result), today)
        if given is not None:
            result = classify_route(
                record, facts, today, given, found.header, found.readings, findings
            )
        earlier = earlier_statements(record, result)
        result, step = settle_step(
            self._ingestion, company, result, found.ipo, found.form25, earlier
        )
        entry = None if result.registration is None else result.registration.file_number
        history = other_registrations(record, today, findings, entry)
        return route_result(
            echo_of(company),
            today,
            result,
            found.ipo,
            party,
            found.form25,
            settlement_view(step),
            abandonments_view(history, searched),
        )

    def list_red_flags(self, args: ListRedFlagsArgs) -> ListRedFlagsResult:
        """The red flags in the company's own filings as of today (D82), from the record, its
        issuer facts, what classify_pathway's abandonment searches find, made here too (D96), the
        Form 25 readings of the shared step, then the 6-K notice readings (D84) and the
        auditor-change and going-concern readings (D87). The counterparty is never asked for: it
        never changes which Form 25 is read."""
        company = self._resolve(args)
        today = today_utc(self._clock)
        record = self._ingestion.issuer_record(company)
        facts = build_issuer_structure(record, today)
        searched = abandonment_step(self._ingestion, record, today)
        findings = searched.findings()
        found = removal_step(self._ingestion, company, record, facts, today, findings)
        notices = notice_step(self._ingestion, company, record, today)
        auditor = auditor_step(self._ingestion, company, record, today)
        concern = going_concern_step(self._ingestion, company, record, today)
        readings = (found.readings, notices.readings(), auditor.readings(), concern.readings())
        flags = red_flags(record, facts, today, *readings, abandonments=findings)
        return flags_result(
            echo_of(company),
            today,
            flags,
            found.ipo,
            found.form25,
            notices,
            auditor,
            concern,
            searched,
        )
