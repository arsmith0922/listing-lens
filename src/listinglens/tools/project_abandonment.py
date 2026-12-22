from __future__ import annotations

from typing import NamedTuple

from listinglens.core.errors import IngestionError
from listinglens.domain.abandonment import Abandonment
from listinglens.routes.abandonment import AbandonmentCheck
from listinglens.routes.history import History
from listinglens.routes.models import CitedFiling
from listinglens.routes.models_registration import OtherRegistration
from listinglens.tools.models_abandonment import (
    AbandonmentLookupStatus,
    AbandonmentLookupView,
    Abandonments,
    OtherRegistrationView,
)
from listinglens.tools.models_structure import SecRecordCitationView
from listinglens.tools.project_route import cite, failure_kind

# The abandonment searches and the other registrations as the tool shows them (D96): each field
# copied, never recomputed, every filing cited to the company's own record.


class AbandonmentLookup(NamedTuple):
    """What was done for one registration the plan names: the check, the status, the finding given
    to the classifier, and the failure when unavailable, one of the seven (D80)."""

    check: AbandonmentCheck
    status: AbandonmentLookupStatus
    finding: Abandonment
    error: IngestionError | None = None


class AbandonmentStep(NamedTuple):
    lookups: tuple[AbandonmentLookup, ...] = ()  # in the plan's order

    def findings(self) -> tuple[Abandonment, ...]:
        return tuple(lookup.finding for lookup in self.lookups)


def _maybe(filing: CitedFiling | None) -> SecRecordCitationView | None:
    return None if filing is None else cite(filing)


def _other(reg: OtherRegistration) -> OtherRegistrationView:
    return OtherRegistrationView(
        file_number=reg.file_number,
        kind=reg.kind,
        began_on=reg.began_on,
        latest_on=reg.latest_on,
        statements=reg.statements,
        drafts=reg.drafts,
        first_draft=reg.first_draft,
        effective=_maybe(reg.effective),
        withdrawn=_maybe(reg.withdrawn),
        abandonment=reg.abandonment,
        abandoned_by=_maybe(reg.abandoned_by),
    )


def _lookup(lookup: AbandonmentLookup) -> AbandonmentLookupView:
    order = lookup.finding.order
    return AbandonmentLookupView(
        file_number=lookup.check.file_number,
        status=lookup.status,
        staff_actions=tuple(cite(ref) for ref in lookup.check.staff_actions),
        order=None if order is None else cite(order),
        document=lookup.finding.document,
        error=failure_kind(lookup.error),
    )


def abandonment_lookups(step: AbandonmentStep) -> tuple[AbandonmentLookupView, ...]:
    """Each search as both tools show it, in the plan's order."""
    return tuple(_lookup(lookup) for lookup in step.lookups)


def abandonments_view(history: History, step: AbandonmentStep) -> Abandonments:
    return Abandonments(
        others=tuple(_other(reg) for reg in history.registrations),
        omitted=history.omitted,
        lookups=abandonment_lookups(step),
    )
