"""The sections of the 13 whole prospectuses (D97), read from each file's own bytes and copied by
hand before the reader was run on it: how many entries the contents have, the first and the last
with the byte each points to, each kind in the document's order with the length of its text in
characters and its first words, and the kinds its contents do not list. The words are the section's
own, with every run of whitespace as one space: its heading, where it opens with one, then at least
five words. Lengths count characters of the text under text rules version 1."""

from __future__ import annotations

from typing import Final, NamedTuple

MDA: Final = (
    "MANAGEMENT\u2019S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS"
)
MDA_STRAIGHT: Final = MDA.replace("\u2019", "'")
HISTORY: Final = "CORPORATE HISTORY AND STRUCTURE"
HOLDERS: Final = "PRINCIPAL SHAREHOLDERS The following table sets forth"
INDEX: Final = "INDEX TO CONSOLIDATED FINANCIAL STATEMENTS"
FIRM: Final = "Report of Independent Registered Public Accounting Firm"
Held = dict[str, tuple[int, str]]


class Statement(NamedTuple):
    entries: int
    first: tuple[str, int]
    last: tuple[str, int]
    held: Held  # the cover and each kind the contents list: its length and its first words
    missing: tuple[str, ...] = ()


def _held(**kinds: tuple[int, str]) -> Held:
    return kinds


def _same_words(held: Held, cover: tuple[int, str], *sizes: int) -> Held:
    """A final prospectus whose sections open as its statement's do, but for the cover."""
    kinds = [(kind, words) for kind, (_, words) in held.items() if kind != "cover"]
    rest = {kind: (size, words) for (kind, words), size in zip(kinds, sizes, strict=True)}
    return {"cover": cover, **rest}


_CNFINANCE = _held(
    cover=(10_879, "F-1/A 1 d544187df1a.htm AMENDMENT NO. 5 TO FORM F-1"),
    summary=(23_931, "PROSPECTUS SUMMARY The following summary is qualified in its"),
    offering=(4_460, "THE OFFERING Offering price We currently estimate that the initial"),
    risk_factors=(196_384, "RISK FACTORS You should consider carefully all of the"),
    corporate_structure=(3_228, f"{HISTORY} Corporate History We started our operations in"),
    management_discussion=(114_915, f"{MDA} You should read the following discussion"),
    principal_shareholders=(11_275, f"{HOLDERS} information concerning the beneficial"),
    underwriting=(37_862, "UNDERWRITING We and the underwriters named below have entered"),
    experts=(1_052, "EXPERTS The consolidated financial statements of CNFinance Holdings"),
    financial_statements=(204_962, f"Index to Consolidated Financial Statements Page {INDEX}"),
)
_DDC = _held(
    cover=(33_806, "F-1/A 1 ff12023a7_ddc.htm REGISTRATION STATEMENT As filed with"),
    summary=(138_980, "PUBLIC OFFERING PROSPECTUS SUMMARY The following summary highlights"),
    risk_factors=(258_413, "RISK FACTORS An investment in our Class A Ordinary Shares"),
    corporate_structure=(12_528, f"{HISTORY} Our History DDC Enterprise Limited is a Cayman"),
    management_discussion=(111_605, f"{MDA} The following discussion and analysis of"),
    principal_shareholders=(11_393, "PRINCIPAL SHAREHOLDERS The following tables set forth"),
    underwriting=(53_688, "UNDERWRITING Subject to the terms and conditions set forth"),
    experts=(1_257, "EXPERTS The consolidated financial statements of DDC Enterprise"),
    financial_statements=(
        446_924,
        "DDC Enterprise Limited Index to the Consolidated Financial Statements CONTENTS PAGE(S)",
    ),
)
STATEMENTS: Final[dict[str, Statement]] = {
    "aacg_0001145549-08-000165_h00839b4e424b4.htm": Statement(
        29,
        ("Summary", 27_276),
        ("Index to Consolidated Financial Statements", 1_594_052),
        _held(
            cover=(5_782, "424B4 1 h00839b4e424b4.htm ATA INC. ATA Inc. Table of Contents"),
            summary=(26_955, "SUMMARY This summary highlights selected information contained"),
            risk_factors=(124_655, "RISK FACTORS An investment in our ADSs involves significant"),
            corporate_structure=(
                6_758,
                "OUR CORPORATE STRUCTURE Corporate History Our predecessor company, American",
            ),
            management_discussion=(152_196, f"{MDA} You should read the following discussion"),
            principal_shareholders=(17_229, f"{HOLDERS} information with respect to"),
            underwriting=(28_022, "UNDERWRITING We intend to offer the ADSs through the"),
            experts=(498, "EXPERTS Our consolidated financial statements as of March 31, 2006"),
            financial_statements=(144_439, f"{INDEX} TABLE OF CONTENTS Page {FIRM} F-2"),
        ),
        ("offering",),
    ),
    "agmh_0001213900-18-002113_f424b4022018_agmgroup.htm": Statement(
        28,
        ("Prospectus Summary", 35_809),
        ("Financial Statements", 1_302_389),
        _held(
            cover=(9_494, "424B4 1 f424b4022018_agmgroup.htm PROSPECTUS SUPPLEMENT Filed Pursuant"),
            summary=(41_472, "Prospectus Summary This summary highlights information contained in"),
            risk_factors=(97_322, "Risk Factors Before you decide to purchase our Class A"),
            management_discussion=(
                36_221,
                "Management\u2019s Discussion and Analysis of Financial Condition and Results of "
                "Operations The following discussion and analysis of our financial condition",
            ),
            principal_shareholders=(6_345, "Principal Shareholders The following table sets forth"),
            underwriting=(34_941, "Underwriting We have entered into an underwriting agreement"),
            experts=(436, "Experts The consolidated financial statements for the years ended"),
            financial_statements=(
                68_797,
                "Financial Statements AGM GROUP HOLDINGS INC. TABLE OF CONTENTS CONSOLIDATED",
            ),
        ),
        ("offering", "corporate_structure"),
    ),
    "aixi_0001213900-23-019350_f424b40323_xiaoicorp.htm": Statement(
        30,
        ("PROSPECTUS SUMMARY", 184_427),
        (INDEX, 7_130_676),
        _held(
            cover=(41_928, "424B4 1 f424b40323_xiaoicorp.htm PROSPECTUS Filed Pursuant to Rule"),
            summary=(107_859, "PROSPECTUS SUMMARY This summary highlights information contained"),
            offering=(8_007, "THE OFFERING The following assumes that the underwriters will not"),
            risk_factors=(232_317, "RISK FACTORS You should carefully consider the risks and"),
            corporate_structure=(3_215, f"{HISTORY} In the following discussion of corporate"),
            management_discussion=(63_578, f"{MDA} In the following management\u2019s discussion"),
            principal_shareholders=(
                10_316,
                "PRINCIPAL SHAREHOLDERS In the following discussion of the principal",
            ),
            underwriting=(36_955, "UNDERWRITING In the following discussion of enforceability of"),
            experts=(478, "EXPERTS The consolidated financial statements as of December 31, 2020"),
            financial_statements=(172_303, f"XIAO-I CORPORATION {INDEX} CONTENTS PAGE(S)"),
        ),
    ),
    "cnfinance_0001193125-18-318460_d544187df1a.htm": Statement(
        33,
        ("Prospectus Summary", 52_833),
        ("Index to Consolidated Financial Statements", 2_199_659),
        _CNFINANCE,
    ),
    "cnfinance_0001193125-18-320893_d544187d424b4.htm": Statement(
        33,
        ("Prospectus Summary", 29_827),
        ("Index to Consolidated Financial Statements", 2_171_315),
        _same_words(
            _CNFINANCE,
            (5_170, "424B4 1 d544187d424b4.htm 424(B)(4) 424(B)(4) Table of Contents Filed"),
            *(23_931, 4_330, 196_383, 3_228, 114_943, 11_275, 37_893, 1_052, 194_608),
        ),
    ),
    "ddc_0001213900-23-087762_ff12023a7_ddc.htm": Statement(
        27,
        ("Prospectus Summary", 198_404),
        ("Index to Consolidated Financial Statements", 7_914_882),
        _DDC,
        ("offering",),
    ),
    "ddc_0001213900-23-088829_f424b41123_ddc.htm": Statement(
        27,
        ("Prospectus Summary", 163_056),
        ("Index to Consolidated Financial Statements", 7_870_773),
        _same_words(
            _DDC,
            (29_578, "424B4 1 f424b41123_ddc.htm PROSPECTUS PROSPECTUS Filed Pursuant to"),
            *(138_954, 258_413, 12_528, 111_608, 11_393, 53_588, 1_257, 427_077),
        ),
        ("offering",),
    ),
    "fitness_fanatics_0001493152-26-049736_formf-1a.htm": Statement(
        28,
        ("ABOUT THIS PROSPECTUS", 99_710),
        ("INDEX TO CONSOLIDATED AND COMBINED FINANCIAL STATEMENTS", 2_094_210),
        _held(
            cover=(37_343, "F-1/A 1 formf-1a.htm F-1/A As filed with the U.S."),
            summary=(57_996, "PROSPECTUS SUMMARY This summary highlights information contained"),
            risk_factors=(123_590, "RISK FACTORS Investing in our Ordinary Shares is highly"),
            management_discussion=(69_290, f"{MDA} The following discussion and analysis of its"),
            corporate_structure=(
                11_341,
                "HISTORY AND CORPORATE STRUCTURE Corporate Structure Our Company was incorporated",
            ),
            principal_shareholders=(3_882, "PRINCIPAL SHAREHOLDER The following table sets forth"),
            underwriting=(18_684, "UNDERWRITING Craft Capital Management LLC (\u201cCraft\u201d"),
            experts=(723, "EXPERTS The consolidated and combined financial statements as of"),
            financial_statements=(
                227_996,
                "INDEX TO CONSOLIDATED AND COMBINED FINANCIAL STATEMENTS Page Unaudited Condensed "
                "Consolidated and Combined Balance Sheets",
            ),
        ),
        ("offering",),
    ),
    "guitar_group_0001185185-26-005604_guitarf1a1111726.htm": Statement(
        26,
        ("PROSPECTUS SUMMARY", 135_614),
        ("INDEX TO THE CONSOLIDATED FINANCIAL STATEMENTS", 1_552_477),
        _held(
            cover=(58_863, "F-1/A 1 guitarf1a1111726.htm FORM F-1/A As filed with the"),
            summary=(58_980, "PROSPECTUS SUMMARY The following summary is qualified in its"),
            offering=(4_408, "THE OFFERING Securities offered by us [\u25cf] Ordinary Shares,"),
            risk_factors=(200_606, "RISK FACTORS An investment in our Shares involves a"),
            corporate_structure=(
                4_975,
                "OUR HISTORY AND STRUCTURE Our Company, Guitar Cayman, was incorporated",
            ),
            management_discussion=(78_836, f"{MDA} The following discussion and analysis of our"),
            principal_shareholders=(5_445, f"{HOLDERS} information regarding the beneficial"),
            underwriting=(19_186, "UNDERWRITING We expect to enter into an underwriting"),
            experts=(449, "EXPERTS The consolidated financial statements as of and for"),
            financial_statements=(
                160_763,
                "GUITAR GROUP LIMITED INDEX TO THE CONSOLIDATED FINANCIAL STATEMENTS Page",
            ),
        ),
    ),
    "hacker_interstellar_0001213900-26-128116_ea0243202-22.htm": Statement(
        26,
        ("PROSPECTUS SUMMARY", 184_814),
        ("INDEX TO FINANCIAL STATEMENTS", 3_026_273),
        _held(
            cover=(34_076, "F-1/A 1 ea0243202-22.htm REGISTRATION STATEMENT As filed with the"),
            summary=(40_277, "PROSPECTUS SUMMARY The following summary is qualified in its"),
            offering=(3_850, "THE OFFERING Securities offered by us 3,900,000 Ordinary Shares"),
            risk_factors=(179_970, "RISK FACTORS An investment in our Ordinary Shares involves"),
            corporate_structure=(
                14_553,
                "OUR HISTORY AND CORPORATE STRUCTURE Our Corporate History We commenced our",
            ),
            management_discussion=(66_476, f"{MDA} The following discussion and analysis of our"),
            principal_shareholders=(8_421, f"{HOLDERS} information concerning the beneficial"),
            underwriting=(28_764, "UNDERWRITING Kingswood Capital Partners, LLC is acting as"),
            experts=(479, "EXPERTS The consolidated financial statements of Hacker Interstellar"),
            financial_statements=(
                183_999,
                "HACKER INTERSTELLAR INC. Index to Consolidated Financial Statements CONTENTS",
            ),
        ),
    ),
    "jingrui_wang_pu_0001104659-26-125497_tm2611036d2_f1a.htm": Statement(
        25,
        ("PROSPECTUS SUMMARY", 115_148),
        ("INDEX TO FINANCIAL STATEMENTS", 2_253_083),
        _held(
            cover=(52_352, "F-1/A 1 tm2611036d2_f1a.htm F-1/A As filed with the U.S."),
            summary=(114_244, "PROSPECTUS SUMMARY The following summary is qualified in its"),
            risk_factors=(234_687, "RISK FACTORS An investment in our Class A Ordinary"),
            corporate_structure=(13_552, f"{HISTORY} Our Corporate History We began our"),
            management_discussion=(117_998, f"{MDA} The following discussion and analysis of our"),
            principal_shareholders=(8_309, f"{HOLDERS} information with respect to"),
            underwriting=(54_367, "UNDERWRITING We expect to enter into an underwriting"),
            experts=(427, "EXPERTS The consolidated financial statements for the fiscal years"),
            financial_statements=(188_179, f"{INDEX} JINGRUI WANG PU HOLDINGS GROUP LTD."),
        ),
        ("offering",),
    ),
    "lafayette_energy_0001654954-25-003034_lafa_s1a.htm": Statement(
        25,
        ("Glossary of Oil and Gas Industry Terms.", 58_337),
        ("Index to Financial Statements.", 1_722_206),
        _held(
            cover=(8_267, "S-1/A 1 lafa_s1a.htm FORM S-1/A lafa_s1a.htm As filed with"),
            summary=(77_721, "PROSPECTUS SUMMARY This summary highlights information contained"),
            offering=(4_379, "THE OFFERING I ssuer Lafayette Energy Corp Common stock we"),
            risk_factors=(211_052, "RISK FACTORS Investing in our common stock involves a"),
            management_discussion=(22_419, f"{MDA} The following discussion should be read"),
            principal_shareholders=(
                8_713,
                "SECURITY OWNERSHIP OF CERTAIN BENEFICIAL OWNERS AND MANAGEMENT The following "
                "table sets forth certain",
            ),
            underwriting=(20_321, "UNDERWRITING In connection with this offering, we expect"),
            experts=(851, "EXPERTS The financial statements of Lafayette Energy Corp for"),
            financial_statements=(
                95_484,
                f"INDEX TO FINANCIAL STATEMENTS Audited Financial Statements Page {FIRM} F- 2",
            ),
        ),
        ("corporate_structure",),
    ),
    "luckin_0001047469-19-003174_a2238747z424b4.htm": Statement(
        28,
        ("PROSPECTUS SUMMARY", 35_295),
        (INDEX, 2_281_430),
        _held(
            cover=(5_991, "424B4 1 a2238747z424b4.htm 424B4 Use these links to rapidly"),
            summary=(38_188, "PROSPECTUS SUMMARY The following summary is qualified in its"),
            risk_factors=(172_994, "RISK FACTORS You should consider carefully all of the"),
            corporate_structure=(13_680, f"{HISTORY} Corporate History In June 2017, we"),
            management_discussion=(103_430, f"{MDA_STRAIGHT} You should read the following"),
            principal_shareholders=(13_587, f"{HOLDERS} information concerning the beneficial"),
            underwriting=(39_156, "UNDERWRITING Under the terms and subject to the conditions"),
            experts=(783, "EXPERTS The consolidated financial statements of Luckin Coffee Inc."),
            financial_statements=(165_064, f"{INDEX} Page(s) {FIRM.upper()} F-2"),
        ),
        ("offering",),
    ),
}
