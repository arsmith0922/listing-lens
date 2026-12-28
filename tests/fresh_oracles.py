"""The sections of the five prospectuses recorded for D98 after its rules were frozen, read from
each file's own bytes and copied by hand before the reader was run on it, in the shape of
statement_oracles. The words are the section's own, with every run of whitespace as one space: its
heading, where it opens with one, then at least five words. A zero-width space stands before most
headings in NIP Group's and Pony AI's documents and is no whitespace, so it is written here. Lengths
count characters of the text under text rules version 1."""

from __future__ import annotations

from typing import Final

from tests.statement_oracles import HOLDERS, MDA, Held, Statement

XIANGTAI: Final = "xiangtai_0001144204-19-008850_tv513951_424b4.htm"
NIP_GROUP: Final = "nip_group_0001104659-24-082834_tm233357-31_424b4.htm"
PONY_AI: Final = "pony_ai_0001104659-24-123680_tm2310344-35_424b4.htm"
DARKIRIS: Final = "darkiris_0001641172-25-022921_form424b4.htm"
SPACEX: Final = "spacex_0001628280-26-042639_spaceexplorationtechnologi.htm"
ZERO: Final = "\u200b"  # a zero-width space
MDA_TITLE: Final = (
    "Management\u2019s Discussion And Analysis Of Financial Condition And Results Of Operations"
)


def _held(**kinds: tuple[int, str]) -> Held:
    return kinds


FRESH: Final[dict[str, Statement]] = {
    XIANGTAI: Statement(
        27,
        ("Prospectus Summary", 28_617),
        ("Index to Financial Statements", 1_149_616),
        _held(
            cover=(7_581, "424B4 1 tv513951_424b4.htm 424B4 Filed pursuant to Rule 424(b)(4)"),
            summary=(31_127, "PROSPECTUS SUMMARY This summary highlights information contained in"),
            risk_factors=(136_303, "RISK FACTORS Before you decide to purchase our ordinary"),
            management_discussion=(87_337, f"{MDA} The following discussion and analysis of"),
            principal_shareholders=(3_131, f"{HOLDERS} information with respect to"),
            underwriting=(19_449, "UNDERWRITING We plan to enter into an underwriting agreement"),
            experts=(430, "EXPERTS The consolidated financial statements for the years ended"),
            financial_statements=(
                83_180,
                "China Xiangtai Food Co., Ltd. INDEX TO CONSOLIDATED FINANCIAL STATEMENTS Page "
                "Consolidated Financial Statements Report of",
            ),
        ),
        ("offering", "corporate_structure"),
    ),
    # Its two indexes are titled "Index to Audited Consolidated Financial Statements" and then a
    # company's name, so neither title is the financial statements' and neither gets the kind.
    NIP_GROUP: Statement(
        28,
        ("Prospectus Summary", 89_460),
        (
            "Index to Audited Consolidated Financial Statements Ninjas In Pyjamas Gaming AB",
            4_405_320,
        ),
        _held(
            cover=(29_866, "424B4 1 tm233357-31_424b4.htm 424B4 tm233357-31_424b4 - none -"),
            summary=(88_754, f"{ZERO} Prospectus Summary The following summary is qualified in"),
            risk_factors=(222_721, f"{ZERO} RISK FACTORS An investment in our ADSs involves"),
            corporate_structure=(
                7_418,
                f"{ZERO} Corporate History and Structure Corporate History In June 2016, Mr. Liwei",
            ),
            management_discussion=(
                60_098,
                f"{ZERO} {MDA_TITLE} You should read the following discussion",
            ),
            principal_shareholders=(
                11_486,
                f"{ZERO} Principal Shareholders Except as specifically noted, the following table",
            ),
            underwriting=(51_144, f"{ZERO} UNDERWRITING We and the underwriters named below have"),
            experts=(720, f"{ZERO} Experts The consolidated financial statements as of and"),
        ),
        ("offering", "financial_statements"),
    ),
    # Its contents list no financial statements, so they stand at the end of its last section.
    PONY_AI: Statement(
        28,
        ("Prospectus Summary", 85_422),
        ("Where You Can Find Additional Information", 3_808_847),
        _held(
            cover=(23_322, "424B4 1 tm2310344-35_424b4.htm 424B4 tm2310344-35_424b4 - none -"),
            summary=(68_647, f"{ZERO} PROSPECTUS SUMMARY The following summary is qualified in"),
            offering=(10_362, f"{ZERO} THE OFFERING Price per ADS US$13.00 per ADS."),
            risk_factors=(317_853, f"{ZERO} RISK FACTORS Risks Related to Our Business and"),
            corporate_structure=(
                13_199,
                f"{ZERO} OUR HISTORY AND CORPORATE STRUCTURE Our Corporate History Pony AI Inc.",
            ),
            management_discussion=(80_032, f"{ZERO} {MDA} The following discussion and analysis"),
            principal_shareholders=(15_944, f"{ZERO} {HOLDERS} information concerning the"),
            underwriting=(56_665, f"{ZERO} UNDERWRITING We and the underwriters named below have"),
            experts=(668, f"{ZERO} EXPERTS The financial statements of Pony AI Inc."),
        ),
        ("financial_statements",),
    ),
    # Its contents go on after the financial statements, to the auditor's report on the year.
    DARKIRIS: Statement(
        27,
        ("PROSPECTUS SUMMARY", 134_512),
        ("REPORT OF INDEPENDENT REGISTERED PUBLIC ACCOUNTING FIRM", 2_520_054),
        _held(
            cover=(38_923, "424B4 1 form424b4.htm 424B4 PROSPECTUS Filed pursuant to Rule"),
            summary=(37_206, "PROSPECTUS SUMMARY The following summary is qualified in its"),
            offering=(3_919, "THE OFFERING Shares offered by us: 1,500,000 Class A"),
            risk_factors=(160_542, "RISK FACTORS Risks Related to Our Business and Industry"),
            management_discussion=(50_508, f"{MDA} The following discussion and analysis of our"),
            corporate_structure=(
                3_691,
                "OUR CORPORATE STRUCTURE AND HISTORY The chart below illustrates our corporate",
            ),
            principal_shareholders=(6_763, f"{HOLDERS} information regarding the"),
            underwriting=(15_279, "UNDERWRITING In connection with this offering, we have entered"),
            experts=(435, "EXPERTS The consolidated financial statements of September 30, 2024"),
            financial_statements=(
                52_283,
                "INDEX TO UNAUDITED INTERIM CONDENSED CONSOLIDATED FINANCIAL STATEMENTS DARKIRIS "
                "INC. TABLE OF CONTENTS",
            ),
        ),
    ),
    SPACEX: Statement(
        22,
        ("GLOSSARY OF TERMS", 168_539),
        ("INDEX TO FINANCIAL STATEMENTS", 6_639_685),
        _held(
            cover=(20_340, "424B4 1 spaceexplorationtechnologi.htm 424B4 Space Exploration"),
            summary=(95_029, "PROSPECTUS SUMMARY This summary highlights information contained"),
            risk_factors=(202_948, "RISK FACTORS Investing in our Class A common stock"),
            management_discussion=(191_190, f"{MDA} The following discussion and analysis of"),
            principal_shareholders=(
                11_526,
                "SECURITY OWNERSHIP OF CERTAIN BENEFICIAL OWNERS AND MANAGEMENT The following "
                "table sets forth certain",
            ),
            underwriting=(76_894, "UNDERWRITING Under the terms and subject to the conditions"),
            experts=(547, "EXPERTS The financial statements as of December 31, 2025"),
            financial_statements=(
                352_846,
                "INDEX TO FINANCIAL STATEMENTS Page Space Exploration Technologies Corp. Audited",
            ),
        ),
        ("offering", "corporate_structure"),
    ),
}
