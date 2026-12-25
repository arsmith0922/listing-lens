"""What the 13 covers and the 11 corporate-structure sections say of a VIE structure (D98), read
from each document and written by hand before any code looked for it: the answer and the words that
state it, or that the section does not say. AGM Group and Lafayette list no corporate structure.
The words are the document's own, with every run of whitespace as one space. The answer is about
the company itself on the date of its prospectus, so words about other companies are none, and
neither are DDC's sentences in the present tense about contracts that a later sentence ends."""

from __future__ import annotations

from typing import Final, Literal, NamedTuple

from tests.reading_oracles import (
    AACG,
    AGMH,
    AIXI,
    CNFINANCE,
    CNFINANCE_F1,
    DDC,
    DDC_F1,
    FITNESS,
    GUITAR,
    HACKER,
    JINGRUI,
    LAFAYETTE,
    LUCKIN,
)

Answer = Literal["uses_one", "ended", "has_none"]


class Vie(NamedTuple):
    answer: Answer
    quote: str


class Structure(NamedTuple):
    """One document: what each section says, None when it does not, and the company's answer."""

    cover: Vie | None
    structure: Vie | None
    company: Answer | None
    listed: bool = True  # whether the contents list a corporate structure


SILENT: Final = Structure(None, None, None)
_DDC = Structure(  # two sets of contracts, and each section says that both ended
    Vie(
        "ended",
        "As of August 2023, all such contractual arrangements with regard to the Mengwei VIE have "
        "been terminated.",
    ),
    Vie(
        "ended",
        "As of August 19, 2023, all contractual arrangements with regard to the Mengwei VIE have "
        "been terminated.",
    ),
    "ended",
)
STRUCTURES: Final[dict[str, Structure]] = {
    AACG: Structure(
        None,
        Vie("uses_one", "we are considered the primary beneficiary of ATA Online."),
        "uses_one",
    ),
    AGMH: Structure(None, None, None, listed=False),
    AIXI: Structure(
        Vie(
            "uses_one",
            "Xiao-I conducts a substantial majority of its operations through Shanghai Xiao-i "
            "Robot Technology Co., Ltd. (\u201cShanghai Xiao-i\u201d), a variable interest entity",
        ),
        Vie(
            "uses_one",
            "entered into a series of contractual arrangements with Shanghai Xiao-i and its "
            "shareholders whereby we were established as the primary beneficiary of Shanghai "
            "Xiao-i",
        ),
        "uses_one",
    ),
    CNFINANCE_F1: SILENT,
    CNFINANCE: SILENT,
    DDC_F1: _DDC,
    DDC: _DDC,
    FITNESS: Structure(
        Vie(
            "has_none",
            "we do not have any agreement or contract between the Company and any of its "
            "subsidiaries that are typically seen in a variable interest entity structure.",
        ),
        None,
        "has_none",
    ),
    GUITAR: Structure(
        Vie(
            "has_none",
            "We do not have, nor have we ever had, a variable interest entity (\u201cVIE\u201d) "
            "structure.",
        ),
        None,
        "has_none",
    ),
    HACKER: Structure(  # the cover speaks of other companies' and of its own direct ownership
        None,
        Vie("has_none", "there is no variable interest entity or other arrangements."),
        "has_none",
    ),
    JINGRUI: Structure(
        Vie(
            "uses_one",
            "We control and receive the economic benefits of the VIEs and the VIE Subsidiaries "
            "through certain contractual arrangements",
        ),
        Vie(
            "uses_one",
            "we control and receive the economic benefits of the VIEs\u2019 business operations "
            "through the VIE Agreements",
        ),
        "uses_one",
    ),
    LAFAYETTE: Structure(None, None, None, listed=False),
    LUCKIN: Structure(
        None,
        Vie(
            "uses_one",
            "We exercise effective control over our VIE through contractual arrangements among "
            "the Beijing WFOE, our VIE and its shareholders.",
        ),
        "uses_one",
    ),
}
# DDC's present tense, in both of its covers and in both of its structure sections: real words
# about control that the same section takes back later.
DDC_COVER_CONTROL: Final = (
    "exert control over and receive economic benefits from the VIEs through various contractual "
    "arrangements."
)
DDC_STRUCTURE_CONTROL: Final = (
    "These contractual arrangements enabled us to control those online stores"
)
