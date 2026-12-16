"""The approved words of a rendered v2 memo (D88, rulings 2 and 9 and the commit 5 rulings 3a and
3b), typed again from the rulings rather than copied from the code, so a test that holds the code
equal to them also checks the transcription. Nothing here is imported from src."""

from __future__ import annotations

# The ten headings in reading order: the three new ones, v1's six, and the verdict's new heading.
HEADINGS = (
    ("company", "Company"),
    ("route", "Route to market"),
    ("red_flags", "Red flags"),
    ("reported_financials", "Reported financials"),
    ("findings", "Findings"),
    ("standards", "Standards"),
    ("not_measured", "Not measured"),
    ("exchange_status", "Exchange status"),
    ("filings", "Filings"),
    ("verdict", "Listing standards verdict"),
)
V1_VERDICT = "Verdict"
QUOTES = "Quotes"
FOLD_LINE = (
    "Curly quotation marks and dashes are shown here as plain characters, and any other "
    "special character by its code."
)
NONE = "none"
FLAG_LINE = "{kind}, {date}. {filing label}"
MISSED_LINE = "{kind}, due {date}. The last annual report before the missed year is {filing label}"
SOURCE_WORDS = {
    "state_of_incorporation": "state of incorporation",
    "business_address": "business address",
    "filer_category": "filer category",
}

# AGM Group's flags note, filled by hand from its window (November 1, 2023 to October 31, 2026).
AGMH_FLAGS_NOTE = (
    "Fixed rules looked for warnings in the company's own SEC filing record from November 1, "
    "2023 to October 31, 2026, and counted any older ones. A flag is a cited filing worth "
    "reading, not a finding of wrongdoing, and finding none does not mean the company is "
    "sound. Flags do not feed the listing standards verdict."
)

# AGM Group's 16 quoted flags in the fact set's flag order: the window's high flags newest first,
# then its medium flags newest first, then the older flags newest first.
AGMH_QUOTED = (
    "flag.exchange_deficiency_notice.2026-10-13.0001185185-26-004716",
    "flag.exchange_deficiency_notice.2026-05-26.0001185185-26-002113",
    "flag.exchange_delisting_step.2025-06-09.0001213900-25-052376",
    "flag.exchange_delisting_step.2025-04-04.0001213900-25-029052",
    "flag.exchange_deficiency_notice.2025-03-19.0001213900-25-025133",
    "flag.exchange_deficiency_notice.2024-07-19.0001213900-24-063028",
    "flag.exchange_deficiency_notice.2024-05-24.0001213900-24-046674",
    "flag.reported_auditor_change.2024-05-10.0001213900-24-041757",
    "flag.reported_auditor_change.2024-03-27.0001213900-24-026255",
    "flag.exchange_deficiency_notice.2023-08-08.0001213900-23-064579",
    "flag.reported_auditor_change.2023-07-06.0001213900-23-055185",
    "flag.exchange_deficiency_notice.2023-05-19.0001213900-23-041607",
    "flag.reported_auditor_change.2022-04-11.0001213900-22-019073",
    "flag.going_concern_doubt.2021-09-29.0001213900-21-050614",
    "flag.going_concern_doubt.2021-04-22.0001213900-21-022596",
    "flag.exchange_deficiency_notice.2020-04-01.0001213900-20-008272",
)

# The lines of four missed annual reports, written by hand from the raw submissions: AGM Group's
# two in the window (its draft's claim 3) and Credit Suisse's window flag and its oldest.
_LAST = "The last annual report before the missed year is Form 20-F, filed"
MISSED_LINES = {
    "agmh": {
        "flag.missed_annual_report.2026-05-29.0001213900-25-042324": (
            f"missed annual report, due May 29, 2026. {_LAST} May 13, 2025, accession "
            "0001213900-25-042324"
        ),
        "flag.missed_annual_report.2024-05-29.0001213900-23-085777": (
            f"missed annual report, due May 29, 2024. {_LAST} November 13, 2023, accession "
            "0001213900-23-085777"
        ),
    },
    "credit_suisse": {
        "flag.missed_annual_report.2025-05-29.0001370368-24-000013": (
            f"missed annual report, due May 29, 2025. {_LAST} March 28, 2024, accession "
            "0001370368-24-000013"
        ),
        "flag.missed_annual_report.2017-05-29.0001370368-16-000114": (
            f"missed annual report, due May 29, 2017. {_LAST} March 24, 2016, accession "
            "0001370368-16-000114"
        ),
    },
}
