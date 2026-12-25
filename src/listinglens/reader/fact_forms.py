from __future__ import annotations

from typing import Annotated, Final, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

# The three closed forms a small model fills in about one section of a prospectus (D98). Each is the
# model's raw answer, and nothing in one is a fact: the checks decide that. The quote stands before
# the answer it supports, so that the model, which writes the fields in this order (D90), finds the
# words first and concludes from them. The provider's schema cannot carry the limits, so the forms
# hold them. They check a name's type and length and the number of names, never its characters, so
# that one odd name cannot lose the other facts of its form. No form has a docstring, because the
# schema would carry it to the model.
STRICT: Final = ConfigDict(frozen=True, strict=True, extra="forbid")
MAX_NAME: Final = 120  # the longest name in the recorded prospectuses has 68
MAX_UNDERWRITERS: Final = 40  # the most there is 8, and large offerings name more than 20


def _blank_is_null(text: str | None) -> str | None:
    """An empty text in a field that may be null is null."""
    return text if text is not None and text.strip() else None


Name = Annotated[str, Field(max_length=MAX_NAME)]
Quote = Annotated[str | None, AfterValidator(_blank_is_null)]
NameOrNull = Annotated[Name | None, AfterValidator(_blank_is_null)]


class NamedUnderwriter(BaseModel):
    model_config = STRICT

    quote: str
    name: Name


class UnderwritingForm(BaseModel):
    model_config = STRICT

    underwriters: Annotated[tuple[NamedUnderwriter, ...], Field(max_length=MAX_UNDERWRITERS)]
    commitment_quote: Quote
    commitment: Literal["firm_commitment", "best_efforts", "not_stated"]


class AuditorForm(BaseModel):
    model_config = STRICT

    auditor_quote: Quote
    auditor: NameOrNull
    location_quote: Quote
    location: NameOrNull


class VieForm(BaseModel):
    model_config = STRICT

    control_quote: Quote
    ended_quote: Quote
    none_quote: Quote
    answer: Literal["uses_one", "ended", "has_none", "not_stated"]
