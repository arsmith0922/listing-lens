"""D94's hand oracles: which document the reader reads, written by hand from the raw rows of the
recorded submissions files (tests/fixtures/edgar/submissions_*.json), never computed by the code
under test. Each pick is a role, the filing's accession and the day the entry took effect (None
while in registration). Each filing's form, filing date and the file its row names are in ROWS,
as the row gives them."""

from __future__ import annotations

from typing import Final, NamedTuple

FP: Final = "final_prospectus"
RS: Final = "registration_statement"


class Pick(NamedTuple):
    role: str
    accession: str
    effective_on: str | None


# Every filing a pick names: its form, its filing date and its row's primaryDocument.
ROWS: Final[dict[str, tuple[str, str, str]]] = {
    "0001145549-08-000165": ("424B4", "2008-01-29", "h00839b4e424b4.htm"),
    "0001213900-18-002113": ("424B4", "2018-02-20", "f424b4022018_agmgroup.htm"),
    "0001213900-17-012457": ("F-1/A", "2017-11-21", "ff12017a7_agmgroup.htm"),
    "0001213900-23-019350": ("424B4", "2023-03-13", "f424b40323_xiaoicorp.htm"),
    "0001213900-23-017726": ("F-1/A", "2023-03-06", "ff12023a2_xiaoicorp.htm"),
    "0001213900-23-010711": ("F-1/A", "2023-02-13", "ff12023a1_xiaoicorp.htm"),
    "0001213900-22-081122": ("F-1", "2022-12-20", "ff12022_xiaoicorp.htm"),
    "0001047469-19-003174": ("424B4", "2019-05-17", "a2238747z424b4.htm"),
    "0001193125-18-320893": ("424B4", "2018-11-07", "d544187d424b4.htm"),
    "0001213900-23-088829": ("424B4", "2023-11-20", "f424b41123_ddc.htm"),
}

# Each company's entry registration, the one file number every pick of it rests on.
FILE_NUMBERS: Final[dict[str, str]] = {
    "aacg": "333-148512",
    "agmh": "333-218020",
    "aixi": "333-268889",
    "luckin": "333-230977",
    "cnfinance": "333-226126",
    "ddc": "333-272689",
}

# The six traditional IPOs on the tool day (2026-10-31): each its entry's 424B4, never a follow-on.
IPOS: Final[dict[str, Pick]] = {
    "aacg": Pick(FP, "0001145549-08-000165", "2008-01-28"),
    "agmh": Pick(FP, "0001213900-18-002113", "2017-11-22"),
    "aixi": Pick(FP, "0001213900-23-019350", "2023-03-08"),
    "luckin": Pick(FP, "0001047469-19-003174", "2019-05-16"),
    "cnfinance": Pick(FP, "0001193125-18-320893", "2018-11-06"),
    "ddc": Pick(FP, "0001213900-23-088829", "2023-11-16"),
}

# Xiao-I through its registration: drafts only, the F-1, each amendment, the EFFECT, the 424B4.
XIAO_I: Final[dict[str, Pick | None]] = {
    "2022-12-19": None,  # only the four drafts on 377-06267: no entry
    "2022-12-20": Pick(RS, "0001213900-22-081122", None),
    "2023-02-12": Pick(RS, "0001213900-22-081122", None),
    "2023-03-01": Pick(RS, "0001213900-23-010711", None),
    "2023-03-07": Pick(RS, "0001213900-23-017726", None),
    "2023-03-08": Pick(RS, "0001213900-23-017726", "2023-03-08"),
    "2023-03-12": Pick(RS, "0001213900-23-017726", "2023-03-08"),
    "2023-03-13": Pick(FP, "0001213900-23-019350", "2023-03-08"),
}

# AGM Group: Amendment No. 7 in registration, then effective, and through the 84 days from
# 2017-11-28 to 2018-02-19 when its 424B3 is the only prospectus filed (D78 counts no 424B3 for an
# offering), then the 424B4 of 2018-02-20.
AGM_GROUP: Final[dict[str, Pick]] = {
    "2017-11-21": Pick(RS, "0001213900-17-012457", None),
    "2017-11-22": Pick(RS, "0001213900-17-012457", "2017-11-22"),
    "2017-11-25": Pick(RS, "0001213900-17-012457", "2017-11-22"),
    "2017-11-28": Pick(RS, "0001213900-17-012457", "2017-11-22"),
    "2018-02-19": Pick(RS, "0001213900-17-012457", "2017-11-22"),
    "2018-02-20": Pick(FP, "0001213900-18-002113", "2017-11-22"),
}

# The reason each of the other recorded companies is not read on the tool day, as the tool
# answers it (D80, D86): the direct listings settled, Trans American left unsettled.
NOT_READ: Final[dict[str, str]] = {
    "coinbase": "route_not_read",
    "spotify": "route_not_read",
    "amplitude": "route_not_read",
    "trans_american": "not_settled",
    "lcaa": "route_not_read",
    "lotus": "route_not_read",
    "lucid": "route_not_read",
    "puda": "route_not_read",
    "ge": "no_entry",
    "credit_suisse": "no_entry",
}
