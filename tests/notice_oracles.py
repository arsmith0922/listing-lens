"""The 6-K notice readings of AGM Group's recorded documents (D84), written from the recorded
bytes as D81's oracles were, never from the reader, and approved in D84's oracle addendum: for
each, the outcome and the quote, whose text occurs exactly once in the document's text. A
filing's cover recorded beside its press release follows it. The quotes are written with
escapes, so the file stays ASCII."""

from __future__ import annotations

from typing import NamedTuple


class NoticeOracle(NamedTuple):
    """One recorded document's reading, written from its bytes under text rules version 1."""

    stem: str  # the company's recordings, tests/fixtures/edgar/notice_<stem>_...
    filing: str  # the 6-K's accession
    document: str
    filed: str
    announces: bool  # a press release or the cover, by its type in the recorded search
    outcome: str
    start: int  # the quote's span in the document's text
    end: int
    anchor: str  # the quote, verbatim


AGM: tuple[NoticeOracle, ...] = (
    NoticeOracle("agmh", "0001185185-26-004716", "agmhex99-1.htm",
        "2026-10-13", True, "deficiency", 548, 843,
        "bid price per share of its Class A ordinary shares (the \u201cOrdinary Shares\u201d) "
        "was below $1.00 for a period of 30 consecutive business days, from August 27, 2026 "
        "through October 8, 2026, and that the Company did not meet the minimum bid price "
        "requirement set forth in Nasdaq Listing Rule 5550(a)(2)."),
    NoticeOracle("agmh", "0001185185-26-004716", "agmh6k101226.htm",
        "2026-10-13", True, "deficiency", 830, 1125,
        "bid price per share of its Class A ordinary shares (the \u201cOrdinary Shares\u201d) "
        "was below $1.00 for a period of 30 consecutive business days, from August 27, 2026 "
        "through October 8, 2026, and that the Company did not meet the minimum bid price "
        "requirement set forth in Nasdaq Listing Rule 5550(a)(2)."),
    NoticeOracle("agmh", "0001185185-26-003430", "agmhex99-1.htm",
        "2026-08-12", True, "regained", 430, 720,
        "Department of The Nasdaq Stock Market LLC (\u201cNasdaq\u201d) confirming that the "
        "Company has regained compliance with Nasdaq Listing Rule 5250(c)(1), which requires "
        "listed companies to timely file all required periodic financial reports with the U.S. "
        "Securities and Exchange Commission (the \u201cSEC\u201d)."),
    NoticeOracle("agmh", "0001185185-26-003430", "agmh6k081126.htm",
        "2026-08-12", True, "regained", 674, 972,
        "On August 10, 2026, AGM Group Holdings Inc. (the \u201cCompany\u201d) received a "
        "letter from the Listing Qualifications Department of The Nasdaq Stock Market LLC "
        "(\u201cNasdaq\u201d) confirming that the Company has regained compliance with Nasdaq "
        "Listing Rule 5250(c)(1), which requires listed companies to timely file"),
    NoticeOracle("agmh", "0001185185-26-002113", "agmh6k052626.htm",
        "2026-05-26", True, "deficiency", 778, 1066,
        "Department of The Nasdaq Stock Market LLC (\u201cNasdaq\u201d) indicating that, "
        "because the Company has not yet filed its Annual Report on Form 20-F for the fiscal "
        "year ended December 31, 2025 (the \u201cForm 20-F\u201d), the Company does not comply "
        "with Nasdaq Listing Rule 5250(c)(1) for continued listing."),
    NoticeOracle("agmh", "0001185185-25-001432", "agmhex99-1.htm",
        "2025-10-14", True, "regained", 350, 636,
        "hardware and computing equipment, today announced that it received a letter from the "
        "Nasdaq advising that the Company has maintained compliance with the Listing Rules "
        "through September 29, 2025, as required by the June 3, 2025 decision issued by the "
        "Nasdaq Hearings Panel (the \u201cPanel\u201d)."),
    NoticeOracle("agmh", "0001185185-25-001432", "agmh6k101325.htm",
        "2025-10-14", True, "regained", 782, 1065,
        "AGM Group Holdings Inc. (the \u201cCompany\u201d) today announced that it received a "
        "letter from the Nasdaq advising that it has maintained compliance with the Listing "
        "Rules through September 29, 2025, as required by the June 3, 2025 decision issued by "
        "the Nasdaq Hearings Panel (the \u201cPanel\u201d)."),
    NoticeOracle("agmh", "0001185185-25-001265", "agmhex4-1.htm",
        "2025-09-23", False, "not_a_notice", 107447, 107743,
        "by the Trading Market have been threatened or reasonably likely to occur or pending "
        "as evidenced by a writing issued by the Trading Market, nor shall the Company have "
        "received notice from its Trading Market of delisting or non-compliance with the "
        "rules, regulations and continued listing standard"),
    NoticeOracle("agmh", "0001213900-25-056256", "ea024633801ex99-1_agmgroup.htm",
        "2025-06-20", True, "regained", 508, 807,
        "the Company received a letter (the \u201cCompliance Letter\u201d) from The Nasdaq "
        "Stock Market LLC (\u201cNasdaq\u201d) informing the Company had evidenced compliance "
        "with the bid price requirement under Nasdaq Listing Rule 5550(a)(2), as required by "
        "the Nasdaq Hearings Panel (the \u201cPanel\u201d) decision dated June 9, 2025."),
    NoticeOracle("agmh", "0001213900-25-052376", "ea024509101ex99-1_agmgroup.htm",
        "2025-06-09", True, "delisting_step", 280, 579,
        "Beijing, June 9, 2025 (GLOBE NEWSWIRE) -- AGM Group Holdings Inc. (\u201cAGM "
        "Holdings\u201d or the \u201cCompany\u201d) (NASDAQ: AGMH), an integrated technology "
        "company specializing in the assembling and sales of high-performance hardware and "
        "computing equipment, today announced that the Nasdaq Hearings Panel issued a"),
    NoticeOracle("agmh", "0001213900-25-043600", "ea024214101ex99-1_agmgroup.htm",
        "2025-05-15", True, "not_a_notice", 963, 1171,
        "The objective of the share consolidation is to enable the Company to regain "
        "compliance with the minimum bid price requirement pursuant to Nasdaq Marketplace Rule "
        "5550(a)(2) and maintain its listing on Nasdaq."),
    NoticeOracle("agmh", "0001213900-25-029052", "ea0236848-6k_agmgroup.htm",
        "2025-04-04", True, "delisting_step", 1501, 1797,
        "The Determination Letter goes on to state that as of March 31, 2025, the "
        "Company\u2019s Class A ordinary shares had a closing bid price of $0.10 or less for "
        "ten consecutive trading days and that accordingly, pursuant to Listing Rule "
        "5810(c)(3)(A)(iii), the Staff has determined to delist the Company\u2019s"),
    NoticeOracle("agmh", "0001213900-25-025133", "ea023494201ex99-1_agmgroup.htm",
        "2025-03-19", True, "deficiency", 657, 952,
        "the Company that it is currently not in compliance with the minimum bid price "
        "requirement set forth under Nasdaq Listing Rule 5550(a)(2), because the closing bid "
        "price of the Company\u2019s Class A ordinary shares was below the minimum of $1.00 "
        "per share for a period of 30 consecutive business days."),
    NoticeOracle("agmh", "0001213900-24-079913", "ea021488901-6k_agmgroup.htm",
        "2024-09-18", True, "regained", 1738, 1866,
        "On September 3, 2024, the Staff notified the Company that it has regained compliance "
        "with the Rule and the matter is now closed."),
    NoticeOracle("agmh", "0001213900-24-063028", "ea0209727-6k_agmgroup.htm",
        "2024-07-19", True, "deficiency", 839, 1134,
        "LLC (\u201cNasdaq\u201d) notifying the Company that, based on the closing bid price "
        "of the Company\u2019s ordinary shares (the \u201cOrdinary Shares\u201d), for the last "
        "30 consecutive trading days, the Company no longer complies with the minimum bid "
        "price requirement for continued listing on the Nasdaq Capital Market."),
    NoticeOracle("agmh", "0001213900-24-054798", "ea020822201-6k_agmgroup.htm",
        "2024-06-21", True, "regained", 1229, 1431,
        "On June 20, 2024, the Company received a letter from Nasdaq notifying the Company "
        "that, based on the June 18, 2024 filing of the Form 20-F, Nasdaq has determined that "
        "the Company complies with the Rule."),
    NoticeOracle("agmh", "0001213900-24-046674", "ea0206717-6k_agmgroup.htm",
        "2024-05-24", True, "deficiency", 837, 1125,
        "Department of The Nasdaq Stock Market LLC (\u201cNasdaq\u201d) indicating that, "
        "because the Company has not yet filed its Annual Report on Form 20-F for the fiscal "
        "year ended December 31, 2023 (the \u201cForm 20-F\u201d), the Company does not comply "
        "with Nasdaq Listing Rule 5250(c)(1) for continued listing."),
    NoticeOracle("agmh", "0001213900-23-087003", "ea188275-f6k_agmgroup.htm",
        "2023-11-14", True, "regained", 1414, 1624,
        "On November 13, 2023, the Company received a letter from Nasdaq notifying the Company "
        "that, based on the November 13, 2023 filing of the Form 20-F, Nasdaq has determined "
        "that the Company complies with the Rule."),
    NoticeOracle("agmh", "0001213900-23-064579", "ea183059-6k_agmgrouphold.htm",
        "2023-08-08", True, "deficiency", 1360, 1608,
        "The Company timely submitted a plan of compliance to Nasdaq and on July 17, 2023, the "
        "Company received a letter from Nasdaq notifying it that Nasdaq granted the Company an "
        "exception to enable it to regain compliance with the Rule (the \u201cException\u201d)."),
    NoticeOracle("agmh", "0001213900-23-041607", "ea178950-6k_agmgrouphold.htm",
        "2023-05-19", True, "deficiency", 1092, 1380,
        "Department of The Nasdaq Stock Market LLC (\u201cNasdaq\u201d) indicating that, "
        "because the Company has not yet filed its Annual Report on Form 20-F for the fiscal "
        "year ended December 31, 2022 (the \u201cForm 20-F\u201d), the Company does not comply "
        "with Nasdaq Listing Rule 5250(c)(1) for continued listing."),
    NoticeOracle("agmh", "0001213900-21-064960", "ea152136ex10-2_agmgrouphold.htm",
        "2021-12-13", False, "not_a_notice", 128301, 128595,
        "shall not undertake a reverse or forward share split or reclassification of the "
        "Ordinary Shares without the prior written consent of the Purchasers holding a "
        "majority in interest of the Shares, except for the purpose of satisfying the minimum "
        "bid price requirement of the Nasdaq Capital Market."),
    NoticeOracle("agmh", "0001213900-20-018669", "ea124368ex99-1_agmgroup.htm",
        "2020-07-27", True, "regained", 377, 675,
        "service, today announced that on July 23, 2020, the Company received a letter from "
        "the Listing Qualifications Department of The NASDAQ Stock Market, Inc. (\"NASDAQ\"), "
        "confirming that the Company has regained compliance with Listing Rule 5550(a)(3) (the "
        "\"Minimum Public Holders Rule\" or the \"Rule\") ."),
    NoticeOracle("agmh", "0001213900-20-008272", "ea120210-6k_agmgroup.htm",
        "2020-04-01", True, "deficiency", 1629, 1747,
        "On March 26, the Company received an extension until July 29, 2020 to regain "
        "compliance with Listing Rules 5550(a)(3)."),
    NoticeOracle("agmh", "0001213900-20-002696", "f6k020520_agmgroup.htm",
        "2020-02-05", True, "deficiency", 1071, 1371,
        "On January 31, 2020, AGM Group Holdings Inc.(\u201cAGM\u201d) received a written "
        "notice (the \u201cNotice\u201d) from the Listing Qualifications Department of The "
        "Nasdaq Stock Market (\u201cNasdaq\u201d) indicating that AGM was not in compliance "
        "with Listing Rule 5550(a)(3) (the \u201cMinimum Public Holders Rule\u201d), which "
        "requires AGM"),
    NoticeOracle("agmh", "0001213900-18-016043", "f6k111618ex99-1_agmgroup.htm",
        "2018-11-16", True, "not_a_notice", 24855, 25045,
        "Following the closing of the Transaction, the Company expects its Class A Ordinary "
        "Shares will continue trading on Nasdaq subject to its compliance with Nasdaq\u2019s "
        "continued listing standards."),
)  # fmt: skip
