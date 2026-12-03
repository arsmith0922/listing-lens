"""The 6-K notice readings of the other recorded documents (D84): Xiao-I, ATA Creativity, Lotus,
Luckin, CNFinance and DDC, written as tests/notice_oracles.py's are."""

from __future__ import annotations

from tests.notice_oracles import NoticeOracle

MORE: tuple[NoticeOracle, ...] = (
    NoticeOracle("aixi", "0001213900-26-086721", "ea0301084-6k_xiao1.htm",
        "2026-08-07", True, "deficiency", 781, 1079,
        "On August 6, 2026, Xiao-I Corporation (the \u201cCompany\u201d) received a written "
        "notification (the \u201cNotice\u201d) from the Listing Qualifications Department of "
        "The Nasdaq Stock Market LLC (\u201cNasdaq\u201d) indicating that the Company is not "
        "in compliance with the minimum market value of publicly held shares "
        "(\u201cMVPHS\u201d)"),
    NoticeOracle("aixi", "0001213900-26-064535", "ea029317701ex99-1.htm",
        "2026-06-03", True, "regained", 232, 528,
        "or the \u201cCompany\u201d), a leading enterprise artificial intelligence company in "
        "China, today announced that it has received formal notification letters from The "
        "Nasdaq Stock Market LLC (\u201cNasdaq\u201d) confirming that the Company has regained "
        "full compliance with all applicable continued listing standards."),
    NoticeOracle("aixi", "0001213900-26-064535", "ea0293177-6k_xiao1.htm",
        "2026-06-03", True, "regained", 1824, 2124,
        "On May 29, 2026, the Company received a written notification from the Listing "
        "Qualifications Department of Nasdaq informing the Company that it has regained "
        "compliance with Nasdaq Listing Rule 5450(a)(1), which requires listed securities on "
        "The Nasdaq Global Market to maintain a minimum bid price of"),
    NoticeOracle("aixi", "0001213900-25-125474", "ea027076901ex99-1_xiao1.htm",
        "2025-12-23", True, "deficiency", 139, 437,
        "[SHANGHAI, China], December 23, 2025 \u2014 Xiao-I Corporation (NASDAQ: AIXI) (the "
        "\u201cCompany\u201d) today announced that it has received two written notifications "
        "from the Listing Qualifications Department of The Nasdaq Stock Market LLC "
        "(\u201cNasdaq\u201d) indicating that the Company is not in compliance with certain"),
    NoticeOracle("aixi", "0001213900-25-125474", "ea0270769-6k_xiao1.htm",
        "2025-12-23", True, "deficiency", 714, 1010,
        "On December 16, 2025 and December 17, 2025, Xiao-I Corporation (the "
        "\u201cCompany\u201d) received written notices from the Listing Qualifications "
        "Department of The Nasdaq Stock Market LLC (\u201cNasdaq\u201d) notifying the Company "
        "that it was not in compliance with (i) the minimum bid price requirement under Nasdaq"),
    NoticeOracle("aixi", "0001213900-24-091186", "ea0218689-6k_xiao1corp.htm",
        "2024-10-28", True, "not_a_notice", 3664, 3964,
        "(iii) the Company\u2019s efforts to remediate disclosed material weaknesses in its "
        "controls over financial reporting; (iv) the impact of the Company\u2019s research and "
        "development expenses on its business and financial results; and (v) the "
        "Company\u2019s compliance with the NASDAQ's Minimum Bid Price Requirement."),
    NoticeOracle("aixi", "0001213900-24-077517", "ea021420901ex99-1_xiao1corp.htm",
        "2024-09-11", True, "regained", 388, 686,
        "it received a written notice from The Nasdaq Listing Qualifications Staff of the "
        "Nasdaq Stock Market LLC (\u201cNasdaq\u201d) stating that the Company regained "
        "compliance with the minimum bid price requirement, as set forth in Nasdaq Listing "
        "Rule 5450(a)(1) for continued listing on the Nasdaq Global Market."),
    NoticeOracle("aixi", "0001213900-24-061202", "ea020941301ex99-1_xiao1.htm",
        "2024-07-15", True, "deficiency", 182, 478,
        "SHANGHAI, July 11, 2024 -- Xiao-I Corporation (\u201cXiao-I\u201d or the "
        "\u201cCompany\u201d) (NASDAQ: AIXI), a leading artificial intelligence company, today "
        "announced that it received a notification letter dated July 11, 2024 (the "
        "\u201cDeficiency Letter\u201d) from the Listing Qualifications Department of The "
        "Nasdaq Stock"),
    NoticeOracle("aacg", "0001104659-25-050225", "tm2515524d1_6k.htm",
        "2025-05-19", True, "not_a_notice", 692, 990,
        "ATA Creativity Global (\u201cACG\u201d or the \u201cCompany\u201d, Nasdaq: AACG), an "
        "international educational services company focused on providing quality learning "
        "experiences that cultivate and enhance students\u2019 creativity, announced that it "
        "received an approval letter from the Listing Qualifications Department of"),
    NoticeOracle("aacg", "0001104659-25-048600", "tm2514924d1_ex99-1.htm",
        "2025-05-14", True, "deficiency", 535, 826,
        "the Company that it no longer meets the minimum bid price requirement set forth in "
        "Nasdaq Listing Rules for continued listing on the Nasdaq as the closing bid price for "
        "the Company\u2019s American depositary shares (\u201cADSs\u201d) listed on the Nasdaq "
        "was below US$1.00 for 30 consecutive business days."),
    NoticeOracle("aacg", "0001104659-24-124894", "tm2429881d1_ex99-1.htm",
        "2024-12-03", True, "deficiency", 1258, 1501,
        "The Company has received a letter (the \u201cStockholders\u2019 Equity Letter\u201d) "
        "from the Nasdaq Listing Qualifications Department dated November 27, 2024, notifying "
        "that the Company is not in compliance with the minimum stockholders\u2019 equity "
        "requirement."),
    NoticeOracle("aacg", "0001104659-24-067846", "tm2416130d1_6k.htm",
        "2024-06-03", True, "deficiency", 674, 971,
        "ATA Creativity Global (the \u201cCompany\u201d) announced that the Company received a "
        "written letter from the Nasdaq Stock Market LLC (\u201cNasdaq\u201d) dated May 29, "
        "2024, notifying the Company that it no longer meets the minimum bid price requirement "
        "set forth in Nasdaq Listing Rules for continued listing on the"),
    NoticeOracle("aacg", "0001104659-23-126382", "tm2332890d1_ex99-1.htm",
        "2023-12-15", True, "deficiency", 411, 708,
        "Company received a written notification (the \u201cNotification Letter\u201d) from "
        "the Nasdaq Stock Market LLC (\u201cNasdaq\u201d) dated December 12, 2023, notifying "
        "the Company that it is not in compliance with the minimum bid price requirement set "
        "forth in Nasdaq Listing Rules for continued listing on the Nasdaq."),
    NoticeOracle("aacg", "0001564590-20-025524", "aacg-ex991_6.htm",
        "2020-05-14", True, "deficiency", 184, 483,
        "Beijing, China, May 14, 2020 (NY) / May 15, 2020 (China) \u2014 ATA Creativity Global "
        "(\u201cACG\u201d or the \u201cCompany\u201d, Nasdaq: AACG), an international "
        "educational services provider focused on quality experiences that cultivate and "
        "enrich students\u2019 creativity, today announced that it received a deficiency notice"),
    NoticeOracle("aacg", "0001104659-18-006849", "a18-5475_1ex99d2.htm",
        "2018-02-06", True, "not_a_notice", 13305, 13577,
        "However, following the consummation of the Transaction, ATA will have sold "
        "substantially all of its operations and subsequently may fail to satisfy the "
        "continued listing standards of the NASDAQ Global Market, which would result in its "
        "ADSs being delisted from that market."),
    NoticeOracle("lotus", "0001104659-26-121492", "tm2628740d1_ex99-1.htm",
        "2026-11-02", True, "deficiency", 318, 615,
        "it received a written notice (the \u201cNotice\u201d) from the Listing Qualifications "
        "Department of The Nasdaq Stock Market LLC (\u201cNasdaq\u201d) on October 28, 2026, "
        "indicating that the Company is not in compliance with the $1.00 minimum bid price "
        "requirement under the Nasdaq Listing Rules (the \u201cListing Rules\u201d)."),
    NoticeOracle("lotus", "0001104659-26-121492", "tm2628740d1_6k.htm",
        "2026-11-02", True, "not_a_notice", 1289, 1389,
        "99.1\tPress Release \u2013 Lotus Tech Announces Receipt of Nasdaq Notification "
        "Regarding Minimum Bid Price"),
    NoticeOracle("luckin", "0001104659-20-077150", "a20-23516_2ex99d1.htm",
        "2020-06-26", True, "delisting_step", 1046, 1304,
        "As a result, the Office of General Counsel of Nasdaq has notified the Company that "
        "the Company\u2019s shares will be suspended at the open of business on June 29, 2020, "
        "and Nasdaq will file a Form 25 Notification of Delisting when all appeal periods have "
        "expired."),
    NoticeOracle("luckin", "0001104659-20-075861", "a20-23212_1ex99d1.htm",
        "2020-06-23", True, "delisting_step", 360, 657,
        "Staff of the Nasdaq Stock Market LLC (\u201cNasdaq\u201d) indicating that the "
        "Company\u2019s failure to file its Form 20-F for the period ended December 31, 2019 "
        "(the \u201cAnnual Report\u201d) serves as an additional basis for delisting the "
        "Company\u2019s securities from the Nasdaq pursuant to Nasdaq Listing Rule 5250(c)(1)."),
    NoticeOracle("luckin", "0001104659-20-063497", "a20-20057_1ex99d1.htm",
        "2020-05-19", True, "delisting_step", 239, 533,
        "that on May 15, 2020, it received a written notice (the \u201cNotice\u201d) from the "
        "Listing Qualifications Staff (the \u201cListing Qualifications Staff\u201d) of The "
        "Nasdaq Stock Market LLC (\u201cNasdaq\u201d) indicating that the Listing "
        "Qualifications Staff has determined to delist the Company\u2019s securities from "
        "Nasdaq."),
    NoticeOracle("cnfinance", "0001213900-25-098290", "ea026112301ex99-1_cnfinance.htm",
        "2025-10-14", True, "regained", 155, 451,
        "GUANGZHOU, China, October 14, 2025 /PRNewswire/ -- CNFinance Holdings Limited (NYSE: "
        "CNF) (\u201cCNFinance\u201d or the \u201cCompany\u201d), a leading home equity loan "
        "service provider in China, today announced that it has regained compliance with the "
        "New York Stock Exchange (\u201cNYSE\u201d) continued listing standard for"),
    NoticeOracle("cnfinance", "0001213900-25-033380", "ea023882401ex99-1cnfinan.htm",
        "2025-04-18", True, "deficiency", 301, 598,
        "home equity loan service provider in China, today announced that it has received a "
        "letter from the New York Stock Exchange (the \u201cNYSE\u201d) dated April 7, 2025, "
        "notifying the Company that it is below compliance standards due to the trading price "
        "of CNFinance\u2019s American depositary shares (the \u201cADSs\u201d)."),
    NoticeOracle("ddc", "0001213900-26-122713", "ea031299701ex99-1.htm",
        "2026-11-20", True, "not_a_notice", 1307, 1508,
        "The Reverse Share Split is intended to increase the per-share trading price of the "
        "Class A ordinary shares and support the Company\u2019s continued compliance with NYSE "
        "American continued listing standards."),
    NoticeOracle("ddc", "0001213900-26-067049", "ea029390601ex99-1.htm",
        "2026-06-10", True, "not_a_notice", 41544, 41738,
        "The Board of Directors is seeking this authorization principally in response to "
        "recent and proposed changes to the continued listing standards of NYSE American "
        "relating to low-priced securities."),
    NoticeOracle("ddc", "0001213900-25-015078", "ea023139301ex99-1_ddcenter.htm",
        "2025-02-19", True, "regained", 975, 1164,
        "On 14 February 2025, DDC announced that it regained compliance with the New York "
        "Stock Exchange (\u201cNYSE\u201d) continued listing standards set forth in Part 10 of "
        "the NYSE American Company Guide."),
    NoticeOracle("ddc", "0001213900-24-099916", "ea0221768-6k_ddcenter.htm",
        "2024-11-19", True, "deficiency", 64027, 64247,
        "We did not file the 2023 Form 20-F within the Initial Cure Period; however, on "
        "November 15, 2024, the Exchange approved our application to extend the date by which "
        "we must cure the Filing Delinquency to February 4, 2025."),
    NoticeOracle("ddc", "0001213900-24-092876", "ea021927801ex99-1_ddcenter.htm",
        "2024-10-31", True, "not_a_notice", 27440, 27596,
        "We also cannot assure you that the Class A Ordinary Shares will not be delisted from "
        "NYSE American due to failure to meet other continued listing standards."),
    NoticeOracle("ddc", "0001213900-24-060642", "ea020921801ex99-1_ddcenter.htm",
        "2024-07-11", True, "deficiency", 291, 590,
        "multi-brand Asian consumer food company, today announced that it received a notice "
        "(the \u201cNotice\u201d) from the NYSE American LLC (the \u201cNYSE American\u201d) "
        "dated July 9, 2024, notifying the Company that it has accepted the Company\u2019s "
        "plan to regain compliance with NYSE American\u2019s continued listing standards."),
    NoticeOracle("ddc", "0001213900-24-060642", "ea020921801-6k_ddcenter.htm",
        "2024-07-11", True, "deficiency", 760, 1003,
        "On July 9, 2024, the Company received a notice (the \u201cNotice\u201d) from the NYSE "
        "American LLC (the \u201cNYSE American\u201d) notifying the Company that it has "
        "accepted the Company\u2019s plan to regain compliance with NYSE American\u2019s "
        "continued listing standards."),
    NoticeOracle("ddc", "0001213900-24-045565", "ea020660401ex99-1_ddcenter.htm",
        "2024-05-21", True, "deficiency", 156, 456,
        "NEW YORK, NEW YORK, MAY 21, 2024 \u2014 DDC ENTERPRISE LIMITED (NYSE AMERICAN: DDC) "
        "(\u201cDAYDAYCOOK\u201d OR THE \u201cCOMPANY\u201d) announced today that on May 16, "
        "2024, the Company received a written notice from NYSE Regulation (the \u201cNYSE "
        "Notice\u201d) stating that the Company is not in compliance with the continued listing"),
    NoticeOracle("ddc", "0001213900-24-045565", "ea0206604-6k_ddcenter.htm",
        "2024-05-21", True, "deficiency", 780, 1078,
        "On May 16, 2024, the Company received a written notice from NYSE Regulation (the "
        "\u201cNYSE Notice\u201d) stating that the Company is not in compliance with the "
        "continued listing standards of the NYSE American LLC (\u201cNYSE American\u201d, or "
        "the \u201cExchange\u201d) under the timely filing criteria included in Section 1007"),
    NoticeOracle("ddc", "0001213900-24-036607", "ea020463101ex99-1_ddcenter.htm",
        "2024-04-26", True, "deficiency", 158, 457,
        "NEW YORK, NEW YORK, APRIL 26, 2024 \u2014 DDC ENTERPRISE LIMITED (NYSE AMERICAN: DDC) "
        "(\u201cDAYDAYCOOK\u201d OR THE \u201cCOMPANY\u201d) announced today that on April 23, "
        "2024, the Company received notice from NYSE American (the \u201cExchange\u201d) that "
        "the Company currently is below the Exchange\u2019s continued listing standards set"),
    NoticeOracle("ddc", "0001213900-24-036607", "ea0204631-6k_ddcenter.htm",
        "2024-04-26", True, "deficiency", 6125, 6423,
        "On April 23, 2024, the Company received a deficiency letter (\u201cLetter\u201d) from "
        "NYSE AMERICAN LLC (\u201cNYSE American\u201d or the \u201cExchange\u201d) stating "
        "that the Company is not in compliance with the continued listing standards as set "
        "forth in Section 1003(a) of the NYSE American Company Guide (\u201cCompany "
        "Guide\u201d)."),
)  # fmt: skip
