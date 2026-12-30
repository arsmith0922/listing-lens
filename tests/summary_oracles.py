"""What the summaries of the recorded prospectuses say of a VIE structure (D99). The ten hand
answers were read from the documents and written before any model was asked, and each quote is the
document's own characters with every run of whitespace as one space. The answer is about the company
itself on the date of its prospectus. For all 18 summaries, how code treats their words: whether it
asks the model at all, and whether it takes a silence."""

from __future__ import annotations

from typing import Final, Literal

from tests.reading_oracles_vie import Vie

SUMMARIES: Final[dict[str, Vie]] = {
    "aacg": Vie(
        "uses_one",
        "we operate the online portion of our test preparation solutions business through a series "
        "of contractual arrangements",
    ),
    "aixi": Vie(
        "uses_one",
        "Xiao-I is the primary beneficiary of the VIE, for accounting purposes, based upon such "
        "contractual arrangements.",
    ),
    "fitness_fanatics": Vie(
        "has_none", "we have not established any VIE structure in Mainland China."
    ),
    "guitar_group": Vie(
        "has_none",
        "we currently do not have, nor do we currently intend to establish, any subsidiary nor "
        "plan to enter into any contractual arrangements to establish a VIE structure with any "
        "entity in the PRC",
    ),
    "hacker_interstellar": Vie(
        "has_none", "there is no variable interest entity or other arrangements."
    ),
    "jingrui": Vie(
        "uses_one",
        "We receive the economic benefits of the VIEs and the VIE Subsidiaries, through the VIE "
        "Agreements.",
    ),
    "luckin": Vie(
        "uses_one",
        "due to our having effective control over, and our being the primary beneficiary of, such "
        "entity.",
    ),
    "xiangtai": Vie(  # the two marks are the document's own curly ones
        "uses_one",
        "a PRC company and a variable interest entity (\u201cVIE\u201d) contractually controlled "
        "by Xiangtai WFOE.",
    ),
    "nip_group": Vie(
        "ended",
        "the contractual arrangements were terminated and currently we do not have any VIE in "
        "China.",
    ),
    "pony_ai": Vie(
        "ended",
        "We terminated the contractual arrangements among our former WFOEs, the former VIEs and "
        "their respective nominee shareholders",
    ),
}

# no_words: neither a name of the structure nor a word of control, so the model is not asked.
# speaks, denies: asked, and a silence is not believed. The first that holds. The four that write of
# an end, both of DDC's, NIP Group's and Pony AI's, speak as well. A summary with another name or
# word of control is asked about too, and its silence is taken. No recorded one is of that kind, so
# its sentences stand in the tests.
Words = Literal["no_words", "speaks", "denies"]
WORDS: Final[dict[str, Words]] = {
    "aacg": "speaks",
    "agmh": "no_words",
    "aixi": "speaks",
    "cnfinance_f1": "no_words",
    "cnfinance_424b4": "no_words",
    "ddc_f1": "speaks",
    "ddc_424b4": "speaks",
    "fitness_fanatics": "denies",
    "guitar_group": "denies",
    "hacker_interstellar": "denies",
    "jingrui": "speaks",
    "lafayette": "no_words",
    "luckin": "speaks",
    "xiangtai": "speaks",
    "nip_group": "speaks",
    "pony_ai": "speaks",
    "darkiris": "no_words",
    "spacex": "no_words",
}
TOO_LONG: Final = ("ddc_f1", "ddc_424b4")  # over the 120,000 characters that one section may have
