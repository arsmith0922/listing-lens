"""classify_pathway's whole result for Coinbase on the tool day, 2026-10-31 (D80, D86), written by
hand from the fixture JSON (page CIK0001679788-submissions-001.json, the rows named beside each
filing) and the settling oracles (tests/settling_oracles.py), never from the code: a direct
listing, whose forms leave traditional_ipo or direct_listing, settled as direct_listing by the
calibrated phrase on both prospectus covers, at stage listed, needing neither lookup. Its recent
rows (2022-05-10 to 2026-11-24) hold no filing the route reads."""

from __future__ import annotations

CIK = "0001679788"
ARCHIVES = "https://www.sec.gov/Archives/edgar/data/1679788/"


def filing(accession: str, form: str, filed: str) -> dict[str, object]:
    return {
        "kind": "sec_record", "cik": CIK, "record": "submissions", "field": "filing",
        "accession_no": accession, "form_type": form, "filed_date": filed,
        "index_url": ARCHIVES + accession.replace("-", "") + "/",
    }  # fmt: skip


S1 = filing("0001628280-21-003168", "S-1", "2021-02-25")  # row 191, 333-253482
A2 = filing("0001628280-21-005373", "S-1/A", "2021-03-23")  # row 186, the later of two
L8A = filing("0001628280-21-005378", "8-A12B", "2021-03-23")  # row 184, 001-40289
CERT = filing("0001354457-21-000402", "CERT", "2021-03-24")  # row 182, 001-40289
EFFECT = filing("9999999995-21-001252", "EFFECT", "2021-04-01")  # row 163
B4 = filing("0001628280-21-006850", "424B4", "2021-04-14")  # row 148
OFFERING = ["registration_statement", "final_prospectus"]
# The cover sentence both prospectuses share (settling_oracles' _resale), its phrase 80 in.
RESALE = (
    "Unlike an initial public offering, the resale by the registered stockholders is not being "
    "underwritten by any investment bank."
)


def phrase(route: str, words: str, status: str) -> dict[str, object]:
    return {"route": route, "phrase": words, "roles": OFFERING, "status": status}


def read(role: str, filing: dict[str, object], name: str, quoted: int) -> dict[str, object]:
    """One document read, its one route found: the calibrated phrase once, quoted."""
    quote = {
        "kind": "text", "cik": CIK, "accession_no": filing["accession_no"], "document_name": name,
        "section_label": "Settling phrase", "anchor_text": RESALE, "char_start": quoted,
        "char_end": quoted + 126,  # the sentence is 126 characters
    }  # fmt: skip
    found = {
        "route": "direct_listing", "phrase": "not being underwritten by any investment bank",
        "status": "calibrated", "uses": 1, "quote": quote,
    }  # fmt: skip
    return {
        "role": role, "filing": filing, "document": name, "status": "read", "error": None,
        "not_read": None, "found": [found], "passed_over": [],
    }  # fmt: skip


NOT_NEEDED = {"status": "not_needed", "filing": None, "error": None}
COINBASE = {
    "company": {
        "cik": CIK,
        "issuer_name": "Coinbase Global, Inc.",
        "resolved_from": {"kind": "cik", "value": CIK},
    },
    "evaluated_on": "2026-10-31",
    "scope_note": "Routes and stages are read from the SEC's submissions records (form types, "
    "dates, file numbers and 8-K items, and the company's SIC and former names), where needed "
    "one SEC filing header (CIKs and SIC codes only), up to three Form 25s (the classes each "
    "removed and the rule box it marks), the start of up to two prospectuses (fixed phrases "
    "only), each found through its filing's own document list, after stepping over up to three "
    "amendments that hold no prospectus, and up to three EDGAR full-text searches for an SEC order "
    "declaring a registration abandoned (whether one matches, never its text), and are not "
    "verified by ListingLens. This output is a risk signal, not investment advice and not a "
    "recommendation to buy or sell any security.",
    "cutoff": "2026-10-31",
    "outcome": "route",
    "route": "direct_listing",
    "candidates": {
        "routes": ["traditional_ipo", "direct_listing"],
        "why": "offering_forms_alike",
        "because": "A traditional IPO and a direct listing file the same forms (a registration "
        "statement and its amendments, the exchange registration and its certification, the "
        "notice of effectiveness and a final prospectus), so form types cannot tell them apart.",
        "evidence": [S1, L8A, CERT, EFFECT, B4],
        "settle_by": [
            phrase("direct_listing", "not being underwritten by any investment bank", "calibrated"),
            phrase("direct_listing", "direct listing", "provisional"),
            phrase("traditional_ipo", "this is an initial public offering", "calibrated"),
            phrase("traditional_ipo", "less the underwriting discount", "calibrated"),
            phrase(
                "traditional_ipo", "less the underwriting discounts and commissions", "calibrated"
            ),
            phrase("traditional_ipo", "firm commitment basis", "calibrated"),
            phrase(
                "traditional_ipo",
                "this is a firm commitment initial public offering",
                "calibrated",
            ),
            phrase("spac_ipo", "blank check company", "blocking"),
        ],
        "documents": [
            {
                "role": "registration_statement",
                "filing": A2,
                "primary_document": "coinbaseglobalincs-1a2.htm",
            },
            {
                "role": "final_prospectus",
                "filing": B4,
                "primary_document": "coinbaseglobalinc424b.htm",
            },
        ],
    },
    "looked_for": [],
    "stage": "listed",
    "stages": [
        {"stage": "in_registration", "on": "2021-02-25", "filings": [S1]},
        {"stage": "effective", "on": "2021-04-01", "filings": [EFFECT]},
        {"stage": "final_prospectus", "on": "2021-04-14", "filings": [B4]},
        {"stage": "listed", "on": "2021-04-01", "filings": [L8A, CERT, EFFECT]},
    ],
    "registration": {
        "file_number": "333-253482",
        "began": S1,
        "drafts": 3,  # DRS row 199 and DRS/A rows 196 and 193, on 377-03643
        "first_draft": "2020-10-09",
        "amendments": 2,  # S-1/A rows 189 and 186
        "post_effective_amendments": 1,  # POS AM row 95, 2021-07-01
        "abandonment": "not_needed",  # it took effect (D96)
        "abandoned_by": None,
    },
    "other_registrations": [],  # its later S-3ASRs are shelves, which never count (D96)
    "other_registrations_omitted": 0,
    "listing": {"registered": L8A, "certified": CERT, "effective_on": "2021-04-01"},
    "events": [
        {"kind": "registration_filed", "filing": S1},
        {"kind": "listing_registered", "filing": L8A},
        {"kind": "exchange_certified", "filing": CERT},
        {"kind": "effective", "filing": EFFECT},
        {"kind": "final_prospectus", "filing": B4},
    ],
    "counterparty": None,
    "spac_evidence": None,
    "shell": None,
    "abandonment_lookups": [],
    "ipo_header_lookup": NOT_NEEDED,
    "counterparty_lookup": {
        "status": "not_needed",
        "filing": None,
        "named_cik": None,
        "error": None,
    },
    "form25_lookups": [],  # Coinbase has no Form 25 (D81)
    "settlement": {
        "status": "read",
        "text_rules": "1",
        "reading_rules": "1",
        "documents": [
            read("registration_statement", A2, "coinbaseglobalincs-1a2.htm", 5714),
            read("final_prospectus", B4, "coinbaseglobalinc424b.htm", 496),
        ],
        "settled": "direct_listing",
    },
}
