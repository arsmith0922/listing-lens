from __future__ import annotations

from typing import Final

from listinglens.domain.pathway import Pathway
from listinglens.routes.models import PhraseStatus, Reason, Role, SettlingPhrase

# The candidates of each reason, why form types cannot separate them, and the fixed phrases that
# settle them (D78), each with its status as calibrated on the recorded filings (D86): calibrated
# may settle, provisional is shown when found and never settles, and blocking marks a company the
# candidates do not cover, so nothing settles while it is found. Nothing in the route layer
# searches text for them: the matches arrive as Settlements.
ROUTES: Final[dict[Reason, tuple[Pathway, ...]]] = {
    "offering_forms_alike": (Pathway.TRADITIONAL_IPO, Pathway.DIRECT_LISTING),
    "blank_check_before_listing": (Pathway.SPAC_IPO, Pathway.TRADITIONAL_IPO),
    "merger_partner_unknown": (Pathway.DE_SPAC, Pathway.REVERSE_MERGER),
}
BECAUSE: Final[dict[Reason, str]] = {
    "offering_forms_alike": (
        "A traditional IPO and a direct listing file the same forms (a registration statement "
        "and its amendments, the exchange registration and its certification, the notice of "
        "effectiveness and a final prospectus), so form types cannot tell them apart."
    ),
    "blank_check_before_listing": (
        "A blank-check company's offering files the same forms as any other, and only one whose "
        "class lists on an exchange is a SPAC, so until that listing takes effect form types "
        "cannot tell them apart. No phrase settles it as a traditional IPO: the listing's taking "
        "effect settles it as a SPAC IPO."
    ),
    "merger_partner_unknown": (
        "A merger registration (Form S-4 or F-4) is filed for a merger with a SPAC and for other "
        "mergers alike, and the SEC records read here do not show that the merger partner was a "
        "listed blank-check company, so form types cannot tell them apart."
    ),
}
_OFFERING: Final[tuple[Role, ...]] = ("registration_statement", "final_prospectus")
_MERGER: Final[tuple[Role, ...]] = ("merger_registration", "merger_prospectus")


def _phrase(
    route: Pathway, phrase: str, roles: tuple[Role, ...], status: PhraseStatus
) -> SettlingPhrase:
    return SettlingPhrase(route=route, phrase=phrase, roles=roles, status=status)


PHRASES: Final[dict[Reason, tuple[SettlingPhrase, ...]]] = {
    "offering_forms_alike": (
        _phrase(
            Pathway.DIRECT_LISTING,
            "not being underwritten by any investment bank",
            _OFFERING,
            "calibrated",
        ),
        _phrase(Pathway.DIRECT_LISTING, "direct listing", _OFFERING, "provisional"),
        _phrase(
            Pathway.TRADITIONAL_IPO, "this is an initial public offering", _OFFERING, "calibrated"
        ),
        _phrase(Pathway.TRADITIONAL_IPO, "less the underwriting discount", _OFFERING, "calibrated"),
        _phrase(
            Pathway.TRADITIONAL_IPO,
            "less the underwriting discounts and commissions",
            _OFFERING,
            "calibrated",
        ),
        _phrase(Pathway.TRADITIONAL_IPO, "firm commitment basis", _OFFERING, "calibrated"),
        _phrase(  # Lafayette Energy's own words (D97)
            Pathway.TRADITIONAL_IPO,
            "this is a firm commitment initial public offering",
            _OFFERING,
            "calibrated",
        ),
        # A blank-check company's own offering is not these candidates' (D86).
        _phrase(Pathway.SPAC_IPO, "blank check company", _OFFERING, "blocking"),
    ),
    "blank_check_before_listing": (
        _phrase(Pathway.SPAC_IPO, "trust account", ("registration_statement",), "provisional"),
    ),
    "merger_partner_unknown": (
        _phrase(Pathway.DE_SPAC, "special purpose acquisition company", _MERGER, "provisional"),
        _phrase(Pathway.DE_SPAC, "trust account", _MERGER, "provisional"),
        _phrase(Pathway.REVERSE_MERGER, "reverse merger", _MERGER, "provisional"),
    ),
}
