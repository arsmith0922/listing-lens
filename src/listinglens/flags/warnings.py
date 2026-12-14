from __future__ import annotations

from collections.abc import Sequence

from listinglens.core.errors import InputValidationError
from listinglens.domain.filing import FilingRef
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.warning import AuditorReading, GoingConcernReading
from listinglens.flags import forms as ff
from listinglens.flags.items import Key, entry, flag
from listinglens.flags.models import ContextEntry, Flag

# The flags and context the auditor-change and going-concern readings give (D87), one reading per
# filing per search, as filing_auditor and filing_going_concern give them. The layer reads no
# text: of a reading it reads only the company, the accession, the outcome and its detail, and the
# filing's date, period and citation come from the company's record. A reported change is a
# medium flag saying who ended the engagement; existing doubt is a high flag saying whose words it
# is in, and an alleviation kept beside it, or an alleviated reading, is context that never
# cancels a flag. A mention and an unread reading give nothing.


def _rows[R: (AuditorReading, GoingConcernReading)](
    counted: Sequence[FilingRef], readings: Sequence[R], cik: Cik, forms: frozenset[str], field: str
) -> list[tuple[FilingRef, R]]:
    """Each reading's row of its search's forms. A reading of another company, one whose
    accession is not such a row on or before the cutoff, or one given twice, is refused before
    any is applied."""
    held = {ref.accession_no: ref for ref in counted if ref.form_type in forms}
    seen: set[AccessionNumber] = set()
    rows: list[tuple[FilingRef, R]] = []
    for reading in readings:
        ref = held.get(reading.accession_no)
        if reading.cik != cik or ref is None or reading.accession_no in seen:
            raise InputValidationError(field=field, value=reading.accession_no.dashed)
        seen.add(reading.accession_no)
        rows.append((ref, reading))
    return rows


def from_auditor(
    counted: Sequence[FilingRef], readings: Sequence[AuditorReading], cik: Cik
) -> list[tuple[Key, Flag]]:
    """Each reported change's flag, dated and cited by its 6-K, with who ended the engagement."""
    forms = frozenset({ff.FOREIGN_CURRENT})
    return [
        flag("reported_auditor_change", ref, detail=reading.ended_by)
        for ref, reading in _rows(counted, readings, cik, forms, "auditor_readings")
        if reading.outcome == "change"
    ]


def from_going_concern(
    counted: Sequence[FilingRef], readings: Sequence[GoingConcernReading], cik: Cik
) -> tuple[list[tuple[Key, Flag]], list[tuple[Key, ContextEntry]]]:
    """Each existing doubt's flag with whose words it is in, and each alleviation's context
    entry: an alleviated reading's, or the one kept beside an existing doubt (R6)."""
    forms = ff.ANNUAL | {ff.FOREIGN_CURRENT}
    flags: list[tuple[Key, Flag]] = []
    context: list[tuple[Key, ContextEntry]] = []
    for ref, reading in _rows(counted, readings, cik, forms, "going_concern_readings"):
        if reading.outcome == "existing":
            flags.append(flag("going_concern_doubt", ref, detail=reading.said_by))
        if reading.outcome == "alleviated" or reading.alleviation is not None:
            context.append(entry("going_concern_alleviated", ref))
    return flags, context
