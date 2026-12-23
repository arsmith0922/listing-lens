from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final, Literal

# The closed vocabularies of the v2 facts (D88): copies of the Literals of the three tools that
# answer the memo's two new questions (get_issuer_structure, classify_pathway, list_red_flags),
# each pinned equal to its tool's own by a test (D45's precedent), so a new tool member fails that
# test until it is decided here. The memo reads the tools' results and never their layers.
FilesAs = Literal["foreign_issuer_forms", "domestic_forms", "no_deciding_filing"]
AsOf = Literal["record_as_served", "cutoff"]
Route = Literal["traditional_ipo", "spac_ipo", "de_spac", "reverse_merger", "direct_listing"]
Outcome = Literal["route", "candidates", "not_established"]
Reason = Literal["offering_forms_alike", "blank_check_before_listing", "merger_partner_unknown"]
Stage = Literal[
    "in_registration",
    "effective",
    "final_prospectus",
    "listed",
    "merger_pending",
    "merger_completed",
    "withdrawn",
    "abandoned",
    "delisted",
    "deregistered",
]
SettleStatus = Literal["not_needed", "no_calibrated_phrase", "withheld", "read"]
LookupFailure = Literal[
    "filing_not_found",
    "company_not_found",
    "malformed_payload",
    "upstream_error",
    "rate_limited",
    "response_too_large",
    "too_many_redirects",
]
SearchStatus = Literal["not_needed", "read", "unavailable"]
FlagKind = Literal[
    "listing_notice",
    "non_reliance",
    "bankruptcy",
    "missed_annual_report",
    "exchange_struck_class",
    "exchange_deficiency_notice",
    "exchange_delisting_step",
    "going_concern_doubt",
    "registration_abandoned",
    "late_filing_notice",
    "auditor_change",
    "reported_auditor_change",
    "obligation_triggered",
]
Severity = Literal["high", "medium"]
ContextKind = Literal[
    "officer_change",
    "amended_periodic_report",
    "comment_letter",
    "comment_response",
    "listing_notice_matched",
    "exchange_notice_matched",
    "regained_compliance",
    "going_concern_alleviated",
]
DeadlineStatus = Literal["computed", "no_annual_report", "forty_f_filer", "no_deciding_filing"]
Side = Literal["domestic_forms", "foreign_issuer_forms"]
StopKind = Literal["form_15", "record_silent"]
Detail = Literal["dismissed", "resigned", "not_stated", "auditor_report", "company"]
QuoteKind = Literal["text", "passage"]
# The calibrated phrases of the route layer (D86), in its order: the only phrases that settle a
# route, so the only ones a route fact may name. Ours, never a quote.
Phrase = Literal[
    "not being underwritten by any investment bank",
    "this is an initial public offering",
    "less the underwriting discount",
    "less the underwriting discounts and commissions",
    "firm commitment basis",
    "this is a firm commitment initial public offering",
]
# Memo-owned vocabularies: no tool Literal to pin them to.
Relation = Literal["same", "differ", "among_candidates", "not_among_candidates", "not_established"]
SettledBy = Literal["forms", "phrase"]
WindowMark = Literal["in", "before"]
SearchName = Literal["notice", "auditor", "going_concern"]
LookupTool = Literal["classify_pathway", "list_red_flags"]
LookupName = Literal["ipo_header", "counterparty", "form25", "settlement_document", "abandonment"]
# Why a lookup fact exists: one of the tools' failures, or a search past the limit of one call,
# which leaves the route's stage unknown as a failure does (D96).
LookupReason = Literal[LookupFailure, "limit_reached"]
# The flag kinds each search reads, so the kinds it did not look for when it failed (D84, D87).
SEARCH_KINDS: Final = MappingProxyType(
    {
        "notice": ("exchange_deficiency_notice", "exchange_delisting_step"),
        "auditor": ("reported_auditor_change",),
        "going_concern": ("going_concern_doubt",),
    }
)
# The flag layer's fixed severity of each kind (flags/models.py SEVERITY), copied because the memo
# never imports flags/, and held equal to it by a test. It decides a flag's severity and which
# kind counts are medium.
SEVERITY: Final[Mapping[FlagKind, Severity]] = MappingProxyType(
    {
        "listing_notice": "high",
        "non_reliance": "high",
        "bankruptcy": "high",
        "missed_annual_report": "high",
        "exchange_struck_class": "high",
        "exchange_deficiency_notice": "high",
        "exchange_delisting_step": "high",
        "going_concern_doubt": "high",
        "registration_abandoned": "high",
        "late_filing_notice": "medium",
        "auditor_change": "medium",
        "reported_auditor_change": "medium",
        "obligation_triggered": "medium",
    }
)
# The quote each quoted flag kind carries (tools/models_flags.py FLAG_QUOTES), copied and held
# equal by a test. No other kind of flag has a quote.
FLAG_QUOTES: Final[Mapping[FlagKind, QuoteKind]] = MappingProxyType(
    {
        "exchange_deficiency_notice": "text",
        "exchange_delisting_step": "text",
        "going_concern_doubt": "passage",
        "reported_auditor_change": "passage",
    }
)
