"""Independent copies of the approved v2 term definitions 1 to 36 (D88, commit 5b) and 68 to 70
(D96, commit 5)."""

from __future__ import annotations

from typing import Final

# Typed fresh from the build instruction, never imported from src: each number's field key and
# member, then its text and its length in characters.
KEYS: Final[dict[int, tuple[str, str]]] = {
    1: ("filer_forms.files_as", "foreign_issuer_forms"),
    2: ("filer_forms.files_as", "domestic_forms"),
    3: ("filer_forms.files_as", "no_deciding_filing"),
    4: ("route.outcome", "route"),
    5: ("route.outcome", "candidates"),
    6: ("route.outcome", "not_established"),
    7: ("route.reason", "offering_forms_alike"),
    8: ("route.reason", "blank_check_before_listing"),
    9: ("route.reason", "merger_partner_unknown"),
    10: ("route.settled_by", "forms"),
    11: ("route.settled_by", "phrase"),
    12: ("route.stage", "in_registration"),
    13: ("route.stage", "effective"),
    14: ("route.stage", "final_prospectus"),
    15: ("route.stage", "listed"),
    16: ("route.stage", "merger_pending"),
    17: ("route.stage", "merger_completed"),
    18: ("route.stage", "withdrawn"),
    19: ("route.stage", "delisted"),
    20: ("route.stage", "deregistered"),
    21: ("route_question.relation", "same"),
    22: ("route_question.relation", "differ"),
    23: ("route_question.relation", "among_candidates"),
    24: ("route_question.relation", "not_among_candidates"),
    25: ("route_question.relation", "not_established"),
    26: ("lookup.lookup", "ipo_header"),
    27: ("lookup.lookup", "counterparty"),
    28: ("lookup.lookup", "form25"),
    29: ("lookup.lookup", "settlement_document"),
    30: ("lookup.error", "filing_not_found"),
    31: ("lookup.error", "company_not_found"),
    32: ("lookup.error", "malformed_payload"),
    33: ("lookup.error", "upstream_error"),
    34: ("lookup.error", "rate_limited"),
    35: ("lookup.error", "response_too_large"),
    36: ("lookup.error", "too_many_redirects"),
    68: ("route.stage", "abandoned"),
    69: ("lookup.lookup", "abandonment"),
    70: ("lookup.error", "limit_reached"),
}
TEXTS: Final[dict[int, str]] = {
    1: (
        "Of how the company files: the latest deciding filing on or before the day of this "
        "memo is a 20-F, 40-F, 6-K or F-series registration form. This is how the company "
        "files, not a legal finding of its status."
    ),
    2: (
        "Of how the company files: the latest deciding filing on or before the day of this "
        "memo is a 10-K, 10-Q, 8-K or S-series registration form. This is how the company "
        "files, not a legal finding of its status."
    ),
    3: (
        "Of how the company files: the record holds no deciding filing on or before the "
        "day of this memo, so it does not show whether the company files as a domestic or "
        "a foreign issuer."
    ),
    4: ("Of the route's outcome: the filings name one route, or a phrase in them settled it."),
    5: "Of the route's outcome: the filings cannot tell two or more routes apart.",
    6: (
        "Of the route's outcome: the record shows no entry to the public markets, so no "
        "route is established."
    ),
    7: (
        "Why the forms cannot settle the route: the company registered an offering that is "
        "not a SPAC's, and more than one route files the same forms for that."
    ),
    8: (
        "Why the forms cannot settle the route: a blank-check company whose listing has "
        "not taken effect."
    ),
    9: (
        "Why the forms cannot settle the route: a merger registration whose partner the "
        "SEC records read here do not show to be a listed blank-check company."
    ),
    10: "How the route was settled: by the forms the company filed, with no phrase needed.",
    11: (
        "How the route was settled: the forms left two or more routes, and a fixed phrase, "
        "tested on recorded filings, was found in the main document of the company's own "
        "offering filing and named one of them."
    ),
    12: (
        "Of the furthest stage the route reached: the first public registration statement "
        "was filed."
    ),
    13: (
        "Of the furthest stage the route reached: the SEC declared the registration "
        "statement effective."
    ),
    14: "Of the furthest stage the route reached: the final prospectus was filed.",
    15: (
        "Of the furthest stage the route reached: the exchange listing took effect. It is "
        "not today's trading status: a stage once reached is kept."
    ),
    16: (
        "Of the furthest stage the route reached: a merger was announced (the first Form "
        "425 or merger proxy after the listing) or its registration took effect."
    ),
    17: "Of the furthest stage the route reached: the merger's 8-K was filed.",
    18: "Of the furthest stage the route reached: the registration was withdrawn.",
    19: (
        "Of the furthest stage the route reached: a Form 25 or 25-NSE that is neither an "
        "exchange transfer nor a class removal was filed on or after the day the listing "
        "took effect: it removed common stock, ordinary shares or ADSs, or its class could "
        "not be read. It is not today's trading status: a stage once reached is kept."
    ),
    20: "Of the furthest stage the route reached: a Form 15 or 15F was filed.",
    21: "Of the route asked about: it is the route the filings show.",
    22: (
        "Of the route asked about: the filings show another route, and the listing "
        "standards were checked for the route asked about."
    ),
    23: "Of the route asked about: it is one of the routes the filings cannot tell apart.",
    24: ("Of the route asked about: it is not one of the routes the filings cannot tell apart."),
    25: "Of the route asked about: the filings establish no route to compare it with.",
    26: (
        "Of a lookup that failed: the SEC header of the first registration statement of "
        "the company's route to market."
    ),
    27: (
        "Of a lookup that failed: the SEC header of the company's first Form 425 and the "
        "record of the company it names, which can show a merger partner."
    ),
    28: (
        "Of a lookup that failed: a Form 25, read for the classes it removed and the rule "
        "box it marks."
    ),
    29: (
        "Of a lookup that failed: the document list or the main document of a filing, read for a "
        "fixed phrase that can settle the route."
    ),
    30: "Why a lookup failed: the SEC did not serve the filing asked for.",
    31: "Why a lookup failed: the SEC did not serve the record of the company asked for.",
    32: "Why a lookup failed: the SEC's answer could not be read.",
    33: "Why a lookup failed: the SEC's server answered with an error.",
    34: "Why a lookup failed: the SEC turned the request away because too many were sent.",
    35: "Why a lookup failed: the SEC's answer was larger than ListingLens reads.",
    36: "Why a lookup failed: the SEC passed the request on through too many redirects.",
    68: (
        "Of the furthest stage the route reached: an SEC order declared the registration "
        "abandoned under Rule 479."
    ),
    69: (
        "Of a lookup that failed: an EDGAR full-text search for an SEC order declaring a "
        "registration abandoned."
    ),
    70: "Why a lookup failed: it was past the three searches one call makes, so it was not made.",
}
LENGTHS: Final[dict[int, int]] = {
    1: 204,
    2: 204,
    3: 177,
    4: 83,
    5: 73,
    6: 100,
    7: 150,
    8: 96,
    9: 148,
    10: 81,
    11: 200,
    12: 91,
    13: 95,
    14: 72,
    15: 138,
    16: 151,
    17: 68,
    18: 72,
    19: 318,
    20: 68,
    21: 59,
    22: 123,
    23: 80,
    24: 84,
    25: 76,
    26: 109,
    27: 144,
    28: 94,
    29: 127,
    30: 64,
    31: 79,
    32: 56,
    33: 61,
    34: 80,
    35: 72,
    36: 78,
    68: 105,
    69: 103,
    70: 87,
}
# The definitions whose words after the context are a tool's own: the constant each sentence comes
# from, one name for every sentence when they share it. ADAPTED ones say the day of this memo
# where the tool says the cutoff.
REUSED: Final[dict[int, tuple[str, ...]]] = {
    1: ("models_structure.FILES_AS",),
    4: ("route_text.OUTCOME",),
    8: ("route_text.WHY",),
    9: ("route_text.WHY",),
    12: ("route_text.STAGE_NAME",),
    14: ("route_text.STAGE_NAME",),
    15: ("route_text.STAGE_NAME", "route_text.STAGE"),
    16: ("route_text.STAGE_NAME",),
    17: ("route_text.STAGE_NAME",),
    18: ("route_text.STAGE_NAME",),
    19: ("route_text.STAGE_NAME", "route_text.STAGE"),
    20: ("route_text.STAGE_NAME",),
    68: ("route_text.STAGE_NAME",),
}
ADAPTED: Final = frozenset({1})
