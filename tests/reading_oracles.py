"""What the underwriting and Experts sections of the 13 whole prospectuses state (D98), read from
each document and written by hand before any code looked for it: every underwriter by the name the
document gives it, whether they must buy, the auditor and its location, each with the words that
state it. The words are the document's own, with every run of whitespace as one space. An
underwriter's words are its row in the table, but for AGM Group's, which has no table. The auditor
that is None and the location that is None are not stated in that section."""

from __future__ import annotations

from typing import Final, Literal, NamedTuple

AACG: Final = "aacg_0001145549-08-000165_h00839b4e424b4.htm"
AGMH: Final = "agmh_0001213900-18-002113_f424b4022018_agmgroup.htm"
AIXI: Final = "aixi_0001213900-23-019350_f424b40323_xiaoicorp.htm"
CNFINANCE_F1: Final = "cnfinance_0001193125-18-318460_d544187df1a.htm"
CNFINANCE: Final = "cnfinance_0001193125-18-320893_d544187d424b4.htm"
DDC_F1: Final = "ddc_0001213900-23-087762_ff12023a7_ddc.htm"
DDC: Final = "ddc_0001213900-23-088829_f424b41123_ddc.htm"
FITNESS: Final = "fitness_fanatics_0001493152-26-049736_formf-1a.htm"
GUITAR: Final = "guitar_group_0001185185-26-005604_guitarf1a1111726.htm"
HACKER: Final = "hacker_interstellar_0001213900-26-128116_ea0243202-22.htm"
JINGRUI: Final = "jingrui_wang_pu_0001104659-26-125497_tm2611036d2_f1a.htm"
LAFAYETTE: Final = "lafayette_energy_0001654954-25-003034_lafa_s1a.htm"
LUCKIN: Final = "luckin_0001047469-19-003174_a2238747z424b4.htm"

FIRM: Final = "firm_commitment"
BEST: Final = "best_efforts"
PRC: Final = "the People\u2019s Republic of China"


class Underwriter(NamedTuple):
    quote: str
    name: str


class Underwriting(NamedTuple):
    underwriters: tuple[Underwriter, ...]
    commitment_quote: str
    commitment: Literal["firm_commitment", "best_efforts"]


class Auditor(NamedTuple):
    quote: str
    name: str
    location_quote: str | None
    location: str | None  # the place as the words write it
    city: str | None  # what a right location holds


def _rows(*names: str) -> tuple[Underwriter, ...]:
    """Underwriters that each have a row of their own in the section's table."""
    return tuple(Underwriter(name, name) for name in names)


_CNFINANCE = Underwriting(
    _rows("Roth Capital Partners, LLC", "Shenwan Hongyuan Securities (H.K.) Limited"),
    "The underwriters are obligated to take and pay for all of the ADSs offered by this "
    "prospectus if any such ADSs are taken",
    FIRM,
)
_DDC_BUY = (
    "the underwriters will purchase all of the Class A Ordinary Shares if any of them are purchased"
)
_DDC_FIRST = (
    "CMB International Capital Limited",
    "The Benchmark Company, LLC",
    "Maxim Group LLC",
)
_DDC_LAST = (
    "Guotai Junan Securities (Hong Kong) Limited",
    "Eddid Securities and Futures Limited",
    "Eddid Securities USA Inc.",
    "Tiger Brokers (NZ) Limited",
)
DBA: Final = "Prime Executions, Inc. dba Freedom Capital Markets"  # the F-1/A's name for the fourth
FREEDOM: Final = "Freedom Capital Markets"  # and the 424B4's

UNDERWRITING: Final[dict[str, Underwriting]] = {
    AACG: Underwriting(
        _rows(
            "Merrill Lynch, Pierce, Fenner & Smith Incorporated",  # its row stands on two lines
            "Piper Jaffray & Co.",
            "Susquehanna Financial Group, LLLP",
        ),
        "The underwriters have agreed to purchase all of the ADSs sold under the underwriting "
        "agreement if any of these ADSs is purchased.",
        FIRM,
    ),
    AGMH: Underwriting(
        (
            Underwriter(
                "We have entered into an underwriting agreement with Network 1 Financial "
                "Securities, Inc.",
                "Network 1 Financial Securities, Inc.",
            ),
        ),
        "The Underwriter is required to use only its best efforts to sell the securities offered.",
        BEST,
    ),
    AIXI: Underwriting(
        _rows(
            "Prime Number Capital, LLC",
            "Guotai Junan Securities (Hong Kong) Limited",
            "SBI China Capital Financial Services Limited",
            "AC Sunshine Securities LLC",
        ),
        "The Underwriters have agreed to purchase from us, on a firm commitment basis",
        FIRM,
    ),
    CNFINANCE_F1: _CNFINANCE,
    CNFINANCE: _CNFINANCE,
    DDC_F1: Underwriting(_rows(*_DDC_FIRST, DBA, *_DDC_LAST), _DDC_BUY, FIRM),
    DDC: Underwriting(_rows(*_DDC_FIRST, FREEDOM, *_DDC_LAST), _DDC_BUY, FIRM),
    FITNESS: Underwriting(
        _rows("Craft Capital Management LLC"),
        "The underwriters are obligated to take and pay for all of the Ordinary Shares offered by "
        "this prospectus if any such shares are taken.",
        FIRM,
    ),
    GUITAR: Underwriting(
        _rows("Univest Securities, LLC"),
        "The underwriters are obligated to take and pay for all of the Ordinary Shares offered by "
        "this prospectus if any such Ordinary Shares are taken",
        FIRM,
    ),
    HACKER: Underwriting(
        _rows("Kingswood Capital Partners, LLC"),
        "The Representative is committed to purchase all the shares offered by this prospectus if "
        "it purchases any shares.",
        FIRM,
    ),
    JINGRUI: Underwriting(  # its second row holds only a placeholder, which is no name
        _rows("Eddid Securities USA Inc."),
        "each underwriter has severally agreed to purchase from us, on a firm commitment basis",
        FIRM,
    ),
    LAFAYETTE: Underwriting(
        _rows("ThinkEquity LLC"),
        "This offering is being conducted on a firm commitment basis.",
        FIRM,
    ),
    LUCKIN: Underwriting(
        _rows(
            "Credit Suisse Securities (USA) LLC",
            "Morgan Stanley & Co. LLC",
            "China International Capital Corporation Hong Kong Securities Limited",
            "Haitong International Securities Company Limited",
            "KeyBanc Capital Markets Inc.",
            "Needham & Company, LLC",
        ),
        "the underwriters are obligated to purchase all the ADSs in the offering if any are "
        "purchased",
        FIRM,
    ),
}

_OWN = "an independent registered public accounting firm"
_CNFINANCE_AUDITOR = Auditor(
    f"have been audited by KPMG Huazhen LLP (\u201cKPMG\u201d), {_OWN}",
    "KPMG Huazhen LLP",
    "The offices of KPMG is located at 21F, No. 6 Zhujiang Dong Road, Zhujiang Xincheng, Tianhe "
    "District, Guangzhou City, Guangdong Province, People\u2019s Republic of China.",
    "Guangzhou City, Guangdong Province",
    "Guangzhou",
)
_DDC_AUDITOR = Auditor(
    f"in reliance upon the report of KPMG Huazhen LLP, {_OWN}",
    "KPMG Huazhen LLP",
    "The registered business address of KPMG Huazhen LLP is 25th Floor, Tower II, Plaza 66, 1266 "
    "Nanjing West Road, Shanghai 200040, PRC.",
    "Shanghai 200040, PRC",
    "Shanghai",
)
AUDITORS: Final[dict[str, Auditor]] = {
    AACG: Auditor(
        f"in reliance on the report of KPMG, {_OWN}",
        "KPMG",
        "The offices of KPMG are located at 8/ F Prince\u2019s Building, 10 Chater Road, Central, "
        f"Hong Kong Special Administrative Region, {PRC}.",
        "Hong Kong Special Administrative Region",
        "Hong Kong",
    ),
    AGMH: Auditor(
        f"in reliance on the report of MaloneBailey, LLP, {_OWN}",
        "MaloneBailey, LLP",
        "The current address of MaloneBailey, LLP is 9801 Westheimer Rd, Houston, TX 77042.",
        "Houston, TX",
        "Houston",
    ),
    AIXI: Auditor(
        f"have been audited by Marcum Asia CPAs LLP, {_OWN}",
        "Marcum Asia CPAs LLP",
        None,
        None,
        None,
    ),
    CNFINANCE_F1: _CNFINANCE_AUDITOR,
    CNFINANCE: _CNFINANCE_AUDITOR,
    DDC_F1: _DDC_AUDITOR,
    DDC: _DDC_AUDITOR,
    FITNESS: Auditor(
        f"have been audited by ARK Pro CPA & Co, {_OWN}",
        "ARK Pro CPA & Co",
        "The office of ARK Pro CPA & Co is located at Unit 1602-3, 16th Floor, Stelux House, 698 "
        "Prince Edward Road East, San Po Kong, Kowloon, Hong Kong.",
        "Kowloon, Hong Kong",
        "Hong Kong",
    ),
    GUITAR: Auditor(
        f"in reliance on the report of AOGB CPA Limited, {_OWN}",
        "AOGB CPA Limited",
        "The business address of AOGB CPA Limited is Suite 2501-03, Tesbury Centre, 28 "
        "Queen\u2019s Road East, Admiralty, Hong Kong.",
        "Admiralty, Hong Kong",
        "Hong Kong",
    ),
    HACKER: Auditor(
        f"in reliance on the report of HTL International, LLC, {_OWN}",
        "HTL International, LLC",
        "The business address of HTL International, LLC is 12 Greenway Plaza Suite 1100, Houston, "
        "TX, the United States.",
        "Houston, TX, the United States",
        "Houston",
    ),
    JINGRUI: Auditor(
        f"in reliance on the report of Simon & Edward, LLP, {_OWN}",
        "Simon & Edward, LLP",
        "The office of Simon & Edward, LLP is located at 17506 Colima Road, Suite 101, Rowland "
        "Heights, CA 91748.",
        "Rowland Heights, CA",
        "Rowland Heights",
    ),
    LAFAYETTE: Auditor(  # no sentence of its own gives its address
        "have been audited by Bush & Associates CPA LLC, Henderson, Nevada independent registered "
        "public accounting firm",
        "Bush & Associates CPA LLC",
        "Bush & Associates CPA LLC, Henderson, Nevada independent registered public accounting "
        "firm",
        "Henderson, Nevada",
        "Henderson",
    ),
    LUCKIN: Auditor(
        "have been audited by Ernst & Young Hua Ming LLP, independent registered public accounting "
        "firm",
        "Ernst & Young Hua Ming LLP",
        "The registered business address of Ernst & Young Hua Ming LLP is located at Level 16, "
        "Ernst & Young Tower Oriental Plaza, No. 1 East Chang An Avenue, Dong Cheng District, "
        "Beijing, the People's Republic of China.",  # Luckin's document writes straight marks
        "Beijing, the People's Republic of China",
        "Beijing",
    ),
}
