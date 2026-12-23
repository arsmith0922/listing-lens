from __future__ import annotations

from typing import Final

from listinglens.domain.issuer import IssuerRecord
from listinglens.routes import events as ev
from listinglens.routes import registrations as rg
from listinglens.routes.models import RouteResult, SettlingDocument

# The statements an entry filed before its latest (D97). The latest can be an amendment filed only
# to add exhibits, with no prospectus in it, and then the settle step reads the latest earlier one
# that has one. Dates, forms and file numbers only: no filing text is read here, so whether a
# statement is stepped over is the caller's to find out.
MAX_BACK: Final = 3  # the most statements one call steps back to


def earlier_statements(record: IssuerRecord, result: RouteResult) -> tuple[SettlingDocument, ...]:
    """The statements of the result's own entry before the one its candidates name, newest first,
    at most three: those filed by the cutoff and, once the entry took effect, on or before that
    day. None without an entry, and none for a merger registration, whose phrases settle nothing."""
    entry = result.registration
    if entry is None:
        return ()
    (found,) = [
        reg
        for reg in rg.registrations(ev.counted(record, result.cutoff))
        if reg.file_number == entry.file_number
    ]
    if found.kind != "offering":
        return ()
    return tuple(
        SettlingDocument(
            role="registration_statement",
            filing=ev.cite(ref),
            primary_document=ref.primary_document,
        )
        for ref in reversed(found.statements[:-1][-MAX_BACK:])
    )
