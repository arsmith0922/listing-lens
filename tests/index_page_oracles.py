"""Hand oracles for the 39 recorded index pages: D95's 21 (reading_indexpage_*) and D97's 18
(statement_indexpage_*, both in tests/fixtures/edgar/), copied by hand from each page's own rows,
never from the parser. Each page is named by its stem and accession, and PAGES gives its file.
FORMS gives the filing's form as its record's row gives it and how many numbered rows the page
lists in both tables, read at its last numbered row. CGL has no recorded record, so its two forms
are the ones its pages give. FIRST gives the first row, at line 102, or at line 105 on the four
pages with a Data Files table. The rest are the rows that test a reading rule."""

from __future__ import annotations

from typing import Final, NamedTuple


class Row(NamedTuple):
    sequence: int
    document_type: str
    filename: str
    description: str | None


_F1A, _REG = "F-1/A", "REGISTRATION STATEMENT"
_READING: Final[dict[str, tuple[str, int]]] = {
    "aacg_0001145549-08-000165": ("424B4", 12),  # last numbered row at line 179
    "agmh_0001213900-18-002113": ("424B4", 5),  # line 130
    "aixi_0001213900-23-019350": ("424B4", 27),  # line 284
    "cnfinance_0001193125-18-317180": (_F1A, 3),  # line 116
    "cnfinance_0001193125-18-318460": (_F1A, 77),  # line 634
    "cnfinance_0001193125-18-320893": ("424B4", 74),  # line 613
    "ddc_0001213900-23-087762": (_F1A, 46),  # line 417
    "ddc_0001213900-23-088829": ("424B4", 34),  # line 333
    "guitar_group_0001185185-26-005201": ("F-1", 45),  # line 441, 56 in the Data Files table
    "guitar_group_0001185185-26-005604": (_F1A, 23),  # line 256
    "hacker_interstellar_0001213900-26-015852": ("F-1", 47),  # line 455, 58 in Data Files
    "hacker_interstellar_0001213900-26-054761": (_F1A, 15),  # line 200
    "hacker_interstellar_0001213900-26-068442": (_F1A, 15),  # line 200
    "hacker_interstellar_0001213900-26-074553": (_F1A, 11),  # line 172
    "hacker_interstellar_0001213900-26-102806": (_F1A, 11),  # line 172
    "hacker_interstellar_0001213900-26-113199": (_F1A, 11),  # line 172
    "hacker_interstellar_0001213900-26-128116": (_F1A, 12),  # line 179
    "jingrui_wang_pu_0001104659-26-105582": ("F-1", 69),  # line 609, 81 in Data Files
    "jingrui_wang_pu_0001104659-26-125497": (_F1A, 39),  # line 368
    "jingrui_wang_pu_9999999997-26-001188": ("SEC STAFF ACTION", 1),  # line 102
    "luckin_0001047469-19-003174": ("424B4", 18),  # line 221
}
_STATEMENT: Final[dict[str, tuple[str, int]]] = {
    "aacg_0001145549-08-000147": (_F1A, 16),  # last numbered row at line 207
    "agmh_0001213900-17-012457": (_F1A, 5),  # line 130
    "aixi_0001213900-23-017726": (_F1A, 27),  # line 284
    "amplitude_0001193125-21-271522": ("S-1/A", 46),  # line 417
    "amplitude_0001193125-21-284799": ("424B4", 42),  # line 389
    "cgl_0001493152-26-011571": (_F1A, 8),  # line 151
    "cgl_0001493152-26-017168": (_F1A, 14),  # line 193
    "cnfinance_0001193125-18-314099": (_F1A, 87),  # line 704
    "coinbase_0001628280-21-005373": ("S-1/A", 37),  # line 354
    "coinbase_0001628280-21-006850": ("424B4", 35),  # line 340
    "fitness_fanatics_0001493152-26-038172": ("F-1", 43),  # line 427, 55 in Data Files
    "fitness_fanatics_0001493152-26-043668": (_F1A, 59),  # line 508
    "fitness_fanatics_0001493152-26-049736": (_F1A, 121),  # line 942
    "fitness_fanatics_0001493152-26-053883": (_F1A, 4),  # line 123
    "luckin_0001047469-19-002872": (_F1A, 24),  # line 263
    "spotify_0001193125-18-092759": (_F1A, 37),  # line 354
    "spotify_0001193125-18-105231": ("424B4", 36),  # line 347
    "trans_american_0001683168-24-000829": ("S-1/A", 9),  # line 158
}
FORMS: Final = {**_READING, **_STATEMENT}
PAGES: Final[dict[str, str]] = {
    **{key: f"reading_indexpage_{key}.htm" for key in _READING},
    **{key: f"statement_indexpage_{key}.htm" for key in _STATEMENT},
}
FIRST: Final[dict[str, Row]] = {
    "aacg_0001145549-08-000165": Row(1, "424B4", "h00839b4e424b4.htm", "ATA INC."),
    "agmh_0001213900-18-002113": Row(
        1, "424B4", "f424b4022018_agmgroup.htm", "PROSPECTUS SUPPLEMENT"
    ),
    "aixi_0001213900-23-019350": Row(1, "424B4", "f424b40323_xiaoicorp.htm", "PROSPECTUS"),
    "cnfinance_0001193125-18-317180": Row(
        1, _F1A, "d544187df1a.htm", "AMENDMENT NO. 4 TO FORM F-1"
    ),
    "cnfinance_0001193125-18-318460": Row(
        1, _F1A, "d544187df1a.htm", "AMENDMENT NO. 5 TO FORM F-1"
    ),
    "cnfinance_0001193125-18-320893": Row(1, "424B4", "d544187d424b4.htm", "424(B)(4)"),
    "ddc_0001213900-23-087762": Row(1, _F1A, "ff12023a7_ddc.htm", _REG),
    "ddc_0001213900-23-088829": Row(1, "424B4", "f424b41123_ddc.htm", "PROSPECTUS"),
    "guitar_group_0001185185-26-005201": Row(1, "F-1", "guitarf1102726.htm", "FORM F-1"),
    "guitar_group_0001185185-26-005604": Row(1, _F1A, "guitarf1a1111726.htm", "FORM F-1/A"),
    "hacker_interstellar_0001213900-26-015852": Row(1, "F-1", "ea0243202-08.htm", _REG),
    "hacker_interstellar_0001213900-26-054761": Row(1, _F1A, "ea0243202-10.htm", _REG),
    "hacker_interstellar_0001213900-26-068442": Row(1, _F1A, "ea0243202-12.htm", _REG),
    "hacker_interstellar_0001213900-26-074553": Row(1, _F1A, "ea0243202-15.htm", _REG),
    "hacker_interstellar_0001213900-26-102806": Row(1, _F1A, "ea0243202-19.htm", _REG),
    "hacker_interstellar_0001213900-26-113199": Row(1, _F1A, "ea0243202-20.htm", _REG),
    "hacker_interstellar_0001213900-26-128116": Row(1, _F1A, "ea0243202-22.htm", _REG),
    "jingrui_wang_pu_0001104659-26-105582": Row(1, "F-1", "tm2611036d1_f1.htm", "F-1"),
    "jingrui_wang_pu_0001104659-26-125497": Row(1, _F1A, "tm2611036d2_f1a.htm", "F-1/A"),
    # The staff action: its one document is typed ORDER, not its form, and its description cell
    # is empty.
    "jingrui_wang_pu_9999999997-26-001188": Row(1, "ORDER", "filename1.pdf", None),
    "luckin_0001047469-19-003174": Row(1, "424B4", "a2238747z424b4.htm", "424B4"),
    # D97's 18.
    "aacg_0001145549-08-000147": Row(1, _F1A, "h00839a2fv1za.htm", "ATA INC."),
    "agmh_0001213900-17-012457": Row(
        1, _F1A, "ff12017a7_agmgroup.htm", "AMENDMENT NO. 7 TO FORM F-1"
    ),
    "aixi_0001213900-23-017726": Row(1, _F1A, "ff12023a2_xiaoicorp.htm", _REG),
    "amplitude_0001193125-21-271522": Row(1, "S-1/A", "d143868ds1a.htm", "S-1/A"),
    "amplitude_0001193125-21-284799": Row(1, "424B4", "d143868d424b4.htm", "424B4"),
    "cgl_0001493152-26-011571": Row(1, _F1A, "formf-1a.htm", "F-1/A"),
    "cgl_0001493152-26-017168": Row(1, _F1A, "formf-1a.htm", "F-1/A"),
    "cnfinance_0001193125-18-314099": Row(
        1, _F1A, "d544187df1a.htm", "AMENDMENT NO. 3 TO FORM F-1"
    ),
    "coinbase_0001628280-21-005373": Row(1, "S-1/A", "coinbaseglobalincs-1a2.htm", "S-1/A"),
    "coinbase_0001628280-21-006850": Row(1, "424B4", "coinbaseglobalinc424b.htm", "424B4"),
    "fitness_fanatics_0001493152-26-038172": Row(1, "F-1", "formf-1.htm", "F-1"),
    "fitness_fanatics_0001493152-26-043668": Row(1, _F1A, "formf-1a.htm", "F-1/A"),
    "fitness_fanatics_0001493152-26-049736": Row(1, _F1A, "formf-1a.htm", "F-1/A"),
    "fitness_fanatics_0001493152-26-053883": Row(1, _F1A, "formf-1a.htm", "F-1/A"),
    "luckin_0001047469-19-002872": Row(1, _F1A, "a2238583zf-1a.htm", "F-1/A"),
    "spotify_0001193125-18-092759": Row(1, _F1A, "d494294df1a.htm", "AMENDMENT NO. 3 TO FORM F-1"),
    "spotify_0001193125-18-105231": Row(1, "424B4", "d494294d424b4.htm", "424B4"),
    "trans_american_0001683168-24-000829": Row(
        1, "S-1/A", "transamaqua_s1a4.htm", "FORM S-1 AMENDMENT 4"
    ),
}

# ATA's 2008 424B4, whose header page is 404: every row, lines 102 to 179.
ATA: Final[tuple[Row, ...]] = (
    Row(1, "424B4", "h00839b4e424b4.htm", "ATA INC."),
    Row(2, "GRAPHIC", "h00839b4h0083900.gif", "GRAPHIC"),
    Row(3, "GRAPHIC", "h00839b4h0083926.gif", "GRAPHIC"),
    Row(4, "GRAPHIC", "h00839b4h0083901.gif", "GRAPHIC"),
    Row(5, "GRAPHIC", "h00839b4h0083922.gif", "GRAPHIC"),
    Row(6, "GRAPHIC", "h00839b4h0083925.gif", "GRAPHIC"),
    Row(7, "GRAPHIC", "h00839b4h0083915.gif", "GRAPHIC"),
    Row(8, "GRAPHIC", "h00839b4h0083920.gif", "GRAPHIC"),
    Row(9, "GRAPHIC", "h00839b4h0083913.gif", "GRAPHIC"),
    Row(10, "GRAPHIC", "h00839b4h0083921.gif", "GRAPHIC"),
    Row(11, "GRAPHIC", "h00839b4h0083928.gif", "GRAPHIC"),
    Row(12, "GRAPHIC", "h00839b4h0083927.gif", "GRAPHIC"),
)

# Each Data Files row, the last in its page's list: its description holds a <b> element.
_EXTRACTED = "EXTRACTED XBRL INSTANCE DOCUMENT"
DATA_FILES: Final[dict[str, Row]] = {
    "fitness_fanatics_0001493152-26-038172": Row(55, "XML", "ex107_htm.xml", _EXTRACTED),
    "guitar_group_0001185185-26-005201": Row(56, "XML", "guitarex-fee_htm.xml", _EXTRACTED),
    "hacker_interstellar_0001213900-26-015852": Row(
        58, "XML", "ea024320208ex-fee_hacker_htm.xml", _EXTRACTED
    ),
    "jingrui_wang_pu_0001104659-26-105582": Row(
        81, "XML", "tm2611036d1_ex-filingfees_htm.xml", _EXTRACTED
    ),
}

# Each fee exhibit, whose document cell holds an /ix?doc= link and an iXBRL span after it (lines
# 170, 245, 252 and 322). Hacker Interstellar's record names its own as the F-1's primary document.
_FEES = "EX-FILING FEES"
FEES: Final[dict[str, Row]] = {
    "fitness_fanatics_0001493152-26-038172": Row(10, _FEES, "ex107.htm", _FEES),
    "guitar_group_0001185185-26-005201": Row(21, _FEES, "guitarex-fee.htm", "EXHIBIT 107"),
    "hacker_interstellar_0001213900-26-015852": Row(
        22, _FEES, "ea024320208ex-fee_hacker.htm", "FILING FEE TABLE"
    ),
    "jingrui_wang_pu_0001104659-26-105582": Row(32, _FEES, "tm2611036d1_ex-filingfees.htm", _FEES),
}

# Two rows of Hacker Interstellar's F-1 page (lines 133 and 238) whose descriptions hold "&amp;",
# the first also a trailing comma and space.
AMPERSANDS: Final[tuple[Row, ...]] = (
    Row(
        5,
        "EX-5.1",
        "ea024320208ex5-1_hacker.htm",
        "OPINION OF HARNEY WESTWOOD & RIEGELS, CAYMAN ISLANDS COUNSEL OF THE REGISTRANT,",
    ),
    Row(
        20,
        "EX-99.9",
        "ea024320208ex99-9_hacker.htm",
        "OPINION OF CHEN & LEE LAW OFFICE, HONG KONG COUNSEL OF THE REGISTRANT",
    ),
)
