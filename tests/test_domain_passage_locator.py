"""The passage locator (D87): a verbatim span of the text of one passage of a large document, the
passage given by its bytes. Strict and frozen like the other locators, with a byte span and a
character span that are never empty or reversed, an anchor exactly as long as its span, and its
place in the Citation union by its kind."""

from __future__ import annotations

import pytest
from pydantic import BaseModel, ConfigDict, TypeAdapter, ValidationError

from listinglens.core.errors import InputValidationError
from listinglens.domain.citation import Citation, PassageLocator, TextLocator
from listinglens.domain.identifiers import AccessionNumber, Cik

REFUSED = (InputValidationError, ValidationError)
ANCHOR = "These conditions raise substantial doubt"


def _locator(**override: object) -> PassageLocator:
    fields: dict[str, object] = {
        "cik": Cik.parse(1935172),
        "accession_no": AccessionNumber.parse("0001213900-24-037684"),
        "document_name": "ea0204016-20f_xiaoicorp.htm",
        "section_label": "Going concern",
        "anchor_text": ANCHOR,
        "byte_start": 1723739,
        "byte_end": 1752145,
        "char_start": 3284,
        "char_end": 3284 + len(ANCHOR),
    }
    return PassageLocator.model_validate(fields | override)


class _Holder(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    citation: Citation


def test_a_passage_locator_constructs_is_hashable_and_frozen() -> None:
    locator = _locator()
    assert locator.kind == "passage" and locator == _locator() and len({locator, _locator()}) == 1
    field = "byte_start"
    with pytest.raises(ValidationError):
        setattr(locator, field, 0)
    with pytest.raises(ValidationError):
        PassageLocator.model_validate({**locator.model_dump(), "extra": "x"})


@pytest.mark.parametrize(
    ("byte_start", "byte_end"),
    [(-1, 10), (10, 10), (10, 9)],
    ids=["before_the_body", "empty", "reversed"],
)
def test_a_byte_span_that_is_empty_reversed_or_before_the_body_is_refused(
    byte_start: int, byte_end: int
) -> None:
    with pytest.raises(REFUSED):
        _locator(byte_start=byte_start, byte_end=byte_end)


@pytest.mark.parametrize(
    ("char_start", "char_end"),
    [(-1, len(ANCHOR) - 1), (5, 5), (9, 4)],
    ids=["before_the_text", "empty", "reversed"],
)
def test_a_character_span_that_is_empty_reversed_or_before_the_text_is_refused(
    char_start: int, char_end: int
) -> None:
    with pytest.raises(REFUSED):
        _locator(char_start=char_start, char_end=char_end)


def test_the_anchor_is_exactly_as_long_as_its_span() -> None:
    with pytest.raises(REFUSED):
        _locator(char_end=3284 + len(ANCHOR) + 1)
    with pytest.raises(REFUSED):
        _locator(anchor_text=ANCHOR + "s")


@pytest.mark.parametrize("field", ["document_name", "section_label", "anchor_text"])
def test_blank_text_is_refused(field: str) -> None:
    blank = " " * len(ANCHOR) if field == "anchor_text" else " "
    with pytest.raises(REFUSED):
        _locator(**{field: blank})


def test_strictness_refuses_loose_types() -> None:
    with pytest.raises(ValidationError):
        _locator(byte_start="1723739")
    with pytest.raises(ValidationError):
        _locator(cik=1935172)


def test_the_passage_locator_joins_the_citation_union_by_its_kind() -> None:
    adapter: TypeAdapter[Citation] = TypeAdapter(Citation)
    locator = _locator()
    assert adapter.validate_python(locator.model_dump()) == locator
    restored = _Holder.model_validate(_Holder(citation=locator).model_dump()).citation
    assert type(restored) is PassageLocator and restored == locator
    dumped = _Holder(citation=locator).model_dump()
    dumped["citation"]["kind"] = "text"  # a passage's fields under the text kind
    with pytest.raises(ValidationError):
        _Holder.model_validate(dumped)
    assert not isinstance(adapter.validate_python(locator.model_dump()), TextLocator)
