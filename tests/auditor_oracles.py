"""The auditor-search readings of the recorded documents (D87), written from the recorded bytes
before the reader existed (R1), never from the reader: for each, the outcome, who ended the
engagement for a change, and the quote, a span of the text of one passage of the document at the
record margins. A filing's cover precedes its exhibits. The role is the document's type in the
recorded search. The quotes are written with escapes, so the file stays ASCII."""

from __future__ import annotations

from typing import NamedTuple


class AuditorOracle(NamedTuple):
    """One recorded document's reading, written from its bytes under text rules version 1."""

    stem: str  # the company's recordings, tests/fixtures/edgar/warning_<stem>_...
    filing: str  # the 6-K's accession
    document: str
    role: str  # cover, release (an EX-99) or other
    outcome: str
    ended_by: str | None
    byte_start: int  # the passage, in the document's bytes
    byte_end: int
    start: int  # the quote's span in the passage's text
    end: int
    anchor: str  # the quote, verbatim


ORACLES: tuple[AuditorOracle, ...] = (
    AuditorOracle("aacg", "0001104659-15-058836", "a15-17331_1ex99d1.htm", "release",
        "change", "not_stated", 0, 11545, 216, 514,
        "advanced testing technologies and testing-related services in China, today "
        "announced that the audit committee of the Board of Directors has appointed "
        "KPMG Huazhen LLP (the \u201cSuccessor Auditor\u201d) to replace KPMG (the "
        "\u201cFormer Auditor\u201d) as the independent auditors for the Company "
        "effective immediately."),
    AuditorOracle("aacg", "0001193125-23-180912", "d524774d6k.htm", "cover",
        "change", "dismissed", 0, 14313, 703, 1002,
        "On June 30, 2023, the board of directors (the \u201cBoard\u201d) of ATA "
        "Creativity Global (the \u201cCompany\u201d) approved, subject to approval and "
        "ratification by the shareholders of the Company at the annual general meeting "
        "of shareholders for the fiscal year ending December 31, 2023, the dismissal of "
        "KPMG Huazhen"),
    AuditorOracle("aacg", "0001193125-23-180912", "d524774dex991.htm", "release",
        "letter", None, 0, 2987, 472, 772,
        "We have read the Company\u2019s statements included in its Form 6-K dated June "
        "30, 2023 within the Change in Registrant\u2019s Certifying Accountant section, "
        "and we agree with such statements, except that we are not in a position to "
        "agree or disagree with any of the Company\u2019s statements in the first "
        "paragraph"),
    AuditorOracle("agmh", "0001213900-18-000156", "f6k010218_agmgroupholdings.htm", "cover",
        "change", "dismissed", 0, 16094, 1065, 1217,
        "(i)\tOn December 29, 2017, AGM Group Holdings Inc. (the \u201cCompany\u201d) "
        "dismissed its independent registered public accounting firm, Anton & Chia, LLP "
        "(\u201cAC\u201d)."),
    AuditorOracle("agmh", "0001213900-19-005252", "f6k032819_agmgroup.htm", "cover",
        "change", "dismissed", 0, 16260, 995, 1155,
        "(i)\tOn March 20, 2019, AGM Group Holdings, Inc. (the \u201cCompany\u201d) "
        "dismissed its independent registered public accounting firm, MaloneBailey, LLP "
        "(\u201cMaloneBailey\u201d)."),
    AuditorOracle("agmh", "0001213900-19-018545", "f6k0919ex99-1_agmgroup.htm", "release",
        "ratification", None, 0, 57633, 6476, 6732,
        "The ratification of the appointment of JLKZ CPA LLP as the Company\u2019s "
        "independent registered public accounting firm for the fiscal year ending "
        "December 31, 2019 is considered a routine matter for which brokerage firms may "
        "vote without specific instructions."),
    AuditorOracle("agmh", "0001213900-20-037881", "ea129590ex99-1_agmgroup.htm", "release",
        "ratification", None, 0, 62246, 6557, 6813,
        "The ratification of the appointment of JLKZ CPA LLP as the Company\u2019s "
        "independent registered public accounting firm for the fiscal year ending "
        "December 31, 2020 is considered a routine matter for which brokerage firms may "
        "vote without specific instructions."),
    AuditorOracle("agmh", "0001213900-21-060230", "ea150887ex99-1_agmgroup.htm", "release",
        "ratification", None, 0, 60923, 6513, 6769,
        "The ratification of the appointment of JLKZ CPA LLP as the Company\u2019s "
        "independent registered public accounting firm for the fiscal year ending "
        "December 31, 2021 is considered a routine matter for which brokerage firms may "
        "vote without specific instructions."),
    AuditorOracle("agmh", "0001213900-22-019073", "ea158257-6k_agmgroup.htm", "cover",
        "change", "dismissed", 0, 18606, 1094, 1291,
        "(i)\tOn April 5, 2022, AGM Group Holdings Inc. (the \u201cCompany\u201d) "
        "notified its independent registered public accounting firm, JLKZ CPA LLP its "
        "decision to dismiss JLKZ CPA LLP as the Company\u2019s auditor."),
    AuditorOracle("agmh", "0001213900-22-073203", "ea168610ex99-1_agmgroup.htm", "release",
        "ratification", None, 0, 62649, 2080, 2247,
        "(2)\tThe ratification of the appointment of TPS Thayer, LLC as the Company\u2019s "
        "independent registered public accounting firm for the fiscal year ending December "
        "31, 2022."),
    AuditorOracle("agmh", "0001213900-23-055185", "ea181339-6k_agmgrouphold.htm", "cover",
        "change", "dismissed", 0, 18460, 793, 993,
        "(i)\tOn July 3, 2023, AGM Group Holdings Inc. (the \u201cCompany\u201d) "
        "notified its independent registered public accounting firm, TPS Thayer LLC its "
        "decision to dismiss TPS Thayer LLC as the Company\u2019s auditor."),
    AuditorOracle("agmh", "0001213900-24-026255", "ea0202650-6k_agmgroup.htm", "cover",
        "change", "resigned", 0, 19704, 835, 1030,
        "(i)\tOn March 13, 2024, KCCW Accountancy Corp., the independent registered "
        "public accounting firm, notified AGM Group Holdings Inc. (the "
        "\u201cCompany\u201d) its decision to resign as the Company\u2019s auditor."),
    AuditorOracle("agmh", "0001213900-24-041757", "ea0205763-6k_agmgroup.htm", "cover",
        "change", "resigned", 0, 19315, 833, 1034,
        "(i)\tOn May 10, 2024, HTL International, LLC (\u201cHTL\u201d), the "
        "independent registered public accounting firm, notified AGM Group Holdings "
        "Inc. (the \u201cCompany\u201d) its decision to resign as the Company\u2019s "
        "auditor."),
    AuditorOracle("aixi", "0001213900-23-094273", "ea189751-6k_xiaoicorp.htm", "cover",
        "change", "dismissed", 0, 13658, 693, 859,
        "On December 5, 2023, Xiao-I Corporation (the \u201cCompany\u201d) dismissed "
        "Marcum Asia CPAs LLP (\u201cMarcum Asia\u201d) as the Company\u2019s "
        "independent registered public accounting firm."),
    AuditorOracle("aixi", "0001213900-26-052147", "ea0289051-6k_xiao1.htm", "cover",
        "change", "dismissed", 0, 12820, 685, 918,
        "On April 13, 2026, Xiao-I Corporation (the \u201cCompany\u201d) dismissed "
        "Assentsure PAC (the \u201cAssentsure\u201d) and appointed CHI-LLTC as its "
        "independent registered public accounting firm, effective on the April 13, 2026 "
        "(the \u201cChange of Auditor\u201d)."),
    AuditorOracle("lotus", "0001104659-25-125648", "tm2534570d1_6k.htm", "cover",
        "change", "dismissed", 0, 15058, 701, 1000,
        "Lotus Technology Inc. (the \u201cCompany\u201d)\u2019s board of directors and "
        "the audit committee have approved the dismissal of KPMG Huazhen LLP "
        "(\u201cKPMG\u201d) and the engagement of Grant Thornton Zhitong Certified "
        "Public Accountants LLP (\u201cGrant Thornton\u201d) as the Company\u2019s "
        "independent registered public accounting firm"),
    AuditorOracle("luckin", "0001104659-20-106335", "a20-31280_1ex99d1.htm", "release",
        "change", "not_stated", 0, 9965, 504, 642,
        "MarcumBP succeeds Ernst & Young Hua Ming LLP (\u201cEY\u201d), which "
        "previously was the independent auditor providing audit services to the "
        "Company."),
    AuditorOracle("luckin", "0001104659-21-050506", "a21-12965_1ex99d1.htm", "release",
        "change", "not_stated", 0, 9984, 575, 676,
        "CZD succeeds Marcum Bernstein & Pinchuk LLP (\u201cMarcumBP\u201d), the "
        "Company\u2019s previous independent auditor."),
    AuditorOracle("luckin", "0001104659-22-045703", "tm2212628d1_6k.htm", "cover",
        "change", "not_stated", 0, 14768, 1342, 1456,
        "BDO succeeds Centurion ZD CPA & Co. (\u201cCZD\u201d), the Company\u2019s "
        "previous independent registered public accounting firm."),
    AuditorOracle("luckin", "0001104659-22-045703", "tm2212628d1_ex99-1.htm", "release",
        "letter", None, 0, 3203, 371, 428,
        "We agree with the statements concerning our firm therein."),
    AuditorOracle("cnfinance", "0001213900-24-106175", "ea0223733-6k_cnfinance.htm", "cover",
        "change", "dismissed", 0, 15845, 819, 1115,
        "CNFinance Holdings Limited (the \u201cCompany\u201d) announced the dismissal "
        "of KPMG Huazhen LLP (\u201cKPMG\u201d), the Company\u2019s independent "
        "registered public accounting firm, and appointment of HTL International, LLC "
        "(\u201cHTL\u201d) as the Company\u2019s independent registered public "
        "accounting firm for the fiscal year ended"),
    AuditorOracle("cnfinance", "0001213900-24-106175", "ea022373301ex99-1_cnfinance.htm", "release",
        "change", "dismissed", 0, 5891, 107, 407,
        "GUANGZHOU, China, December 6, 2024 /PRNewswire/ -- CNFinance Holdings Limited "
        "(NYSE: CNF) (\u201cCNFinance\u201d or the \u201cCompany\u201d), a leading home "
        "equity loan service provider in China, today announced the dismissal of KPMG "
        "Huazhen LLP (\u201cKPMG\u201d), the Company\u2019s independent registered "
        "public accounting firm, and"),
    AuditorOracle("cnfinance", "0001213900-26-119703", "ea0312042-6k_cnfinance.htm", "cover",
        "change", "resigned", 0, 17631, 1050, 1251,
        "HTL declined to stand for re-election to serve as the independent registered "
        "public accounting firm for the audits of the Company\u2019s financial "
        "statements for the financial year ending December 31, 2026."),
    AuditorOracle("cnfinance", "0001213900-26-119703", "ea031204201ex99-1.htm", "release",
        "change", "resigned", 0, 8404, 468, 669,
        "HTL declined to stand for re-election to serve as the independent registered "
        "public accounting firm for the audits of the Company\u2019s financial "
        "statements for the financial year ending December 31, 2026."),
    AuditorOracle("ddc", "0001213900-24-026574", "ea020266801ex99-1_ddcenter.htm", "release",
        "ratification", None, 40056, 92119, 5921, 6216,
        "as our independent registered public accounting firm for the fiscal year ended "
        "December 31, 2023 and the fiscal year ending December 31, 2024, and has "
        "further directed that we submit the selection of the independent registered "
        "accounting firm for ratification by our shareholders at the Meeting."),
    AuditorOracle("ddc", "0001213900-24-074501", "ea0213040-6k_ddcenter.htm", "cover",
        "change", "dismissed", 0, 21691, 1152, 1306,
        "On August 30, 2024 (the \u201cEffective Date\u201d), the Company dismissed "
        "KPMG Huazhen LLP (\u201cKPMG\u201d) as the Company\u2019s independent "
        "registered public accounting firm."),
    AuditorOracle("ddc", "0001213900-24-074501", "ea021304001ex99-1_ddcenter.htm", "release",
        "letter", None, 0, 3456, 720, 1017,
        "We have read the Company\u2019s statements included in its Form 6-K dated "
        "August 30, 2024, and we agree with such statements, except that we are not in "
        "a position to agree or disagree with (1) the Company\u2019s statement in the "
        "first paragraph under item 1(a) relating to the Company\u2019s determination "
        "of its"),
    AuditorOracle("ddc", "0001213900-24-085560", "ea0216762-6k_ddcenter.htm", "cover",
        "change", "dismissed", 0, 18113, 1510, 1653,
        "On September 30, 2024 (the \u201cEffective Date\u201d), the Company dismissed "
        "Marcum Asia as the Company\u2019s independent registered public accounting "
        "firm."),
    AuditorOracle("ddc", "0001213900-24-092876", "ea021927801ex99-1_ddcenter.htm", "release",
        "ratification", None, 0, 51299, 14488, 14787,
        "Our Audit Committee has selected Enrome as our independent registered public "
        "accounting firm for the fiscal year ended December 31, 2023 and the fiscal "
        "year ending December 31, 2024, and has further directed that we submit the "
        "selection of the independent registered accounting firm for ratification"),
    AuditorOracle("ddc", "0001213900-25-051713", "ea024492701ex99-1_ddcenter.htm", "release",
        "ratification", None, 0, 56456, 13714, 14012,
        "registered public accounting firm for the fiscal years ended December 31, "
        "2021, 2022, 2023 and 2024 and the fiscal year ending December 31, 2025, and "
        "has further directed that we submit the selection of the independent "
        "registered accounting firm for ratification by our shareholders at the "
        "Meeting."),
    AuditorOracle("ddc", "0001213900-25-063293", "ea024799501ex10-4_ddcenter.htm", "other",
        "not_announcing", None, 48206, 80852, 19239, 19432,
        "To the Company\u2019s knowledge, the Accountant is not in violation of the "
        "auditor independence requirements of the Sarbanes-Oxley Act of 2002 (the "
        "\u201cSarbanes-Oxley Act\u201d) with respect to the Company."),
    AuditorOracle("ddc", "0001213900-26-067049", "ea029390601ex99-1.htm", "release",
        "ratification", None, 138395, 181602, 4521, 4818,
        "Our Audit Committee has selected Enrome LLP (\u201cEnrome\u201d) as our "
        "independent registered public accounting firm for the fiscal year ending "
        "December 31, 2026, and has further directed that we submit the selection of "
        "the independent registered accounting firm for ratification by our "
        "shareholders at the"),
)  # fmt: skip
