from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

from listinglens.core.errors import InputValidationError
from listinglens.domain.filing import FilingRef

# Whether an SEC order declared one registration abandoned under Rule 479 (D96), as an EDGAR
# full-text search answers it. The record gives such an order no file number, so the search hit is
# the evidence, and the order's text is never read. It lives in domain so that the route layer and
# the flags layer, which make no request, can both receive it as data.
STRICT = ConfigDict(frozen=True, strict=True, extra="forbid")
AbandonmentStatus = Literal["not_found", "abandoned", "unavailable", "limit_reached"]


def _refuse(field: str, value: str) -> InputValidationError:
    return InputValidationError(field=field, value=value)


class Abandonment(BaseModel):
    """What the search for one registration found. abandoned: the order, as the company's own
    record lists it, and the name of the document the search matched, which is never fetched.
    not_found: the search ran and matched no such order. unavailable: it failed. limit_reached: it
    was never made. The last two say nothing about whether the registration was abandoned."""

    model_config = STRICT

    file_number: str
    status: AbandonmentStatus
    order: FilingRef | None
    document: str | None

    @model_validator(mode="after")
    def _order_exactly_when_abandoned(self) -> Abandonment:
        abandoned = self.status == "abandoned"
        if (self.order is not None) != abandoned:
            raise _refuse("order", self.status)
        if (self.document is not None) != abandoned:
            raise _refuse("document", self.status)
        return self
