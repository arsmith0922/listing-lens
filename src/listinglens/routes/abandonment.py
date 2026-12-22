from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Final, NamedTuple

from listinglens.core.errors import InputValidationError
from listinglens.domain.abandonment import Abandonment
from listinglens.domain.filing import FilingRef
from listinglens.domain.identifiers import Cik
from listinglens.domain.issuer import IssuerRecord
from listinglens.domain.search import FullTextHit
from listinglens.routes import events as ev
from listinglens.routes import forms
from listinglens.routes import registrations as rg

# Which registrations are searched for an SEC order declaring them abandoned (D96), pure, as
# removal_to_check names the Form 25s to read (D81). The record gives such an order no file number
# and most SEC STAFF ACTION filings are routine, so the form alone says nothing: one full-text
# search per registration asks for the order's words and the file number together. The cutoff is
# applied here, against the company's own record, never sent to the search. The recorder and the
# tools call these same functions, so what is recorded is what the tools ask for.
ABANDONMENT_LIMIT: Final = 3  # searches per call, the rest are limit_reached
ABANDONMENT_WINDOW: Final = 100  # one of EFTS's pages of 100 hits
ABANDONED_PHRASE: Final = "declared abandoned"  # in the order's own text


class AbandonmentQuery(NamedTuple):
    """What the search asks EFTS for: the phrases, the form, the company and the hit window."""

    query: str
    forms: frozenset[str]
    ciks: tuple[Cik, ...]
    window: int


class AbandonmentCheck(NamedTuple):
    """One registration to search, and the filings that make the search needed."""

    file_number: str
    latest: FilingRef  # its latest statement or amendment, which opens its window
    staff_actions: tuple[FilingRef, ...]  # the window's SEC STAFF ACTION rows, oldest first


class AbandonmentPlan(NamedTuple):
    to_search: tuple[AbandonmentCheck, ...]  # newest first, at most the limit
    limit_reached: tuple[AbandonmentCheck, ...]  # newest first, past the limit, never searched


def _check(filings: Sequence[FilingRef], reg: rg.Registration) -> AbandonmentCheck:
    """The registration's window: the days after its latest statement, to the last filing counted.
    An order on the statement's own day is outside it."""
    latest = reg.statements[-1]
    rows = tuple(
        ref
        for ref in filings
        if ref.form_type == forms.STAFF_ACTION and ref.filed_date > latest.filed_date
    )
    return AbandonmentCheck(reg.file_number, latest, rows)


def abandonment_to_check(record: IssuerRecord, cutoff: date) -> AbandonmentPlan:
    """Each registration that neither took effect nor was withdrawn and whose window holds an SEC
    STAFF ACTION filing, newest first by its first statement. A company with none makes no
    request. Only filings on or before the cutoff count, as in classify_route, so a later one
    never opens a window or moves its start."""
    filings = ev.counted(record, cutoff)
    going = [r for r in rg.registrations(filings) if r.effect is None and r.withdrawal is None]
    checks = [_check(filings, reg) for reg in reversed(going)]
    needed = tuple(check for check in checks if check.staff_actions)
    return AbandonmentPlan(needed[:ABANDONMENT_LIMIT], needed[ABANDONMENT_LIMIT:])


def abandonment_query(cik: Cik, file_number: str) -> AbandonmentQuery:
    """Both phrases, which EFTS reads as AND when a space joins them (D87)."""
    query = f'"{ABANDONED_PHRASE}" "{file_number}"'
    return AbandonmentQuery(query, frozenset({forms.STAFF_ACTION}), (cik,), ABANDONMENT_WINDOW)


def abandonment_found(check: AbandonmentCheck, hits: Sequence[FullTextHit]) -> Abandonment:
    """What a search that ran says. A hit counts only as one of the check's own rows, so one the
    record does not hold, or one outside the window, never does. The earliest such row is the
    order. Of several documents matched in it the first by name is kept, so EFTS's order, which
    changes from call to call, never decides (D84)."""
    named: dict[str, list[str]] = {}
    for hit in hits:
        named.setdefault(hit.accession.dashed, []).append(hit.document_name)
    order = ev.first(check.staff_actions, lambda ref: ref.accession_no.dashed in named)
    return Abandonment(
        file_number=check.file_number,
        status="not_found" if order is None else "abandoned",
        order=order,
        document=None if order is None else min(named[order.accession_no.dashed]),
    )


def with_abandonments(
    record: IssuerRecord,
    cutoff: date,
    regs: Sequence[rg.Registration],
    found: Sequence[Abandonment] | None,
) -> tuple[rg.Registration, ...]:
    """The registrations, each with what its search found. None is a caller that made no search,
    and then nothing is known of any. Findings are exactly one for each registration the plan
    names, in its order, so an empty tuple says the plan names none and is refused when it names
    one. An order is one of that registration's own window rows, or it is refused too."""
    if found is None:
        return tuple(regs)
    plan = abandonment_to_check(record, cutoff)
    checks = (*plan.to_search, *plan.limit_reached)
    fits = [item.file_number for item in found] == [check.file_number for check in checks] and all(
        item.order is None or item.order in check.staff_actions
        for item, check in zip(found, checks, strict=True)
    )
    if not fits:
        raise InputValidationError(
            field="abandonments", value=",".join(item.file_number for item in found)
        )
    named = {item.file_number: item for item in found}
    return tuple(reg._replace(abandonment=named.get(reg.file_number)) for reg in regs)
