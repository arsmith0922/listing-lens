from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from listinglens.core.errors import InputValidationError
from listinglens.domain.filing import FilingRef
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.notice import NoticeOutcome, NoticeReading
from listinglens.flags import forms as ff
from listinglens.flags.items import Ends, Key, entry, flag, matched
from listinglens.flags.models import ContextEntry, Flag, FlagKind

# The flags and context the 6-K notice readings give (D84). The layer reads no text: of a reading
# it reads only the company, the accession and the outcome, and the filing's date and citation
# come from the company's record. A deficiency notice or a delisting step is a high flag unless it
# was filed within ten days of a Form 25 on or before the cutoff that is an exchange transfer, a
# class removal marked 12d2-2(a), or the company's own delisting, matched by the rule a 3.01 is
# matched by; then it is context naming that Form 25. Regained compliance is context, never
# matched, and never cancels a flag. A mention and an unread document give nothing.
NOTICE_FLAGS: Final[dict[NoticeOutcome, FlagKind]] = {
    "deficiency": "exchange_deficiency_notice",
    "delisting_step": "exchange_delisting_step",
}


def notice_rows(
    counted: Sequence[FilingRef], notices: Sequence[NoticeReading], cik: Cik
) -> list[tuple[FilingRef, NoticeOutcome | None]]:
    """Each reading's 6-K row with its outcome. A reading of another company, one whose accession
    is not a 6-K among the filings on or before the cutoff, or one given twice, is refused before
    any is applied."""
    held = {ref.accession_no: ref for ref in counted if ref.form_type == ff.FOREIGN_CURRENT}
    seen: set[AccessionNumber] = set()
    rows: list[tuple[FilingRef, NoticeOutcome | None]] = []
    for reading in notices:
        ref = held.get(reading.accession_no)
        if reading.cik != cik or ref is None or reading.accession_no in seen:
            raise InputValidationError(field="notices", value=reading.accession_no.dashed)
        seen.add(reading.accession_no)
        rows.append((ref, reading.outcome))
    return rows


def from_notices(
    counted: Sequence[FilingRef], notices: Sequence[NoticeReading], cik: Cik, ends: Ends
) -> tuple[list[tuple[Key, Flag]], list[tuple[Key, ContextEntry]]]:
    """Each 6-K notice reading's flag or context entry, dated and cited by its filing."""
    flags: list[tuple[Key, Flag]] = []
    context: list[tuple[Key, ContextEntry]] = []
    for ref, outcome in notice_rows(counted, notices, cik):
        if outcome == "regained":
            context.append(entry("regained_compliance", ref))
            continue
        kind = None if outcome is None else NOTICE_FLAGS.get(outcome)
        if kind is None:
            continue
        match = matched(ref, ends)
        if match is not None:
            context.append(entry("exchange_notice_matched", ref, match))
        else:
            flags.append(flag(kind, ref))
    return flags, context
