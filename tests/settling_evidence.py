"""The evidence for the sixth calibrated phrase (D97), written from the recorded bytes as the
settling oracles are, never from the reader: Lafayette Energy's latest statement, whose cover uses
it once. The 18 recordings of the settling oracles hold it nowhere, so without this window it would
be provisional."""

from __future__ import annotations

from typing import Final

from listinglens.domain.pathway import Pathway
from tests.settling_oracles import FIRM_IPO, OFFERING, Document, Match, Ruled

LAFAYETTE_WINDOW: Final = "abandonment_lafayette_energy_0001654954-25-003034_lafa_s1a.htm"
# An offering's candidates, a traditional IPO: 2,500,000 new shares, sold by underwriters.
LAFAYETTE_RULED: Final = Ruled(1936031, OFFERING, Pathway.TRADITIONAL_IPO, (FIRM_IPO,))
LAFAYETTE: Final = Document(
    "lafayette_energy",
    "0001654954-25-003034",
    "lafa_s1a.htm",
    (
        Match(
            4174,
            "This is a firm commitment initial public offering",
            4174,
            "This is a firm commitment initial public offering of 2,500,000 shares of common stock "
            "of Lafayette Energy Corp. Prior to this offering, there has been no public market for "
            "our common stock.",
        ),
    ),
)
