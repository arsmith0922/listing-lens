from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Final, NamedTuple

from listinglens.domain.abandonment import Abandonment
from listinglens.domain.filing import FilingRef
from listinglens.domain.issuer import IssuerRecord
from listinglens.routes import abandonment as ab
from listinglens.routes import events as ev
from listinglens.routes import registrations as rg
from listinglens.routes.models_registration import CitedFiling, OtherRegistration

# The company's registrations other than the entry (D96), pure, from the same rows and findings
# the classifier reads. It stands beside RouteResult and never inside it: it changes no outcome,
# stage or candidate. The latest are kept, because the oldest matter least to an entry now.
OTHER_LIMIT: Final = 5


class History(NamedTuple):
    registrations: tuple[OtherRegistration, ...]  # oldest first, at most the limit
    omitted: int  # all older than those kept


def _cited(ref: FilingRef | None) -> CitedFiling | None:
    return None if ref is None else ev.cite(ref)


def _other(
    filings: Sequence[FilingRef], regs: Sequence[rg.Registration], reg: rg.Registration
) -> OtherRegistration:
    drafts = rg.drafts_of(filings, regs, reg)
    return OtherRegistration(
        file_number=reg.file_number,
        kind=reg.kind,
        began_on=reg.statements[0].filed_date,
        latest_on=reg.statements[-1].filed_date,
        statements=len(reg.statements),
        drafts=len(drafts),
        first_draft=drafts[0].filed_date if drafts else None,
        effective=_cited(reg.effect),
        withdrawn=_cited(reg.withdrawal),
        abandonment="not_needed" if reg.abandonment is None else reg.abandonment.status,
        abandoned_by=_cited(rg.order_of(reg)),
    )


def other_registrations(
    record: IssuerRecord,
    cutoff: date,
    abandonments: Sequence[Abandonment] | None,
    entry: str | None,
) -> History:
    """Every registration but the entry, which the caller names by its file number, or every one
    when the route rests on none."""
    filings = ev.counted(record, cutoff)
    regs = ab.with_abandonments(record, cutoff, rg.registrations(filings), abandonments)
    others = [_other(filings, regs, reg) for reg in regs if reg.file_number != entry]
    kept = others[-OTHER_LIMIT:]
    return History(tuple(kept), len(others) - len(kept))
