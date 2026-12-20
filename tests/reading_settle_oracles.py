"""What the settle step finds in the seven reading windows (D95), written by hand from the recorded
bytes as D86's were, never from the reader: every match that counts in each window, with where it
starts in the text under text rules version 1, the phrase as written, and its quote. It also
gives classify_pathway's answer for each company on its day. The line given is the window's own. The
quotes are written with escapes, so the file stays ASCII."""

from __future__ import annotations

from typing import Final

from tests.settle_step_oracles import IPO, Answer, Shown
from tests.settling_oracles import AN_IPO, FIRM, LESS_BOTH, LESS_ONE, Document, Match

_THIS = "This is an initial public offering"
_CNF_COVER = (
    "This is an initial public offering of American depositary shares, or ADSs, representing "
    "ordinary shares of CNFinance Holdings Limited."
)
_CNF_OPTION = (
    "The underwriters have a 30-day option to purchase up to an additional 975,000 ADSs from us "
    "at the initial public offering price less the underwriting discount."
)
_CONDUCTED = "This offering is being conducted on a firm commitment basis."


def _ddc_offer(shares: str) -> str:
    return (
        f"We are offering {shares} of our Class A Ordinary Shares, par value $0.016 per share, on "
        "a firm commitment basis."
    )


# The over-allotment sentence of 410 characters, from the first whole word in its last 300.
_DDC_OPTION = (
    "to purchase up to 15% of the total number of our Class A Ordinary Shares to be offered by us "
    "pursuant to this offering (excluding shares subject to this option), solely for the purpose "
    "of covering over-allotments, at the initial public offering price less the underwriting "
    "discounts and commissions."
)
# The cover sentence of 375 characters, up to the last whole word in its first 300.
_GUITAR_COVER = (
    "This is an initial public offering (this \u201cOffering\u201d) of our ordinary shares, par "
    "value US$0.0001 per share (\u201cOrdinary Shares\u201d or \u201cShares\u201d) of Guitar Group "
    "Limited, an exempted company with limited liability incorporated under the laws of the "
    "Cayman Islands (\u201cGuitar Cayman,\u201d \u201cour Company,\u201d or the"
)
_GUITAR_SELLING = (
    "The underwriters are selling [\u25cf] Ordinary Shares (or [\u25cf] Ordinary Shares if the "
    "underwriters exercise their over-allotment option in full) in this Offering on a firm "
    "commitment basis."
)
# The cover sentence of 318 characters, up to the last whole word in its first 300.
_HACKER_COVER = (
    "This is an initial public offering (the \u201cOffering\u201d or the \u201cIPO\u201d) of "
    "ordinary shares of par value of US$0.0001 each (\u201cOrdinary Shares\u201d) of Hacker "
    "Interstellar Inc., an exempted company with limited liability incorporated under the laws "
    "of the Cayman Islands (\u201cwe,\u201d \u201cus,\u201d \u201cour,\u201d \u201cHacker "
    "Interstellar,\u201d"
)
_HACKER_OFFER = "We are offering on a firm commitment basis, 3,900,000 of our Ordinary Shares."
_JWP_COVER = (
    "This is an initial public offering on a firm commitment basis of our class A ordinary "
    "shares, par value $0.0005 per share (\u201cClass A Ordinary Shares\u201d)."
)

DOCUMENTS: Final = (
    # F-1/A No. 5: lines 212 and 282.
    Document(
        "cnfinance",
        "0001193125-18-318460",
        "d544187df1a.htm",
        (Match(5808, _THIS, 5808, _CNF_COVER), Match(7198, LESS_ONE, 7070, _CNF_OPTION)),
    ),
    # 424B4: lines 24 and 97.
    Document(
        "cnfinance",
        "0001193125-18-320893",
        "d544187d424b4.htm",
        (Match(230, _THIS, 230, _CNF_COVER), Match(1660, LESS_ONE, 1532, _CNF_OPTION)),
    ),
    # F-1/A No. 7: line 121, and two at line 221. Its "This is the initial public offering" is
    # not the phrase.
    Document(
        "ddc",
        "0001213900-23-087762",
        "ff12023a7_ddc.htm",
        (
            Match(4661, FIRM, 4570, _ddc_offer("4,250,000")),
            Match(25759, FIRM, 25721, _CONDUCTED),
            Match(26243, LESS_BOTH, 25992, _DDC_OPTION),
        ),
    ),
    # 424B4: line 28, and two at line 127.
    Document(
        "ddc",
        "0001213900-23-088829",
        "f424b41123_ddc.htm",
        (
            Match(354, FIRM, 263, _ddc_offer("3,900,000")),
            Match(21349, FIRM, 21311, _CONDUCTED),
            Match(21833, LESS_BOTH, 21582, _DDC_OPTION),
        ),
    ),
    # F-1/A of 2026-11-25: lines 291 and 919. Line 295's "firm-commitment basis" is hyphenated.
    Document(
        "guitar_group",
        "0001185185-26-005604",
        "guitarf1a1111726.htm",
        (Match(4068, _THIS, 4068, _GUITAR_COVER), Match(47508, FIRM, 47347, _GUITAR_SELLING)),
    ),
    # F-1/A of 2026-12-10: both at line 127. Line 295's "less the underwriting discounts,
    # commissions and ..." is neither less-the-underwriting phrase.
    Document(
        "hacker_interstellar",
        "0001213900-26-128116",
        "ea0243202-22.htm",
        (Match(4400, _THIS, 4400, _HACKER_COVER), Match(4740, FIRM, 4719, _HACKER_OFFER)),
    ),
    # F-1/A of 2026-11-12: two in one sentence at lines 385 and 386, one at line 803. Line 390's
    # quoted "firm commitment" basis is not the phrase.
    Document(
        "jingrui_wang_pu",
        "0001104659-26-125497",
        "tm2611036d2_f1a.htm",
        (
            Match(7815, _THIS, 7815, _JWP_COVER),
            Match(7855, FIRM, 7815, _JWP_COVER),
            Match(41713, FIRM, 41675, _CONDUCTED),
        ),
    ),
)


def _read(stage: str, *documents: tuple[str, str, int, int]) -> Answer:
    """Every document read, the one route found in each, so it settles."""
    shown = tuple(Shown(f, IPO, phrase, uses, quoted) for f, phrase, uses, quoted in documents)
    return Answer("route", IPO, stage, "read", shown)


ANSWERS: Final = {
    "cnfinance": _read(
        "listed",
        ("0001193125-18-318460", AN_IPO, 2, 5808),
        ("0001193125-18-320893", AN_IPO, 2, 230),
    ),
    "ddc": _read(
        "listed", ("0001213900-23-087762", FIRM, 3, 4570), ("0001213900-23-088829", FIRM, 3, 263)
    ),
    "hacker_interstellar": _read("in_registration", ("0001213900-26-128116", AN_IPO, 2, 4400)),
    "jingrui_wang_pu": _read("in_registration", ("0001104659-26-125497", AN_IPO, 3, 7815)),
    "guitar_group": _read("in_registration", ("0001185185-26-005604", AN_IPO, 2, 4068)),
}
