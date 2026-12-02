from __future__ import annotations

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, model_validator

from listinglens.core.errors import InputValidationError
from listinglens.domain.citation import TextLocator
from listinglens.domain.identifiers import AccessionNumber

# What the reader found in one Form 25 (D81): which classes of securities it removes, each cited
# by its quote, the Rule 12d2-2 box it marks, and what that means for the company's listing. It
# lives in domain so that the route layer, which reads no text, can receive it as data.
STRICT = ConfigDict(frozen=True, strict=True, extra="forbid")
SecurityClass = Literal["common_equity", "warrants", "units", "rights", "notes", "preferred"]
Provision = Literal[
    "12d2-2(a)(1)", "12d2-2(a)(2)", "12d2-2(a)(3)", "12d2-2(a)(4)", "12d2-2(b)", "12d2-2(c)"
]
Effect = Literal["delisting", "class_removal", "not_read"]
NotRead = Literal[
    "not_text", "not_utf8", "no_class_field", "unknown_class", "ambiguous_class", "too_long"
]
# The reasons that concern the whole document, so no class can have been read beside them.
DOCUMENT_REASONS: Final[frozenset[NotRead]] = frozenset({"not_text", "not_utf8", "no_class_field"})
# The reasons one class gives (D83): the others, which a test pins to NotRead.
ClassReason = Literal["unknown_class", "ambiguous_class", "too_long"]


def _refuse(field: str, value: str) -> InputValidationError:
    return InputValidationError(field=field, value=value)


class ClassFound(BaseModel):
    """One class of securities the form names, its kind, and its quote."""

    model_config = STRICT

    kind: SecurityClass
    quote: TextLocator


class UnreadClass(BaseModel):
    """One class of securities the form names that could not be read, why, and its quote (D83).
    The quote is null exactly for too_long, which no 300-character quote can hold."""

    model_config = STRICT

    reason: ClassReason
    quote: TextLocator | None

    @model_validator(mode="after")
    def _quoted_unless_too_long(self) -> UnreadClass:
        if (self.quote is None) != (self.reason == "too_long"):
            raise _refuse("unread", self.reason)
        return self


class ProvisionFound(BaseModel):
    """The Rule 12d2-2 box the form marks, and its quote."""

    model_config = STRICT

    provision: Provision
    quote: TextLocator


class RemovalReading(BaseModel):
    """One Form 25 as read. Common equity makes it the company's delisting, and then not_read,
    when set, names the first class beside it that could not be read; otherwise a class not read
    makes it not_read, and the first such class's reason is given; otherwise it is a class
    removal. unread lists each class not read, in order, so not_read is the first one's reason or
    a reason of the whole document. Every quote is in this filing's document, and the box never
    changes the effect."""

    model_config = STRICT

    accession_no: AccessionNumber
    document_name: str
    text_rules: str  # the version of the rules that made the text the quotes are counted in
    effect: Effect
    classes: tuple[ClassFound, ...]
    not_read: NotRead | None
    provision: ProvisionFound | None
    unread: tuple[UnreadClass, ...] = ()  # empty for a whole-document reason, as FilingRef.items

    @model_validator(mode="after")
    def _effect_fits(self) -> RemovalReading:
        common = any(found.kind == "common_equity" for found in self.classes)
        if common:
            wanted: Effect = "delisting"
        elif self.not_read is not None:
            wanted = "not_read"
        elif self.classes:
            wanted = "class_removal"
        else:
            raise _refuse("classes", "no class read and no reason")
        if self.effect != wanted:
            raise _refuse("effect", self.effect)
        if self.not_read in DOCUMENT_REASONS and self.classes:
            raise _refuse("not_read", str(self.not_read))
        first = self.unread[0].reason if self.unread else None
        if first is not None and self.not_read != first:
            raise _refuse("not_read", str(self.not_read))
        if first is None and self.not_read is not None and self.not_read not in DOCUMENT_REASONS:
            raise _refuse("unread", "no class for the reason")
        return self

    @model_validator(mode="after")
    def _quotes_fit(self) -> RemovalReading:
        quotes = [found.quote for found in self.classes]
        quotes += [found.quote for found in self.unread if found.quote is not None]
        quotes += [] if self.provision is None else [self.provision.quote]
        for quote in quotes:
            if quote.accession_no != self.accession_no or quote.document_name != self.document_name:
                raise _refuse("quote", quote.document_name)
        if len({quote.cik for quote in quotes}) > 1:
            raise _refuse("quote", "quotes of more than one company")
        return self
