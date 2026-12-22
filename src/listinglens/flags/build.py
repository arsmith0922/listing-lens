from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from listinglens.core.errors import InputValidationError
from listinglens.domain.abandonment import Abandonment
from listinglens.domain.filing import FilingRef
from listinglens.domain.identifiers import AccessionNumber
from listinglens.domain.issuer import IssuerRecord
from listinglens.domain.notice import NoticeReading
from listinglens.domain.removal import Provision, RemovalReading
from listinglens.domain.warning import AuditorReading, GoingConcernReading
from listinglens.flags import forms as ff
from listinglens.flags.abandonment import from_abandonments
from listinglens.flags.deadlines import deadlines
from listinglens.flags.items import Key, ends_of, entry, flag, from_items
from listinglens.flags.models import ContextEntry, ContextKind, Flag, RedFlags, first_day
from listinglens.flags.note import auditor_note
from listinglens.flags.notices import from_notices
from listinglens.flags.warnings import from_auditor, from_going_concern
from listinglens.issuer.models import IssuerStructure
from listinglens.routes import events as ev
from listinglens.routes import removals as rm

# The red flags as of a cutoff (D82), a pure function of the record, its issuer facts at the
# cutoff and the Form 25 readings: every flag and context filing on or before the cutoff, newest
# first, and how the annual-report deadlines were checked. A reading is refused as classify_route
# refuses it. No flag comes from the company's own delisting: a Form 25 read as a delisting or
# not_read, a Form 25 with no reading, or a Form 15. Only a class removal marked 12d2-2(b) flags.
# The 6-K notice readings (D84) give their flags and context through flags/notices.py, matched to
# the same Form 25s as the 3.01s; a stray notice reading is refused there, never applied. The
# auditor-change and going-concern readings (D87), one per filing, give theirs through
# flags/warnings.py, and the auditor note comes from the facts and the flags (flags/note.py).
# The abandonment findings (D96) give theirs through flags/abandonment.py, one for each order.
FORM_CONTEXT: tuple[tuple[frozenset[str], ContextKind], ...] = (
    (ff.AMENDED_PERIODIC, "amended_periodic_report"),
    (frozenset({ff.COMMENT_LETTER}), "comment_letter"),
    (frozenset({ff.COMMENT_RESPONSE}), "comment_response"),
)


def _newest[T: (Flag, ContextEntry)](found: list[tuple[Key, T]]) -> tuple[T, ...]:
    """Newest first; the sort is stable, so one filing's flags keep their item order."""
    return tuple(item for _, item in sorted(found, key=lambda pair: pair[0], reverse=True))


def _struck(
    removed: Sequence[FilingRef], boxes: dict[AccessionNumber, Provision]
) -> list[tuple[Key, Flag]]:
    return [
        flag("exchange_struck_class", ref)
        for ref in removed
        if boxes.get(ref.accession_no) == ff.STRUCK
    ]


def red_flags(
    record: IssuerRecord,
    facts: IssuerStructure,
    cutoff: date,
    readings: Sequence[RemovalReading] = (),
    notices: Sequence[NoticeReading] = (),
    auditor: Sequence[AuditorReading] = (),
    concern: Sequence[GoingConcernReading] = (),
    abandonments: Sequence[Abandonment] = (),
) -> RedFlags:
    """Every red flag and context filing of the company as of the cutoff (D82)."""
    if facts.cik != record.cik or facts.cutoff != cutoff:
        raise InputValidationError(field="facts", value=f"{facts.cik.padded} {facts.cutoff}")
    counted = ev.counted(record, cutoff)
    _, removed = rm.split(counted, readings)
    boxes: dict[AccessionNumber, Provision] = {
        r.accession_no: r.provision.provision for r in readings if r.provision is not None
    }
    ends = ends_of(counted, removed, boxes)
    flags, context = from_items(counted, ends)
    notice_flags, notice_context = from_notices(counted, notices, record.cik, ends)
    flags += notice_flags
    context += notice_context
    flags += from_auditor(counted, auditor, record.cik)
    concern_flags, concern_context = from_going_concern(counted, concern, record.cik)
    flags += concern_flags
    context += concern_context
    flags += from_abandonments(counted, abandonments)
    flags += [
        flag("late_filing_notice", ref) for ref in counted if ref.form_type in ff.LATE_NOTICES
    ]
    flags += _struck(removed, boxes)
    context += [
        entry(kind, ref) for ref in counted for held, kind in FORM_CONTEXT if ref.form_type in held
    ]
    found = deadlines(counted, facts, cutoff)
    every = _newest([*flags, *found.missed])
    return RedFlags(
        cik=record.cik,
        cutoff=cutoff,
        first_day=first_day(cutoff),
        flags=every,
        context=_newest(context),
        deadlines=found.facts,
        auditor_note=auditor_note(facts, every),
    )
