from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from listinglens.domain.filing import FilingRef
from listinglens.domain.issuer import IssuerRecord
from listinglens.domain.pathway import Pathway
from listinglens.issuer.models import IssuerStructure
from listinglens.routes import events as ev
from listinglens.routes import forms
from listinglens.routes import result as rs
from listinglens.routes.models import RouteResult, ShellMerger

# A shell merger's result (D78), moved unchanged from classify.py by D81, which needed the room
# there.


def shell_route(
    record: IssuerRecord,
    facts: IssuerStructure,
    cutoff: date,
    filings: Sequence[FilingRef],
    shell: ev.Shell,
) -> RouteResult:
    """A shell merger: the 8-K is the entry, and the shell's own registration and any listing that
    ended before the merger only its history. With none in effect on the merger's day, the
    company's listing is the first 8-A12B on or after that day, with its certification."""
    day = shell.merger.filed_date
    held = filings if ev.listed_on(filings, day) else [r for r in filings if r.filed_date >= day]
    listing = ev.listing_of(held, None, entry=False)
    end = rs.ends(filings, listing, day)
    steps = [*rs.step("merger_completed", shell.merger), *rs.listed(listing), *rs.ending(end)]
    statement = ev.first(
        filings, lambda ref: ref.form_type in forms.OFFERING | forms.MERGER and ref.filed_date < day
    )
    part = ShellMerger(
        merger=ev.cite(shell.merger),
        items=shell.items,
        reported_before=ev.cite(shell.before),
        reported_after=None if shell.after is None else ev.cite(shell.after),
        shell_registration=None if statement is None else ev.cite(statement),
        successors=tuple(ev.cite(ref) for ref in filings if ref.form_type in forms.SUCCESSORS),
        former_names=tuple(n for n in facts.former_names if day <= n.to_date <= cutoff),
    )
    pairs: list[rs.Pair] = [("shell_merger", shell.merger), *rs.closing(filings, listing, end)]
    return rs.build(record, cutoff, steps, pairs, listing, route=Pathway.REVERSE_MERGER, shell=part)
