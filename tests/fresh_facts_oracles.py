"""What the five prospectuses recorded for D98 after its rules were frozen state of their
underwriters, their auditor and a VIE structure, read from each document and written by hand before
any check was run on it, in the shape of reading_oracles and reading_oracles_vie. The words are the
document's own, with every run of whitespace as one space. An underwriter's words are its row in
the table, but for Xiangtai's, which has no table. The answer on a VIE is about the company itself
on the date of its prospectus, and is None where the section does not say."""

from __future__ import annotations

from typing import Final

from tests.fresh_oracles import DARKIRIS, NIP_GROUP, PONY_AI, SPACEX, XIANGTAI
from tests.reading_oracles import BEST, FIRM, Auditor, Underwriter, Underwriting
from tests.reading_oracles_vie import Structure, Vie


def _rows(*names: str) -> tuple[Underwriter, ...]:
    """Underwriters that each have a row of their own in the section's table."""
    return tuple(Underwriter(name, name) for name in names)


UNDERWRITING: Final[dict[str, Underwriting]] = {
    XIANGTAI: Underwriting(
        (
            Underwriter(
                "We plan to enter into an underwriting agreement with Boustead Securities, LLC",
                "Boustead Securities, LLC",
            ),
        ),
        "The Underwriter is required to use only its best efforts to sell the securities offered.",
        BEST,
    ),
    NIP_GROUP: Underwriting(
        _rows(
            "US Tiger Securities, Inc.",
            "GF Securities (Hong Kong) Brokerage Limited",
            "CLSA Limited",
            "Kingswood Capital Partners, LLC",
        ),
        "the underwriters are obligated, severally and not jointly, to take and pay for all of the "
        "ADSs offered by this prospectus if any such ADSs are taken",
        FIRM,
    ),
    PONY_AI: Underwriting(
        _rows(
            "Goldman Sachs (Asia) L.L.C.",
            "Merrill Lynch (Asia Pacific) Limited",
            "Deutsche Bank AG, Hong Kong Branch",
            "Huatai Securities (USA), Inc.",
            "Tiger Brokers (NZ) Limited",
        ),
        "The underwriters are committed to take and pay for all of the ADSs being offered, if any "
        "are taken",
        FIRM,
    ),
    DARKIRIS: Underwriting(
        _rows("US Tiger Securities, Inc."),
        "The underwriters are committed to purchase all the Class A Ordinary Shares offered by "
        "this prospectus if they purchase any Class A Ordinary Shares.",
        FIRM,
    ),
    SPACEX: Underwriting(
        _rows(
            "Goldman Sachs & Co. LLC",
            "Morgan Stanley & Co. LLC",
            "BofA Securities, Inc.",
            "Citigroup Global Markets Inc.",
            "J.P. Morgan Securities LLC",
            "Barclays Capital Inc.",
            "Deutsche Bank Securities Inc.",
            "RBC Capital Markets, LLC",
            "UBS Securities LLC",
            "Wells Fargo Securities, LLC",
            "Banco BTG Pactual S.A. \u2013 Cayman Branch",
            "ING Bank N.V.",
            "Macquarie Capital (USA) Inc.",
            "Mirae Asset Securities Co., Ltd.",
            "Mizuho Securities USA LLC",
            "Santander US Capital Markets LLC",
            "Cantor Fitzgerald & Co.",
            "Needham & Company, LLC",
            "Raymond James & Associates, Inc.",
            "SG Americas Securities, LLC",
            "Stifel, Nicolaus & Company, Incorporated",
            "William Blair & Company, L.L.C.",
        ),
        "The underwriters are obligated to take and pay for all of the shares of Class A common "
        "stock offered by this prospectus if any such shares are taken.",
        FIRM,
    ),
}

_OWN = "an independent registered public accounting firm"
AUDITORS: Final[dict[str, Auditor]] = {
    XIANGTAI: Auditor(
        f"in reliance on the report of Friedman LLP, {_OWN}",
        "Friedman LLP",
        "The current address of Friedman LLP is 1700 Broadway, New York, New York 10019.",
        "New York, New York",
        "New York",
    ),
    NIP_GROUP: Auditor(
        f"have been audited by Marcum Asia CPAs LLP, {_OWN}",
        "Marcum Asia CPAs LLP",
        "The offices of Marcum Asia CPAs LLP are located at Units 06-09, 46th Floor, China World "
        "Tower B, No. 1 Jian Guo Men Wai Avenue, Chaoyang District, Beijing, PRC.",
        "Beijing, PRC",
        "Beijing",
    ),
    PONY_AI: Auditor(
        f"have been audited by Deloitte Touche Tohmatsu Certified Public Accountants LLP, {_OWN}",
        "Deloitte Touche Tohmatsu Certified Public Accountants LLP",
        "The office of Deloitte Touche Tohmatsu Certified Public Accountants LLP is located at "
        "30/F, Bund Center, 222 Yan An Road East, Shanghai, People\u2019s Republic of China.",
        "Shanghai, People\u2019s Republic of China",
        "Shanghai",
    ),
    DARKIRIS: Auditor(
        "in reliance on the report of Enrome LLP, Independent Registered Public Accounting Firm, "
        f"{_OWN}",
        "Enrome LLP",
        "The office of Enrome LLP is located at 143 Cecil Street #19-03/04GB Building Singapore "
        "069542.",
        "Singapore",
        "Singapore",
    ),
    SPACEX: Auditor(  # its words about the auditor's place are none
        "in reliance on the report of PricewaterhouseCoopers LLP (which contains an explanatory "
        "paragraph relating to the Company\u2019s significant transactions with related parties, "
        f"as described in Note 18 to the consolidated financial statements), {_OWN}",
        "PricewaterhouseCoopers LLP",
        None,
        None,
        None,
    ),
}

_PONY_ENDED = (
    "e terminated the contractual arrangements among our former WFOEs, the former VIEs and their "
    "respective nominee shareholders"
)
STRUCTURES: Final[dict[str, Structure]] = {
    # The company does control a VIE by contracts, as its summary, risk factors and business say,
    # but its cover does not, and its contents list no corporate structure.
    XIANGTAI: Structure(None, None, None, listed=False),
    NIP_GROUP: Structure(
        Vie(
            "ended",
            "Following a restructuring in June 2023 (the \u201cRestructuring\u201d), the "
            "contractual arrangements were terminated and currently we do not have any VIE in "
            "China.",
        ),
        Vie(
            "ended",
            "our WFOE, Wuhan ESVF and shareholders of Wuhan ESVF entered into a VIE Termination "
            "Agreement, pursuant to which, the VIE Agreements were terminated with immediate "
            "effect.",
        ),
        "ended",
    ),
    PONY_AI: Structure(Vie("ended", f"w{_PONY_ENDED}"), Vie("ended", f"W{_PONY_ENDED}"), "ended"),
    DARKIRIS: Structure(  # its structure section speaks only of subsidiaries it owns
        Vie("has_none", "we do not have a VIE structure"), None, "has_none"
    ),
    SPACEX: Structure(None, None, None, listed=False),
}
