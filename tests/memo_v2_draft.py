"""A hand-built v2 draft for AGM Group (D88, commit 4): the company on the recorded day (continued,
traditional_ipo, no tier, the memo command's own call), written by hand over its real v2 view so
that it passes the v2 checker and references every primary fact. Commit 6's command tests answer
with it until run 3's recordings replace it (ruling 22). Nothing here calls a model."""

from __future__ import annotations

from functools import cache

from listinglens.memo.build import build_fact_set_v2
from listinglens.memo.narrative import Claim, Section
from listinglens.memo.narrative_v2 import SECTIONS_V2, NarrativeV2
from listinglens.memo.view import WriterView, build_writer_view
from tests.memo_results_v2 import results_v2

NOTICE = "flag.exchange_deficiency_notice."
NOTICES = (
    NOTICE + "2026-10-13.0001185185-26-004716",
    NOTICE + "2026-05-26.0001185185-26-002113",
    NOTICE + "2025-03-19.0001213900-25-025133",
    NOTICE + "2024-07-19.0001213900-24-063028",
    NOTICE + "2024-05-24.0001213900-24-046674",
)
MISSED = (
    "flag.missed_annual_report.2026-05-29.0001213900-25-042324",
    "flag.missed_annual_report.2024-05-29.0001213900-23-085777",
)
STEPS = (
    "flag.exchange_delisting_step.2025-06-09.0001213900-25-052376",
    "flag.exchange_delisting_step.2025-04-04.0001213900-25-029052",
)
LATE = "count.flags.window.kind.late_filing_notice"
AUDITOR = "count.flags.window.kind.reported_auditor_change"
EQUITY = "find.nasdaq-5550b1-c-equity"
INCOME = "find.nasdaq-5550b3-c-net-income-latest"
LATEST = "filing.0001185185-26-005172"
CATEGORY = "issuer.filer_category.non-accelerated-filer"


@cache
def agmh_view() -> WriterView:
    return build_writer_view(build_fact_set_v2(results_v2("agmh")).facts)


def fact(text: str, *refs: str) -> Claim:
    return Claim(kind="fact", text=text, refs=tuple(refs), basis=())


def _on(*ids: str) -> str:
    """The dates of these flags, as placeholders: "{a:on}, {b:on} and {c:on}"."""
    dates = [f"{{{fact_id}:on}}" for fact_id in ids]
    return ", ".join(dates[:-1]) + " and " + dates[-1]


def _red_flags() -> list[Claim]:
    first, second = MISSED
    return [
        fact(
            "Warnings were looked for from {flags.window:first_day} to {flags.window:last_day}, "
            "and the window holds {count.flags.window.all:count} flags.",
            "flags.window",
            "count.flags.window.all",
        ),
        fact(f"Flags of the kind {{{NOTICES[0]}:flag}} were raised on {_on(*NOTICES)}.", *NOTICES),
        fact(
            f"Flags of the kind {{{first}:flag}} were raised on {{{first}:on}} for the period "
            f"{{{first}:period}} and on {{{second}:on}} for the period {{{second}:period}}, each "
            f"report filed later, on {{{first}:report_filed}} and {{{second}:report_filed}}.",
            *MISSED,
        ),
        fact(f"Flags of the kind {{{STEPS[0]}:flag}} were raised on {_on(*STEPS)}.", *STEPS),
        fact(
            f"The window also holds {{{LATE}:count}} flags of the kind {{{LATE}:flag}} and "
            f"{{{AUDITOR}:count}} of the kind {{{AUDITOR}:flag}}.",
            LATE,
            AUDITOR,
        ),
        fact(
            "Before the window, the record holds {count.flags.before.all:count} older flags.",
            "count.flags.before.all",
        ),
        Claim(
            kind="inference",
            text="A possible reading is that the exchange's notices and the late annual reports "
            "are connected.",
            refs=(NOTICES[0], first),
            basis=(LATE,),
        ),
        fact(
            "The filing deadlines were checked over {flags.deadlines:years_checked} years, with "
            "the status {flags.deadlines:status}.",
            "flags.deadlines",
        ),
        fact(
            "The search for exchange notices matched {search.notice:matched} filings and read "
            "{search.notice:read} of them.",
            "search.notice",
        ),
        fact(
            "The program's note on auditor changes covers {flags.auditor_note:covers} flags.",
            "flags.auditor_note",
        ),
    ]


def _findings() -> list[Claim]:
    return [
        fact(
            f"Under {{{EQUITY}:rule_section}}, equity of {{{EQUITY}:measured}} met the threshold "
            f"of {{{EQUITY}:threshold}}, with the state {{{EQUITY}:state}}.",
            EQUITY,
        ),
        fact(
            f"Under {{{INCOME}:rule_section}}, income from continuing operations of "
            f"{{{INCOME}:measured}} against a threshold of {{{INCOME}:threshold}} has the state "
            f"{{{INCOME}:state}}.",
            INCOME,
        ),
        fact(
            "No finding is breached, the count of breached findings being "
            "{count.tier.capital.findings_breached:count}.",
            "count.tier.capital.findings_breached",
        ),
    ]


def agmh_sections() -> dict[str, list[Claim]]:
    """The draft's claims by section, in reading order, for a test to change one."""
    return {
        "company": [
            fact(
                "The SEC's record gives the place of incorporation as "
                "{issuer.incorporation:place}.",
                "issuer.incorporation",
            ),
            fact(
                "Its business address is in {issuer.business_address:city}, "
                "{issuer.business_address:place}.",
                "issuer.business_address",
            ),
            fact(
                "It files {issuer.filer_forms:files_as}, going by its "
                "{issuer.filer_forms:form_type} filed on {issuer.filer_forms:filed}.",
                "issuer.filer_forms",
            ),
            fact(f"Its filer category is {{{CATEGORY}:category}}.", CATEGORY),
        ],
        "route": [
            fact(
                "The filings show the route {route:route}, settled by {route:settled_by}, and "
                "the company has been at the stage {route:stage} since {route:stage_on}.",
                "route",
            ),
            fact(
                "The route asked about is {route.question:asked}, and it is "
                "{route.question:relation} as the route the filings show.",
                "route.question",
            ),
        ],
        "red_flags": _red_flags(),
        "reported_financials": [
            fact(
                "The reported financials signal is {tier.capital.reported_financials:signal}.",
                "tier.capital.reported_financials",
            ),
            fact(
                "The figures behind the signal are as the company reported them and are not "
                "verified.",
                "tier.capital.financial_caveat",
            ),
        ],
        "findings": _findings(),
        "standards": [
            fact(
                "Standards that hold number {count.tier.capital.standards_true:count}, and those "
                "still unknown number {count.tier.capital.standards_unknown:count}.",
                "count.tier.capital.standards_true",
                "count.tier.capital.standards_unknown",
            )
        ],
        "not_measured": [
            fact(
                "Rules not measured number {count.tier.capital.rules_not_measured:count}, "
                "because inputs such as the market price were not supplied.",
                "count.tier.capital.rules_not_measured",
            )
        ],
        "exchange_status": [
            fact(
                "The exchange's own flag for {nasdaq.agmh:symbol} reads "
                "{nasdaq.agmh:financial_status}, with the status {nasdaq.agmh:status}.",
                "nasdaq.agmh",
            )
        ],
        "filings": [
            fact(
                "The record returned {count.filings.returned:count} recent filings, the latest "
                f"a {{{LATEST}:form_type}} filed on {{{LATEST}:filed}}.",
                "count.filings.returned",
                LATEST,
            )
        ],
        "verdict": [
            fact(
                "The verdict for the tier is {tier.capital.verdict:verdict}, because inputs the "
                "program needs are missing.",
                "tier.capital.verdict",
                "tier.capital.verdict_caveat",
            )
        ],
    }


def narrative_v2_of(sections: dict[str, list[Claim]]) -> NarrativeV2:
    return NarrativeV2.model_validate(
        {name: Section(claims=tuple(sections.get(name, []))) for name in SECTIONS_V2}
    )


def agmh_draft() -> NarrativeV2:
    return narrative_v2_of(agmh_sections())
