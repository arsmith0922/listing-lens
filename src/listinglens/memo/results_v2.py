from __future__ import annotations

from typing import Final

from pydantic import BaseModel, model_validator

from listinglens.core.errors import DaysDiffer, ToolResultRejected
from listinglens.memo.results import FullCheckResult, ToolResults
from listinglens.tools.echo import TOOL_CONFIG, ResultBase
from listinglens.tools.models_basic import ListFilingsResult, ResolveCompanyResult
from listinglens.tools.models_financials import ExtractFinancialsResult
from listinglens.tools.models_flags import ListRedFlagsResult
from listinglens.tools.models_route import ClassifyPathwayResult
from listinglens.tools.models_structure import GetIssuerStructureResult

# The input of a memo-facts-v2 set (D88): the seven results of one run about one company, made on
# one day. Beside today's four-tool checks, every result is about the company resolve_company
# returned and carries its own tool's scope note, all seven were made on one day, the issuer
# structure answers as of that day, and the auditor note says what the memo's copy says. The
# route and flag results need no such check: their own models hold the cutoff, and the window's
# end, to their evaluated_on (D46). A run whose calls crossed midnight UTC is refused by
# DaysDiffer, which never echoes a date.
# The tools' auditor note (tools/warnings_text.py NOTE_TEXT), copied and held equal by a test:
# the reader is shown this text, so the memo pins what it shows.
AUDITOR_NOTE_TEXT: Final = (
    "The SEC's record shows the facts listed here: a business address in China or Hong Kong, or "
    "foreign-issuer forms with the filer category Non-accelerated filer, a category that covers "
    "smaller companies, newly public ones and companies with no public float. For such an issuer "
    "an auditor change can be a warning sign, worth reading closely for who ended the engagement "
    "and why. This note changes no severity, count or score."
)


class ToolResultsV2(BaseModel):
    """The seven results of one run about one company, on one day."""

    model_config = TOOL_CONFIG

    resolve: ResolveCompanyResult
    filings: ListFilingsResult
    financials: ExtractFinancialsResult
    check: FullCheckResult
    structure: GetIssuerStructureResult
    route: ClassifyPathwayResult
    flags: ListRedFlagsResult

    def named(self) -> list[tuple[str, ResultBase]]:
        return [
            ("resolve_company", self.resolve),
            ("list_filings", self.filings),
            ("extract_financials", self.financials),
            ("check_standards", self.check),
            ("get_issuer_structure", self.structure),
            ("classify_pathway", self.route),
            ("list_red_flags", self.flags),
        ]

    def four(self) -> ToolResults:
        """The four results of memo-facts-v1, with today's checks."""
        return ToolResults(
            resolve=self.resolve, filings=self.filings, financials=self.financials, check=self.check
        )

    @model_validator(mode="after")
    def _seven_results_of_one_company_on_one_day(self) -> ToolResultsV2:
        named = self.named()
        for tool, result in named:
            if result.scope_note != type(result).model_fields["scope_note"].default:
                raise ToolResultRejected(tool, "scope_note", "it is not its tool's scope note")
            if result.company.cik != self.resolve.company.cik:
                raise ToolResultRejected(tool, "company", "it is about another company")
        if len({result.evaluated_on for _, result in named}) != 1:
            raise DaysDiffer()
        if self.structure.cutoff != self.resolve.evaluated_on:
            raise ToolResultRejected(
                "get_issuer_structure", "cutoff", "it is not the day of the run"
            )
        note = self.flags.auditor_note
        if note is not None and note.text != AUDITOR_NOTE_TEXT:
            raise ToolResultRejected("list_red_flags", "auditor_note", "it is not the pinned note")
        self.four()
        return self
