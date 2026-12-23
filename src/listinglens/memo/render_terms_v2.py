from __future__ import annotations

from typing import Final

from listinglens.memo.render_terms_flags import DEFINITIONS_FLAGS

# The definitions of the terms a v2 page can show (D88, ruling 20), approved by Austin word for
# word: each begins with its context, as D73's do. Those whose words are a tool's own are held equal
# to the tool's text by a test, and the rest against an independent copy. This module holds the
# company's filings, the route and the lookups. render_terms_flags holds the flags, the deadlines
# and the searches. v1's fields keep D73's definitions.
_OWN: Final[dict[tuple[str, str], str]] = {
    ("filer_forms.files_as", "foreign_issuer_forms"): (
        "Of how the company files: the latest deciding filing on or before the day of this "
        "memo is a 20-F, 40-F, 6-K or F-series registration form. This is how the company "
        "files, not a legal finding of its status."
    ),
    ("filer_forms.files_as", "domestic_forms"): (
        "Of how the company files: the latest deciding filing on or before the day of this "
        "memo is a 10-K, 10-Q, 8-K or S-series registration form. This is how the company "
        "files, not a legal finding of its status."
    ),
    ("filer_forms.files_as", "no_deciding_filing"): (
        "Of how the company files: the record holds no deciding filing on or before the day of "
        "this memo, so it does not show whether the company files as a domestic or a foreign "
        "issuer."
    ),
    ("route.outcome", "route"): (
        "Of the route's outcome: the filings name one route, or a phrase in them settled it."
    ),
    ("route.outcome", "candidates"): (
        "Of the route's outcome: the filings cannot tell two or more routes apart."
    ),
    ("route.outcome", "not_established"): (
        "Of the route's outcome: the record shows no entry to the public markets, so no route "
        "is established."
    ),
    ("route.reason", "offering_forms_alike"): (
        "Why the forms cannot settle the route: the company registered an offering that is not "
        "a SPAC's, and more than one route files the same forms for that."
    ),
    ("route.reason", "blank_check_before_listing"): (
        "Why the forms cannot settle the route: a blank-check company whose listing has not "
        "taken effect."
    ),
    ("route.reason", "merger_partner_unknown"): (
        "Why the forms cannot settle the route: a merger registration whose partner the SEC "
        "records read here do not show to be a listed blank-check company."
    ),
    ("route.settled_by", "forms"): (
        "How the route was settled: by the forms the company filed, with no phrase needed."
    ),
    ("route.settled_by", "phrase"): (
        "How the route was settled: the forms left two or more routes, and a fixed phrase, "
        "tested on recorded filings, was found in the main document of the company's own "
        "offering filing and named one of them."
    ),
    ("route.stage", "in_registration"): (
        "Of the furthest stage the route reached: the first public registration statement was "
        "filed."
    ),
    ("route.stage", "effective"): (
        "Of the furthest stage the route reached: the SEC declared the registration statement "
        "effective."
    ),
    ("route.stage", "final_prospectus"): (
        "Of the furthest stage the route reached: the final prospectus was filed."
    ),
    ("route.stage", "listed"): (
        "Of the furthest stage the route reached: the exchange listing took effect. It is not "
        "today's trading status: a stage once reached is kept."
    ),
    ("route.stage", "merger_pending"): (
        "Of the furthest stage the route reached: a merger was announced (the first Form 425 "
        "or merger proxy after the listing) or its registration took effect."
    ),
    ("route.stage", "merger_completed"): (
        "Of the furthest stage the route reached: the merger's 8-K was filed."
    ),
    ("route.stage", "withdrawn"): (
        "Of the furthest stage the route reached: the registration was withdrawn."
    ),
    ("route.stage", "abandoned"): (
        "Of the furthest stage the route reached: an SEC order declared the registration "
        "abandoned under Rule 479."
    ),
    ("route.stage", "delisted"): (
        "Of the furthest stage the route reached: a Form 25 or 25-NSE that is neither an "
        "exchange transfer nor a class removal was filed on or after the day the listing took "
        "effect: it removed common stock, ordinary shares or ADSs, or its class could not be "
        "read. It is not today's trading status: a stage once reached is kept."
    ),
    ("route.stage", "deregistered"): (
        "Of the furthest stage the route reached: a Form 15 or 15F was filed."
    ),
    ("route_question.relation", "same"): (
        "Of the route asked about: it is the route the filings show."
    ),
    ("route_question.relation", "differ"): (
        "Of the route asked about: the filings show another route, and the listing standards "
        "were checked for the route asked about."
    ),
    ("route_question.relation", "among_candidates"): (
        "Of the route asked about: it is one of the routes the filings cannot tell apart."
    ),
    ("route_question.relation", "not_among_candidates"): (
        "Of the route asked about: it is not one of the routes the filings cannot tell apart."
    ),
    ("route_question.relation", "not_established"): (
        "Of the route asked about: the filings establish no route to compare it with."
    ),
    ("lookup.lookup", "ipo_header"): (
        "Of a lookup that failed: the SEC header of the first registration statement of the "
        "company's route to market."
    ),
    ("lookup.lookup", "counterparty"): (
        "Of a lookup that failed: the SEC header of the company's first Form 425 and the "
        "record of the company it names, which can show a merger partner."
    ),
    ("lookup.lookup", "form25"): (
        "Of a lookup that failed: a Form 25, read for the classes it removed and the rule box "
        "it marks."
    ),
    ("lookup.lookup", "settlement_document"): (
        "Of a lookup that failed: the document list or the main document of a filing, read for a "
        "fixed phrase that can settle the route."
    ),
    ("lookup.lookup", "abandonment"): (
        "Of a lookup that failed: an EDGAR full-text search for an SEC order declaring a "
        "registration abandoned."
    ),
    ("lookup.error", "filing_not_found"): (
        "Why a lookup failed: the SEC did not serve the filing asked for."
    ),
    ("lookup.error", "company_not_found"): (
        "Why a lookup failed: the SEC did not serve the record of the company asked for."
    ),
    ("lookup.error", "malformed_payload"): (
        "Why a lookup failed: the SEC's answer could not be read."
    ),
    ("lookup.error", "upstream_error"): (
        "Why a lookup failed: the SEC's server answered with an error."
    ),
    ("lookup.error", "rate_limited"): (
        "Why a lookup failed: the SEC turned the request away because too many were sent."
    ),
    ("lookup.error", "response_too_large"): (
        "Why a lookup failed: the SEC's answer was larger than ListingLens reads."
    ),
    ("lookup.error", "too_many_redirects"): (
        "Why a lookup failed: the SEC passed the request on through too many redirects."
    ),
    ("lookup.error", "limit_reached"): (
        "Why a lookup failed: it was past the three searches one call makes, so it was not made."
    ),
}
DEFINITIONS_V2: Final[dict[tuple[str, str], str]] = {**_OWN, **DEFINITIONS_FLAGS}
