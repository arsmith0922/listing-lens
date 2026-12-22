from __future__ import annotations

from collections.abc import Sequence

from listinglens.core.errors import InputValidationError
from listinglens.domain.abandonment import Abandonment
from listinglens.domain.filing import FilingRef
from listinglens.domain.identifiers import AccessionNumber
from listinglens.flags.items import Key, flag
from listinglens.flags.models import Flag
from listinglens.routes import forms

# The flags the abandonment findings give (D96), one finding for each registration searched, as
# abandonment_found gives them. A flag is a cited filing, so an order found for two registrations
# is one flag that names both. The layer reads no text: of a finding it reads only the file number
# and the order, and never the matched document's name. A finding without an order gives nothing,
# and neither does any other SEC STAFF ACTION filing, since most of them are routine.


def from_abandonments(
    counted: Sequence[FilingRef], found: Sequence[Abandonment]
) -> list[tuple[Key, Flag]]:
    """One flag for each order found, dated and cited by its row, with the file number of every
    registration it was found for, oldest first: the findings come newest first, in the plan's
    order. A registration given twice, or an order that is not one of the record's own SEC STAFF
    ACTION rows on or before the cutoff, is refused before any flag is made."""
    rows = {ref.accession_no: ref for ref in counted if ref.form_type == forms.STAFF_ACTION}
    seen: set[str] = set()
    named: dict[AccessionNumber, list[str]] = {}
    for item in reversed(found):
        order = item.order
        stray = order is not None and rows.get(order.accession_no) != order
        if stray or item.file_number in seen:
            raise InputValidationError(field="abandonments", value=item.file_number)
        seen.add(item.file_number)
        if order is not None:
            named.setdefault(order.accession_no, []).append(item.file_number)
    return [
        flag("registration_abandoned", rows[accession], file_numbers=tuple(numbers))
        for accession, numbers in named.items()
    ]
