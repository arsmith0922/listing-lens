"""The six recorded Form 25s as read (D81), written by hand from the recorded bytes and approved in
D81's oracle addendum, never from the code: for each, the document read, every class with its kind
and its quote, the box marked with its quote, and the effect. A quote is pinned by its text, which
occurs exactly once in the document's text; its offset is taken from that one occurrence."""

from __future__ import annotations

from typing import NamedTuple

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.removal import Effect, Provision, SecurityClass


class Oracle(NamedTuple):
    fixture: str  # the recorded file under tests/fixtures/edgar
    document: str  # the raw primary document, as the index lists it
    cik: Cik
    accession: AccessionNumber
    effect: Effect
    classes: tuple[tuple[SecurityClass, str], ...]
    provision: tuple[Provision, str]


def _oracle(
    fixture: str,
    document: str,
    cik: int,
    accession: str,
    effect: Effect,
    classes: tuple[tuple[SecurityClass, str], ...],
    provision: tuple[Provision, str],
) -> Oracle:
    return Oracle(
        fixture,
        document,
        Cik.parse(cik),
        AccessionNumber.parse(accession),
        effect,
        classes,
        provision,
    )


LUCID_UNITS = (
    "Units, consisting of one share of Class A Common Stock and one-fifth of one Warrant, whereby "
    "each whole Warrant entitles the holder thereof to purchase one share of Class A Common Stock "
    "at an exercise price of $11.50 per share of Class A Common Stock"
)
LUCID_WARRANTS = (
    "Warrants, each exercisable for one share of Class A Common Stock at an exercise price of "
    "$11.50 per share"
)
LUCID_BOX = (
    "x Pursuant to 17 CFR 240.12d2-2(c), the Issuer has complied with the rules of the Exchange "
    "and the requirements of 17 CFR 240.12d2-2(c) governing the voluntary withdrawal of the class "
    "of securities from listing and registration on the Exchange."
)
ORACLES = {
    # Lucid's own, to the NYSE: D79's exchange transfer, which the tool never fetches. Its second
    # class line holds the Warrants and the Units, split at its elements (D81's ruling 6).
    "lucid_25": _oracle(
        "form25_lucid_25.htm",
        "tm2120294d7_25.htm",
        1811210,
        "0001104659-21-095409",
        "delisting",
        (
            ("common_equity", "Class A Common Stock, par value $0.0001"),
            ("warrants", LUCID_WARRANTS),
            ("units", LUCID_UNITS),
        ),
        ("12d2-2(c)", LUCID_BOX),
    ),
    "lucid_25nse": _oracle(
        "form25_lucid_25nse.xml",
        "primary_doc.xml",
        1811210,
        "0001354457-21-001150",
        "class_removal",
        (("warrants", "warrant"),),
        ("12d2-2(a)(2)", "17 CFR 240.12d2-2(a)(2)"),
    ),
    "lcaa_25nse": _oracle(
        "form25_lcaa_25nse.xml",
        "primary_doc.xml",
        1841024,
        "0001354457-24-000106",
        "delisting",
        (
            ("common_equity", "Class A Ordinary Shares"),
            ("warrants", "warrants"),
            ("units", "units"),
        ),
        ("12d2-2(a)(3)", "17 CFR 240.12d2-2(a)(3)"),
    ),
    "luckin_25nse": _oracle(
        "form25_luckin_25nse.xml",
        "primary_doc.xml",
        1767582,
        "0001354457-20-000301",
        "delisting",
        (("common_equity", "American Depositary Shares"),),
        ("12d2-2(b)", "17 CFR 240.12d2-2(b)"),
    ),
    "puda_25nse": _oracle(
        "form25_puda_25nse.xml",
        "primary_doc.xml",
        1162747,
        "0001143313-11-000114",
        "delisting",
        (("common_equity", "Common Stock, $0.001 Par Value"),),
        ("12d2-2(b)", "17 CFR 240.12d2-2(b)"),
    ),
    "credit_suisse_25nse": _oracle(
        "form25_credit_suisse_25nse.xml",
        "primary_doc.xml",
        1053092,
        "0001143362-23-000495",
        "class_removal",
        (
            (
                "notes",
                "Credit Suisse S&P MLP Index Exchange Traded Notes (ETNs) due December 4, 2034",
            ),
        ),
        ("12d2-2(a)(1)", "17 CFR 240.12d2-2(a)(1)"),
    ),
}
# The quotes' lengths as the addendum gave them.
LENGTHS = {
    "Class A Common Stock, par value $0.0001": 39,
    LUCID_WARRANTS: 105,
    LUCID_UNITS: 250,
    LUCID_BOX: 244,
    "Credit Suisse S&P MLP Index Exchange Traded Notes (ETNs) due December 4, 2034": 77,
}
