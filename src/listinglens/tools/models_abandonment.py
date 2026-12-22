from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from typing import Final, Literal, NamedTuple

from pydantic import BaseModel, Field, model_validator

from listinglens.core.errors import InputValidationError
from listinglens.tools import abandonment_text as t
from listinglens.tools.echo import TOOL_CONFIG
from listinglens.tools.models_removal import LookupFailure
from listinglens.tools.models_structure import SecRecordCitationView
from listinglens.tools.route_text import LOOKUP_ERROR

# The company's registrations other than the entry, and the searches for an SEC order declaring a
# registration abandoned (D96). The literals are the route layer's, declared again because only
# the steps and projections may import routes/; a test pins each to the route layer's.
AbandonmentState = Literal["not_needed", "not_found", "abandoned", "unavailable", "limit_reached"]
RegistrationKind = Literal["offering", "merger"]
AbandonmentLookupStatus = Literal["read", "unavailable", "limit_reached"]
UNREAD: Final[frozenset[AbandonmentState]] = frozenset({"unavailable", "limit_reached"})
Cite = SecRecordCitationView


def check_order(state: AbandonmentState, order: Cite | None) -> None:
    """abandoned_by is set exactly when the registration was found abandoned."""
    if (order is not None) != (state == "abandoned"):
        raise InputValidationError(field="abandoned_by", value=state)


class OtherRegistrationView(BaseModel):
    model_config = TOOL_CONFIG

    file_number: str = Field(description=t.OTHER_FILE_NUMBER)
    kind: RegistrationKind = Field(description=t.KIND)
    began_on: date = Field(description=t.BEGAN_ON)
    latest_on: date = Field(description=t.LATEST_ON)
    statements: int = Field(description=t.STATEMENTS)
    drafts: int = Field(description=t.OTHER_DRAFTS)
    first_draft: date | None = Field(description=t.OTHER_FIRST_DRAFT)
    effective: Cite | None = Field(description=t.EFFECTIVE)
    withdrawn: Cite | None = Field(description=t.WITHDRAWN)
    abandonment: AbandonmentState = Field(description=t.ABANDONMENT)
    abandoned_by: Cite | None = Field(description=t.ABANDONED_BY)

    @model_validator(mode="after")
    def _order_fits(self) -> OtherRegistrationView:
        check_order(self.abandonment, self.abandoned_by)
        return self


class AbandonmentLookupView(BaseModel):
    model_config = TOOL_CONFIG

    file_number: str = Field(description=t.SEARCHED)
    status: AbandonmentLookupStatus = Field(description=t.STATUS)
    staff_actions: tuple[Cite, ...] = Field(description=t.STAFF_ACTIONS)
    order: Cite | None = Field(description=t.ORDER)
    document: str | None = Field(description=t.DOCUMENT)
    error: LookupFailure | None = Field(description=LOOKUP_ERROR)

    @model_validator(mode="after")
    def _status_fits(self) -> AbandonmentLookupView:
        """Never without the filing that made it needed. An error exactly when unavailable, and an
        order with its document, one of those filings, only from a search that ran."""
        fits = (
            bool(self.staff_actions)
            and (self.error is not None) == (self.status == "unavailable")
            and (self.order is None) == (self.document is None)
            and (self.order is None or (self.status == "read" and self.order in self.staff_actions))
        )
        if not fits:
            raise InputValidationError(field="abandonment_lookups", value=self.status)
        return self


def orders_fit(
    lookups: Sequence[AbandonmentLookupView],
    flagged: int,
    shown: Mapping[str | None, tuple[str, ...]],
) -> bool:
    """Each order the searches found is one flag, however many registrations it was found for,
    and each flag shown, by its order's accession, names them all, oldest first: the lookups come
    newest first."""
    named: dict[str | None, tuple[str, ...]] = {}
    for lookup in reversed(lookups):
        if lookup.order is not None:
            accession = lookup.order.accession_no
            named[accession] = (*named.get(accession, ()), lookup.file_number)
    return flagged == len(named) and all(named.get(key) == held for key, held in shown.items())


class Abandonments(NamedTuple):
    """What the answer shows of D96: the other registrations, how many are left out, and each
    search."""

    others: tuple[OtherRegistrationView, ...]
    omitted: int
    lookups: tuple[AbandonmentLookupView, ...]
