"""The settling phrases and what they find at the start of the recorded main documents (D86),
written from the recorded bytes as D84's oracles were, never from the reader: the phrase table with
each status, the route ruled for each company, every match that counts in each of the 18 role
documents with the quote around it, and the uses past the trim that keep a phrase from settling.
Offsets count characters of the text under text rules version 1. The quotes are written with
escapes, so the file stays ASCII. routes/phrases.py holds the table, every phrase but the dropped
ones, with each status (D86's third commit)."""

from __future__ import annotations

from typing import Literal, NamedTuple

from listinglens.domain.pathway import Pathway
from listinglens.routes.models import Reason, Role

Status = Literal["calibrated", "provisional", "blocking", "dropped"]
IPO, DIRECT = Pathway.TRADITIONAL_IPO, Pathway.DIRECT_LISTING
OFFERING: Reason = "offering_forms_alike"
BLANK: Reason = "blank_check_before_listing"
MERGER: Reason = "merger_partner_unknown"
_OFFER: tuple[Role, ...] = ("registration_statement", "final_prospectus")
_MERGE: tuple[Role, ...] = ("merger_registration", "merger_prospectus")


class Phrase(NamedTuple):
    why: Reason
    route: Pathway
    phrase: str
    roles: tuple[Role, ...]
    status: Status


NOT_UNDERWRITTEN = "not being underwritten by any investment bank"
AN_IPO = "this is an initial public offering"
LESS_ONE = "less the underwriting discount"
LESS_BOTH = "less the underwriting discounts and commissions"
FIRM = "firm commitment basis"
FIRM_IPO = "this is a firm commitment initial public offering"  # its evidence: settling_evidence.py
TRUST = "trust account"
BLANK_CHECK = "blank check company"
TABLE = (
    Phrase(OFFERING, DIRECT, NOT_UNDERWRITTEN, _OFFER, "calibrated"),
    Phrase(OFFERING, DIRECT, "direct listing", _OFFER, "provisional"),
    Phrase(OFFERING, IPO, AN_IPO, _OFFER, "calibrated"),
    Phrase(OFFERING, IPO, LESS_ONE, _OFFER, "calibrated"),
    Phrase(OFFERING, IPO, LESS_BOTH, _OFFER, "calibrated"),
    Phrase(OFFERING, IPO, FIRM, _OFFER, "calibrated"),
    Phrase(OFFERING, IPO, FIRM_IPO, _OFFER, "calibrated"),
    # Blocking (D86 ruling 1): a blank-check company's own offering, which these candidates do
    # not cover. Counted in no offering document recorded, and on L Catterton's earlier cover.
    Phrase(OFFERING, Pathway.SPAC_IPO, BLANK_CHECK, _OFFER, "blocking"),
    Phrase(BLANK, Pathway.SPAC_IPO, TRUST, ("registration_statement",), "provisional"),
    Phrase(MERGER, Pathway.DE_SPAC, "special purpose acquisition company", _MERGE, "provisional"),
    Phrase(MERGER, Pathway.DE_SPAC, TRUST, _MERGE, "provisional"),
    Phrase(MERGER, Pathway.REVERSE_MERGER, "reverse merger", _MERGE, "provisional"),
)
# Tried and dropped: each is counted in a company it would settle wrongly. Never shown.
BEST_EFFORTS, IPO_PRICE = "best efforts", "initial public offering price"
REGISTERED = "registered shareholders"
DROPPED = (
    Phrase(OFFERING, IPO, BEST_EFFORTS, _OFFER, "dropped"),
    Phrase(OFFERING, IPO, IPO_PRICE, _OFFER, "dropped"),
    Phrase(OFFERING, DIRECT, REGISTERED, _OFFER, "dropped"),
    Phrase(OFFERING, IPO, "the underwriters", _OFFER, "dropped"),
)


class Ruled(NamedTuple):
    cik: int
    why: Reason
    route: Pathway | None  # None: its true route lies outside its candidate set (R1)
    settled_by: tuple[str, ...]  # the calibrated phrases that settle it, in the table's order


COMPANIES = {
    "aacg": Ruled(1420529, OFFERING, IPO, (LESS_ONE,)),
    "agmh": Ruled(1705402, OFFERING, IPO, (AN_IPO,)),
    "aixi": Ruled(1935172, OFFERING, IPO, (AN_IPO, LESS_BOTH, FIRM)),
    "luckin": Ruled(1767582, OFFERING, IPO, (AN_IPO, LESS_BOTH)),
    "trans_american": Ruled(1990446, OFFERING, None, ()),
    "coinbase": Ruled(1679788, OFFERING, DIRECT, (NOT_UNDERWRITTEN,)),
    "spotify": Ruled(1639920, OFFERING, DIRECT, (NOT_UNDERWRITTEN,)),
    "amplitude": Ruled(1866692, OFFERING, DIRECT, (NOT_UNDERWRITTEN,)),
    "lcaa": Ruled(1841024, BLANK, Pathway.SPAC_IPO, ()),
    "lotus": Ruled(1962746, MERGER, Pathway.DE_SPAC, ()),
}


class Match(NamedTuple):
    start: int  # where the phrase starts in the document's text
    written: str  # the phrase as the document writes it
    quoted: int  # where the quote starts
    quote: str


class Document(NamedTuple):
    stem: str
    filing: str
    name: str
    matches: tuple[Match, ...]


_ATA = (
    "The underwriters may also purchase up to an additional 731,101 ADSs from us at the public "
    "offering price, less the underwriting discount, within 30 days from the date of this "
    "prospectus to cover overallotments."
)
_AGM = (
    "This is an initial public offering of Class A Ordinary Shares of AGM Group Holdings Inc., a "
    "British Virgin Islands company."
)
_LUCKIN = (
    "This is an initial public offering of American depositary shares, or ADSs, representing Class "
    "A ordinary shares of Luckin Coffee Inc."
)
_THIS = "This is an initial public offering"


def _xiao_i_cover(shares: str) -> str:
    """The cover sentence of 412 characters, up to the last whole word within its first 300."""
    return (
        f"This is an initial public offering, or the \u201coffering,\u201d of {shares} American "
        "depositary shares, or ADSs (each, an \u201cADS\u201d, collectively, \u201cADSs\u201d), "
        "each represents one-third of an ordinary share, par value US$0.00005 per share, of "
        "Xiao-I Corporation, a holding company incorporated in the Cayman Islands"
    )


# The same sentence from the first whole word within its last 300 characters, to its end.
_XIAO_I_END = (
    "\u201cADS\u201d, collectively, \u201cADSs\u201d), each represents one-third of an ordinary "
    "share, par value US$0.00005 per share, of Xiao-I Corporation, a holding company incorporated "
    "in the Cayman Islands (\u201cXiao-I\u201d or the \u201cCompany\u201d) whose principal place "
    "of business is in Shanghai, China, on a firm commitment basis."
)


def _luckin_option(shares: str) -> str:
    return (
        f"The underwriters have a 30-day option to purchase up to an additional {shares} ADSs from "
        "us at the initial public offering price less the underwriting discounts and commissions."
    )


def _resale(start: int, holders: str) -> tuple[Match, ...]:
    """The cover sentence all three direct listings share, whose phrase is 80 characters in."""
    sentence = (
        f"Unlike an initial public offering, the resale by the {holders} is not being underwritten "
        "by any investment bank."
    )
    return (Match(start + 80, NOT_UNDERWRITTEN, start, sentence),)


_SHARE_IN = (
    "In such case, LCAA shareholders may only share in the assets of the Trust Account upon the "
    "liquidation of LCAA."
)
_PRO_RATA = (
    "in cash, equal to the pro rata portion of the amount on deposit in the Trust Account "
    "calculated as of two business days prior to the consummation of the Business Combination, "
    "including interest earned on the funds held in the Trust Account and not previously released "
    "to LCAA to pay income taxes."
)
_DEMAND = (
    "TO EXERCISE YOUR REDEMPTION RIGHTS, YOU MUST DEMAND IN WRITING THAT LCAA REDEEM YOUR LCAA "
    "PUBLIC SHARES FOR A PRO RATA PORTION OF THE FUNDS HELD IN THE TRUST ACCOUNT AND EITHER TENDER "
    "YOUR SHARE CERTIFICATES (IF ANY) TO CONTINENTAL STOCK TRANSFER & TRUST COMPANY, LCAA\u2019S "
    "TRANSFER AGENT OR DELIVER"
)


def _lotus(share: int, rata: int, demand: int) -> tuple[Match, ...]:
    return (
        Match(share + 68, "Trust Account", share, _SHARE_IN),
        Match(rata + 71, "Trust Account", rata, _PRO_RATA),
        Match(rata + 226, "Trust Account", rata, _PRO_RATA),
        Match(demand + 152, "TRUST ACCOUNT", demand, _DEMAND),
    )


DOCUMENTS = (
    Document("aacg", "0001145549-08-000147", "h00839a2fv1za.htm",
        (Match(5424, LESS_ONE, 5318, _ATA),)),
    Document("aacg", "0001145549-08-000165", "h00839b4e424b4.htm",
        (Match(992, LESS_ONE, 886, _ATA),)),
    Document("agmh", "0001213900-17-012457", "ff12017a7_agmgroup.htm",
        (Match(5290, _THIS, 5290, _AGM),)),
    Document("agmh", "0001213900-18-002113", "f424b4022018_agmgroup.htm",
        (Match(245, _THIS, 245, _AGM),)),
    Document("aixi", "0001213900-23-017726", "ff12023a2_xiaoicorp.htm", (
        Match(4628, _THIS, 4628, _xiao_i_cover("6,000,000")),
        Match(5018, FIRM, 4742, _XIAO_I_END))),
    Document("aixi", "0001213900-23-019350", "f424b40323_xiaoicorp.htm", (
        Match(211, _THIS, 211, _xiao_i_cover("5,700,000")),
        Match(601, FIRM, 325, _XIAO_I_END),
        Match(32417, FIRM, 32253,
            "The underwriters are selling 5,700,000 ADSs (or 6,555,000 ADSs if the underwriters "
            "exercise their option to purchase additional ADSs in full) in this Offering on a firm "
            "commitment basis."),
        Match(32614, LESS_BOTH, 32440,
            "Xiao-I has granted the underwriters an option to purchase up to an additional 855,000 "
            "ADSs within 45 days from the date this prospectus at the initial public offering "
            "price, less the underwriting discounts and commissions."))),
    Document("luckin", "0001047469-19-002872", "a2238583zf-1a.htm", (
        Match(5710, _THIS, 5710, _LUCKIN),
        Match(7133, LESS_BOTH, 7003, _luckin_option("4,500,000")))),
    Document("luckin", "0001047469-19-003174", "a2238747z424b4.htm", (
        Match(367, _THIS, 367, _LUCKIN),
        Match(1807, LESS_BOTH, 1677, _luckin_option("4,950,000")))),
    Document("trans_american", "0001683168-24-000829", "transamaqua_s1a4.htm", ()),
    Document("coinbase", "0001628280-21-005373", "coinbaseglobalincs-1a2.htm",
        _resale(5714, "registered stockholders")),
    Document("coinbase", "0001628280-21-006850", "coinbaseglobalinc424b.htm",
        _resale(496, "registered stockholders")),
    Document("spotify", "0001193125-18-092759", "d494294df1a.htm",
        _resale(3850, "Registered Shareholders")),
    Document("spotify", "0001193125-18-105231", "d494294d424b4.htm",
        _resale(360, "Registered Shareholders")),
    Document("amplitude", "0001193125-21-271522", "d143868ds1a.htm",
        _resale(5608, "Registered Stockholders")),
    Document("amplitude", "0001193125-21-284799", "d143868d424b4.htm",
        _resale(352, "Registered Stockholders")),
    Document("lcaa", "0001047469-21-000542", "a2243025zs-1a.htm", ()),
    Document("lotus", "0001104659-24-003338", "tm236957-32_f4a.htm", _lotus(40062, 40648, 47930)),
    Document("lotus", "0001104659-24-003691", "tm236957-40_424b3.htm", _lotus(35882, 36468, 43807)),
)  # fmt: skip


# L Catterton's earlier statement, read by no tool: its first use of the blocking phrase, at byte
# 24,486 of the recording, and the quote, the sentence's whole words within 300 characters.
PRIOR_BLOCKING = Match(
    5608,
    BLANK_CHECK,
    5569,
    "L Catterton Asia Acquisition Corp is a blank check company incorporated as a Cayman Islands "
    "exempted company for the purpose of effecting a merger, share exchange, asset acquisition, "
    "share purchase, reorganization or similar business combination with one or more businesses "
    "or entities, which we",
)


class Counter(NamedTuple):
    """A use of a dropped phrase in a company it would settle wrongly, past the trim, so the
    committed bytes no longer show it. Read from the run's recording of 1,000,000 bytes."""

    phrase: str
    stem: str
    filing: str
    position: int  # the phrase's first byte in the full document
    sentence: str
    full_sha256: str  # the full document's, as the manifest gives it


_EFFORTS = (
    "best efforts to file with the SEC the Registration Statement within 60 calendar days of the "
    "date of the Registration Rights Agreement;"
)
_ABSENCE = (
    "The absence of a predetermined initial public offering price could impact the range of buy "
    "and sell orders collected by Nasdaq"
)
_LACK = (
    "This lack of an initial public offering price could impact the range of buy and sell orders "
    "collected by the NYSE from various broker-dealers."
)
_ADS = "Holders of the ADSs do not have the same rights as our registered shareholders."
_RIGHTS = "The Registration Rights Agreement provides that"
_TRANS = "f619fda788fe4ddf08c9f988509082f0ba03e7ed6cf1bcffe80bfca93e5795bf"
COUNTERS = (
    Counter(BEST_EFFORTS, "trans_american", "0001683168-24-000829", 169192,
        f"{_RIGHTS} we shall (i) use our {_EFFORTS} and (ii) have the Registration Statement "
        "declared effective by the SEC within 60 calendar days after the date the Registration "
        "Statement is filed with the SEC, but in no event more than calendar 120 days after the "
        "Registration Statement is filed.", _TRANS),
    Counter(BEST_EFFORTS, "trans_american", "0001683168-24-000829", 995087,
        f"{_RIGHTS} the Company shall (i) use its {_EFFORTS}", _TRANS),
    Counter(IPO_PRICE, "coinbase", "0001628280-21-005373", 581710,
        f"{_ABSENCE} from various broker-dealers.",
        "bfe237ff5d17b90949def0ae91e87d02ef340aa58082f2e9b2408d2ec087f5d1"),
    Counter(IPO_PRICE, "coinbase", "0001628280-21-006850", 558026,
        f"{_ABSENCE} from various broker-dealers.",
        "5e496689e8631259087f6cbe404e85ceb7c8808bf1be56e6b23a44237a4ab0e9"),
    Counter(IPO_PRICE, "spotify", "0001193125-18-092759", 423530, _LACK,
        "dc7636727cd6f49b3ad4dce7a70431feb691bff5a5ece55c163c2c73922d0547"),
    Counter(IPO_PRICE, "spotify", "0001193125-18-105231", 410971, _LACK,
        "bc1b95567985ca4a3991a544fe9ad3bf76a8ed7a9c7f1db3e74a1748ec9a5f31"),
    Counter(IPO_PRICE, "amplitude", "0001193125-21-271522", 460062, _ABSENCE,
        "37b86f69ebab1c60fc16b26e9cfa3446cff5d77ee04a24c9f9954e0e356fa61e"),
    Counter(IPO_PRICE, "amplitude", "0001193125-21-284799", 437648, _ABSENCE,
        "7cf0eb2e022eb4defbc8ee1bbf3231fa58be823273ea408515360b856672349c"),
    Counter(REGISTERED, "luckin", "0001047469-19-002872", 605067, _ADS,
        "05105a6ae21be84f2605452e1096c5971767d2ea5d76f56715bc592f74277a41"),
    Counter(REGISTERED, "luckin", "0001047469-19-003174", 584952, _ADS,
        "c5d708381c92b88457dd7b30b2f6723e7485711cf5ae7c5b4128d8d546582e46"),
)  # fmt: skip
