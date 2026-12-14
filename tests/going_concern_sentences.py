"""Every recorded sentence that holds "substantial doubt", in the documents the going-concern
search matched (D87), with the class it reads as, written from the recorded bytes before the
reader existed (R1): so that ruling 5b's "no recorded existing doubt read as hypothetical or
negated" is pinned sentence by sentence. Each is found by its document's filing, its passage's
first byte at the record margins and its first character in that passage's text. An existing
doubt says whose words it is in. Not one of the company's going-concern sentences: other."""

from __future__ import annotations

from typing import NamedTuple

AUDITOR, COMPANY = "auditor_report", "company"


class Sentence(NamedTuple):
    stem: str
    filing: str
    passage: int
    start: int
    kind: str  # existing, alleviated, hypothetical, negated, described, earlier_report,
    # heading or other
    said_by: str | None = None


SENTENCES: tuple[Sentence, ...] = (
    # AGM Group: JLKZ's reports, the definition (described) and the company's own notes.
    Sentence("agmh", "0001213900-19-008829", 985606, 1961, "existing", AUDITOR),
    Sentence("agmh", "0001213900-19-008829", 1325143, 7101, "described"),
    Sentence("agmh", "0001213900-19-008829", 1325143, 7418, "existing", COMPANY),
    Sentence("agmh", "0001213900-19-008829", 1325143, 7552, "other"),  # no going concern
    Sentence("agmh", "0001213900-20-012477", 967441, 4958, "existing", AUDITOR),
    Sentence("agmh", "0001213900-20-012477", 1195505, 6771, "described"),
    Sentence("agmh", "0001213900-20-012477", 1195505, 7088, "existing", COMPANY),
    Sentence("agmh", "0001213900-21-022596", 794068, 2095, "existing", AUDITOR),
    Sentence("agmh", "0001213900-21-022596", 1005044, 7467, "described"),
    Sentence("agmh", "0001213900-21-022596", 1005044, 7784, "existing", COMPANY),
    Sentence("agmh", "0001213900-21-050614", 242833, 4409, "described"),
    Sentence("agmh", "0001213900-21-050614", 242833, 4726, "existing", COMPANY),
    Sentence("agmh", "0001213900-22-027279", 1006474, 4850, "earlier_report"),
    Sentence("agmh", "0001213900-23-085777", 1066917, 10427, "earlier_report"),
    # Xiao-I: "cannot alleviate" is existing doubt (ruling 5a).
    Sentence("aixi", "0001213900-24-037684", 925375, 6617, "existing", COMPANY),
    Sentence("aixi", "0001213900-24-037684", 925375, 7424, "existing", COMPANY),
    Sentence("aixi", "0001213900-24-037684", 1723739, 3284, "existing", AUDITOR),
    Sentence("aixi", "0001213900-24-037684", 2172620, 2126, "existing", COMPANY),
    Sentence("aixi", "0001213900-25-044439", 916703, 8664, "existing", COMPANY),
    Sentence("aixi", "0001213900-25-044439", 916703, 9471, "existing", COMPANY),
    Sentence("aixi", "0001213900-25-044439", 1784393, 3408, "existing", AUDITOR),
    Sentence("aixi", "0001213900-25-044439", 2165618, 2272, "existing", COMPANY),
    Sentence("aixi", "0001213900-25-127126", 61007, 5905, "existing", COMPANY),
    Sentence("aixi", "0001213900-26-057986", 846681, 7176, "existing", COMPANY),
    Sentence("aixi", "0001213900-26-057986", 846681, 7986, "existing", COMPANY),
    Sentence("aixi", "0001213900-26-057986", 2143878, 3380, "existing", AUDITOR),
    Sentence("aixi", "0001213900-26-057986", 2143878, 7088, "earlier_report"),
    Sentence("aixi", "0001213900-26-057986", 2567544, 2291, "existing", COMPANY),
    Sentence("aixi", "0001213900-26-105823", 52645, 7636, "existing", COMPANY),
    # Credit Suisse: an entity's ability, and the merger's hypotheticals.
    Sentence("credit_suisse", "0001370368-16-000114", 7478043, 7243, "other"),
    Sentence("credit_suisse", "0001370368-23-000042", 182205, 7177, "hypothetical"),
    Sentence("credit_suisse", "0001370368-23-000042", 182205, 8805, "hypothetical"),
    # Lotus: Item 16F and the 6-K quote KPMG's report, an earlier report.
    Sentence("lotus", "0001104659-24-050028", 1883965, 6115, "existing", COMPANY),
    Sentence("lotus", "0001104659-24-050028", 3797243, 1954, "existing", AUDITOR),
    Sentence("lotus", "0001104659-24-050028", 5215496, 1521, "existing", COMPANY),
    Sentence("lotus", "0001410578-25-001020", 1559388, 6163, "existing", COMPANY),
    Sentence("lotus", "0001410578-25-001020", 3546436, 1876, "existing", AUDITOR),
    Sentence("lotus", "0001410578-25-001020", 5037164, 1367, "existing", COMPANY),
    Sentence("lotus", "0001410578-25-002021", 1143923, 3991, "existing", COMPANY),
    Sentence("lotus", "0001104659-25-125648", 0, 1194, "earlier_report"),
    Sentence("lotus", "0001104659-26-050310", 1212162, 6155, "existing", COMPANY),
    Sentence("lotus", "0001104659-26-050310", 3036516, 1929, "earlier_report"),
    Sentence("lotus", "0001104659-26-050310", 3208951, 2253, "existing", AUDITOR),
    Sentence("lotus", "0001104659-26-050310", 3208951, 5633, "earlier_report"),
    Sentence("lotus", "0001104659-26-050310", 4684911, 1432, "existing", COMPANY),
    Sentence("lotus", "0001104659-26-107484", 1111547, 3389, "existing", COMPANY),
    # Luckin: doubts about others' ability to pay, none about its own going concern (R5).
    Sentence("luckin", "0001104659-21-117647", 3361826, 5314, "other"),
    Sentence("luckin", "0001104659-22-045671", 3913966, 4795, "other"),
    Sentence("luckin", "0001104659-22-045671", 3913966, 9129, "other"),
    Sentence("luckin", "0001104659-22-045671", 3913966, 10810, "other"),
    # DDC: Item 16F and the 6-K quote KPMG's report, then Enrome's and the company's own.
    Sentence("ddc", "0001213900-24-074501", 0, 2100, "earlier_report"),
    Sentence("ddc", "0001213900-24-099916", 829249, 3467, "existing", COMPANY),
    Sentence("ddc", "0001213900-25-007160", 1057495, 3252, "earlier_report"),
    Sentence("ddc", "0001213900-25-007160", 1102241, 2363, "existing", AUDITOR),
    Sentence("ddc", "0001213900-25-007160", 2145341, 3332, "existing", COMPANY),
    Sentence("ddc", "0001213900-25-043916", 1048326, 3252, "earlier_report"),
    Sentence("ddc", "0001213900-25-043916", 1096250, 2651, "existing", AUDITOR),
    Sentence("ddc", "0001213900-25-043916", 1773015, 3332, "existing", COMPANY),
    Sentence("ddc", "0001213900-26-045881", 1321932, 2735, "earlier_report"),
    Sentence("ddc", "0001213900-26-045881", 1373971, 2387, "existing", AUDITOR),
    Sentence("ddc", "0001213900-26-045881", 2053338, 4112, "existing", COMPANY),
    # Trans American: the heading never counts, and the predecessor's report is earlier.
    Sentence("trans_american", "0001683168-24-004606", 504564, 1995, "heading"),
    Sentence("trans_american", "0001683168-24-004606", 504564, 2202, "existing", AUDITOR),
    Sentence("trans_american", "0001683168-24-004606", 504564, 5631, "existing", AUDITOR),
    Sentence("trans_american", "0001683168-24-004606", 504564, 6743, "existing", AUDITOR),
    Sentence("trans_american", "0001683168-25-005173", 420091, 2480, "existing", AUDITOR),
    Sentence("trans_american", "0001683168-25-005173", 420091, 5478, "existing", AUDITOR),
    Sentence("trans_american", "0001683168-25-005173", 420091, 7861, "heading"),
    Sentence("trans_american", "0001683168-25-005173", 420091, 8068, "earlier_report"),
    Sentence("trans_american", "0001683168-25-005173", 420091, 11497, "earlier_report"),
    Sentence("trans_american", "0001683168-25-005173", 420091, 12609, "earlier_report"),
    # L Catterton: the company's doubt, alleviated in its MD&A and notes (R6), and Marcum's.
    Sentence("lcaa", "0001104659-22-038845", 112671, 3297, "existing", COMPANY),
    Sentence("lcaa", "0001104659-22-038845", 296931, 8393, "existing", COMPANY),
    Sentence("lcaa", "0001104659-22-038845", 296931, 8948, "existing", COMPANY),
    Sentence("lcaa", "0001104659-22-038845", 572316, 6786, "alleviated"),
    Sentence("lcaa", "0001104659-22-038845", 986020, 8479, "alleviated"),
    Sentence("lcaa", "0001104659-23-040151", 149071, 3297, "existing", COMPANY),
    Sentence("lcaa", "0001104659-23-040151", 359851, 8394, "existing", COMPANY),
    Sentence("lcaa", "0001104659-23-040151", 359851, 8949, "existing", COMPANY),
    Sentence("lcaa", "0001104659-23-040151", 637369, 8090, "existing", COMPANY),
    Sentence("lcaa", "0001104659-23-040151", 882335, 2090, "existing", AUDITOR),
    Sentence("lcaa", "0001104659-23-040151", 1235323, 5267, "existing", COMPANY),
)
