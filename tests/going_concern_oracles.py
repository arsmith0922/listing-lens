"""The going-concern-search readings of the recorded documents (D87), written from the recorded
bytes before the reader existed (R1), never from the reader: for each, the outcome, whose words an
existing doubt is in, and the quote, a span of the text of one passage of the document at the
record margins, with the alleviation kept beside existing doubt (R6). The quotes are written with
escapes, so the file stays ASCII."""

from __future__ import annotations

from typing import NamedTuple


class Span(NamedTuple):
    """A quote: its passage in the document's bytes, its span in that passage's text, and its
    text, verbatim."""

    byte_start: int
    byte_end: int
    start: int
    end: int
    anchor: str


class GoingConcernOracle(NamedTuple):
    """One recorded document's reading, written from its bytes under text rules version 1."""

    stem: str  # the company's recordings, tests/fixtures/edgar/warning_<stem>_...
    filing: str
    document: str
    outcome: str
    said_by: str | None
    byte_start: int  # the passage, in the document's bytes
    byte_end: int
    start: int  # the quote's span in the passage's text
    end: int
    anchor: str  # the quote, verbatim
    alleviation: Span | None


ORACLES: tuple[GoingConcernOracle, ...] = (
    GoingConcernOracle("agmh", "0001213900-19-008829", "f20f2018_agmgroupholdings.htm",
        "existing", "auditor_report", 985606, 1011976, 1961, 2154,
        "As discussed in Note 3 to the financial statements, the Company had incurred "
        "substantial losses during the year, which raises substantial doubt about its "
        "ability to continue as a going concern.",
        None),
    GoingConcernOracle("agmh", "0001213900-20-012477", "f20f2019_agmgroupholdings.htm",
        "existing", "auditor_report", 967441, 994194, 4958, 5151,
        "As discussed in Note 3 to the financial statements, the Company had incurred "
        "substantial losses during the year, which raises substantial doubt about its "
        "ability to continue as a going concern.",
        None),
    GoingConcernOracle("agmh", "0001213900-21-022596", "f20f2020_agmgrouphold.htm",
        "existing", "auditor_report", 794068, 815256, 2095, 2288,
        "As discussed in Note 3 to the financial statements, the Company had incurred "
        "substantial losses during the year, which raises substantial doubt about its "
        "ability to continue as a going concern.",
        None),
    GoingConcernOracle("agmh", "0001213900-21-050614", "ea147177ex99-2_agmgrouphold.htm",
        "existing", "company", 242833, 263373, 4726, 4859,
        "Our current operating results indicate that substantial doubt exists related "
        "to the Company\u2019s ability to continue as a going concern.",
        None),
    GoingConcernOracle("agmh", "0001213900-22-027279", "f20f2021_agmgrouphold.htm",
        "earlier_report", None, 1006474, 1033948, 4850, 5043,
        "As discussed in Note 3 to the financial statements, the Company had incurred "
        "substantial losses during the year, which raises substantial doubt about its "
        "ability to continue as a going concern.",
        None),
    GoingConcernOracle("agmh", "0001213900-23-085777", "f20f2022_agmgroup.htm",
        "earlier_report", None, 1066917, 1105835, 10427, 10620,
        "As discussed in Note 3 to the financial statements, the Company had incurred "
        "substantial losses during the year, which raises substantial doubt about its "
        "ability to continue as a going concern.",
        None),
    GoingConcernOracle("aixi", "0001213900-24-037684", "ea0204016-20f_xiaoicorp.htm",
        "existing", "auditor_report", 1723739, 1752145, 3284, 3384,
        "These conditions raise substantial doubt about the Company\u2019s ability to "
        "continue as a going concern.",
        None),
    GoingConcernOracle("aixi", "0001213900-25-044439", "ea0238811-20f_xiaoicorp.htm",
        "existing", "auditor_report", 1784393, 1812948, 3408, 3508,
        "These conditions raise substantial doubt about the Company\u2019s ability to "
        "continue as a going concern.",
        None),
    GoingConcernOracle("aixi", "0001213900-25-127126", "ea027107401ex99-2_xiao1.htm",
        "existing", "company", 61007, 81015, 5905, 6077,
        "However, there remains substantial doubt regarding our ability to continue as "
        "a going concern without additional financing or further improvements in "
        "operating performance.",
        None),
    GoingConcernOracle("aixi", "0001213900-26-057986", "ea0290336-20f_xiao.htm",
        "existing", "auditor_report", 2143878, 2173630, 3380, 3480,
        "These conditions raise substantial doubt about the Company\u2019s ability to "
        "continue as a going concern.",
        None),
    GoingConcernOracle("aixi", "0001213900-26-105823", "ea030679101ex99-2.htm",
        "existing", "company", 52645, 73997, 7636, 7808,
        "However, there remains substantial doubt regarding our ability to continue as "
        "a going concern without additional financing or further improvements in "
        "operating performance.",
        None),
    GoingConcernOracle("credit_suisse", "0001370368-16-000114", "a160324ar20f.htm",
        "no_doubt", None, 7478043, 7498802, 7243, 7540,
        "The amendments in ASU 2014-15 provide guidance in US GAAP about "
        "management\u2019s responsibility to evaluate whether there are conditions and "
        "events, considered in the aggregate, that raise substantial doubt about an "
        "entity\u2019s ability to continue as a going concern and to provide related "
        "disclosures in",
        None),
    GoingConcernOracle("credit_suisse", "0001370368-23-000042", "a230424q1er-ex99_1.htm",
        "hypothetical", None, 182205, 204187, 8805, 9098,
        "While Credit Suisse believes these conditions will be satisfied and that the "
        "merger will be successfully consummated, if the merger were not to be "
        "completed, our financial viability could be jeopardized, which would raise "
        "substantial doubt regarding our ability to continue as a going concern.",
        None),
    GoingConcernOracle("lotus", "0001104659-24-050028", "lot-20231231x20f.htm",
        "existing", "auditor_report", 3797243, 3818328, 1954, 2249,
        "As discussed in Note 2(a) to the consolidated and combined financial "
        "statements, the Company has incurred losses since its inception and has an "
        "accumulated deficit, net current liabilities, and net cash used in operating "
        "activities that raise substantial doubt about its ability to continue as a",
        None),
    GoingConcernOracle("lotus", "0001410578-25-001020", "lot-20241231x20f.htm",
        "existing", "auditor_report", 3546436, 3567543, 1876, 2171,
        "As discussed in Note 2(a) to the consolidated and combined financial "
        "statements, the Company has incurred losses since its inception and has an "
        "accumulated deficit, net current liabilities, and net cash used in operating "
        "activities that raise substantial doubt about its ability to continue as a",
        None),
    GoingConcernOracle("lotus", "0001410578-25-002021", "lot-20250911xex99d1.htm",
        "existing", "company", 1143923, 1164319, 3991, 4084,
        "However, substantial doubt about the Company\u2019s ability to continue as a "
        "going concern exists.",
        None),
    GoingConcernOracle("lotus", "0001104659-25-125648", "tm2534570d1_6k.htm",
        "earlier_report", None, 0, 16148, 1628, 1921,
        "31, 2024 and 2023, contained a separate paragraph stating that \u201cthe "
        "Company has incurred losses since its inception and has an accumulated "
        "deficit, net current liabilities, and net cash used in operating activities "
        "that raise substantial doubt about its ability to continue as a going concern.",
        None),
    GoingConcernOracle("lotus", "0001104659-26-050310", "lot-20251231x20f.htm",
        "existing", "auditor_report", 3208951, 3236934, 2253, 2353,
        "These conditions raise substantial doubt about the Company\u2019s ability to "
        "continue as a going concern.",
        None),
    GoingConcernOracle("lotus", "0001104659-26-107484", "lot-20260914xex99.htm",
        "existing", "company", 1111547, 1131973, 3389, 3482,
        "However, substantial doubt about the Company\u2019s ability to continue as a "
        "going concern exists.",
        None),
    GoingConcernOracle("luckin", "0001104659-21-117647", "a21-22184_320f.htm",
        "no_doubt", None, 3361826, 3381859, 5314, 5502,
        "d) Considering the potential bankruptcy of Borgward as reported in the media "
        "and the numerous lawsuits against Borgward, its ability to make repayment to "
        "the Group is in substantial doubt.",
        None),
    GoingConcernOracle("luckin", "0001104659-22-045671", "lk-20211231x20f.htm",
        "no_doubt", None, 3913966, 3952910, 4795, 5081,
        "The Gorup estimates that it will not be able to collect all or part of the "
        "monetary awards because Borgward\u2019s willingness and ability to make "
        "repayment to the Group is in substantial doubt, due to the reported bankruptcy "
        "of Borgward and the numerous lawsuits against Borgward (see below",
        None),
    GoingConcernOracle("ddc", "0001213900-24-074501", "ea0213040-6k_ddcenter.htm",
        "earlier_report", None, 0, 16278, 2100, 2390,
        "As discussed in note 2(a) to the consolidated financial statements, the "
        "Company has incurred a loss from operations, had net cash used in operating "
        "activities, net current liabilities and an accumulated deficit, that raise "
        "substantial doubt about its ability to continue as a going concern.",
        None),
    GoingConcernOracle("ddc", "0001213900-24-099916", "ea022176801ex99-1_ddcenter.htm",
        "existing", "company", 829249, 849342, 3467, 3560,
        "However, substantial doubt about the Company\u2019s ability to continue as a "
        "going concern exists.",
        None),
    GoingConcernOracle("ddc", "0001213900-25-007160", "ea0208402-20f_ddcenter.htm",
        "existing", "auditor_report", 1102241, 1124075, 2363, 2524,
        "As of December 31, 2023, the Company had an accumulated deficit of RMB1.6 "
        "billion, that raise substantial doubt about its ability to continue as a going "
        "concern.",
        None),
    GoingConcernOracle("ddc", "0001213900-25-043916", "ea0241193-20f_ddcenter.htm",
        "existing", "auditor_report", 1096250, 1117558, 2651, 2813,
        "As of December 31, 2024, the Company had an accumulated deficit of RMB1.81 "
        "billion, that raise substantial doubt about its ability to continue as a going "
        "concern.",
        None),
    GoingConcernOracle("ddc", "0001213900-26-045881", "ea0285722-20f_ddcenter.htm",
        "existing", "auditor_report", 1373971, 1395372, 2387, 2551,
        "As of December 31, 2025, the Company had an accumulated deficit of RMB2.17 "
        "billion, which raises substantial doubt about its ability to continue as a "
        "going concern.",
        None),
    GoingConcernOracle("trans_american", "0001683168-24-004606", "transaqua_i10k-123123.htm",
        "existing", "auditor_report", 504564, 533101, 2202, 2492,
        "As discussed in Note 11 to the consolidated financial statements, the Company "
        "is a development stage company because its principal operations have "
        "commenced, but there has been no significant revenue therefrom which raises "
        "substantial doubt about its ability to continue as a going concern.",
        None),
    GoingConcernOracle("trans_american", "0001683168-25-005173", "transamaqua_i10k-123124.htm",
        "existing", "auditor_report", 420091, 461176, 2480, 2575,
        "These factors raise substantial doubt about the Company ability to continue as "
        "a going concern.",
        None),
    GoingConcernOracle("lcaa", "0001104659-22-038845", "lcaau-20211231x10k.htm",
        "existing", "company", 112671, 132902, 3299, 3389,
        "There is substantial doubt as to our ability to continue as a going concern in "
        "its report.",
        Span(572316, 592682, 6836, 7134,
            "there is substantial doubt about the Company\u2019s ability to continue as a "
            "going concern, however, the Company has obtained commitment from the Sponsor "
            "to fund any working capital needs of the Company at least one year from the "
            "issuance of these financial statements, alleviating the substantial doubt")),
    GoingConcernOracle("lcaa", "0001104659-23-040151", "lcaau-20221231x10k.htm",
        "existing", "auditor_report", 882335, 903977, 2090, 2190,
        "These conditions raise substantial doubt about the Company's ability to "
        "continue as a going concern.",
        None),
)  # fmt: skip
