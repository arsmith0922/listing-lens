from __future__ import annotations

import pytest
from pydantic import ValidationError

from listinglens.core.errors import InputValidationError
from listinglens.domain.citation import TextLocator
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.removal import (
    DOCUMENT_REASONS,
    ClassFound,
    ProvisionFound,
    RemovalReading,
)

# The reading the route layer receives (D81): its effect fits its classes and its reason, and every
# quote is in its filing's document.
ACCESSION = AccessionNumber.parse("0001354457-21-001150")


def _assign(target: object, name: str, value: object) -> None:
    setattr(target, name, value)


def _quote(
    text: str = "Common Stock",
    cik: int = 1811210,
    document: str = "primary_doc.xml",
    accession: AccessionNumber = ACCESSION,
) -> TextLocator:
    return TextLocator(
        cik=Cik.parse(cik),
        accession_no=accession,
        document_name=document,
        section_label="Description of class of securities",
        anchor_text=text,
        char_start=10,
        char_end=10 + len(text),
    )


COMMON = ClassFound(kind="common_equity", quote=_quote())
WARRANTS = ClassFound(kind="warrants", quote=_quote("Warrants"))
BOX = ProvisionFound(provision="12d2-2(b)", quote=_quote("17 CFR 240.12d2-2(b)"))


def _reading(**changes: object) -> RemovalReading:
    fields: dict[str, object] = {
        "accession_no": ACCESSION,
        "document_name": "primary_doc.xml",
        "text_rules": "1",
        "effect": "delisting",
        "classes": (COMMON, WARRANTS),
        "not_read": None,
        "provision": BOX,
    }
    return RemovalReading.model_validate(fields | changes)


@pytest.mark.parametrize(
    "fields",
    [
        {},
        {"not_read": "unknown_class"},  # a class beside the common equity not read
        {"effect": "class_removal", "classes": (WARRANTS,)},
        {"effect": "not_read", "classes": (WARRANTS,), "not_read": "ambiguous_class"},
        {"effect": "not_read", "classes": (), "not_read": "no_class_field", "provision": None},
        {"effect": "not_read", "classes": (), "not_read": "not_utf8", "provision": None},
    ],
)
def test_a_reading_whose_effect_fits_is_made(fields: dict[str, object]) -> None:
    assert _reading(**fields).effect == fields.get("effect", "delisting")


@pytest.mark.parametrize(
    "fields",
    [
        {"effect": "class_removal"},  # common equity is a delisting
        {"effect": "not_read", "not_read": "unknown_class"},
        {"effect": "delisting", "classes": (WARRANTS,)},
        {"effect": "class_removal", "classes": (WARRANTS,), "not_read": "unknown_class"},
        {"effect": "not_read", "classes": (), "not_read": None},
        {"effect": "class_removal", "classes": (), "not_read": None},
        {"classes": (COMMON,), "not_read": "not_text"},  # a document reason beside a class
    ],
)
def test_a_reading_whose_effect_does_not_fit_is_refused(fields: dict[str, object]) -> None:
    with pytest.raises((InputValidationError, ValidationError)):
        _reading(**fields)


def test_the_document_reasons_are_the_three_that_concern_the_whole_document() -> None:
    assert frozenset({"not_text", "not_utf8", "no_class_field"}) == DOCUMENT_REASONS


@pytest.mark.parametrize(
    "quote",
    [
        _quote(document="other.xml"),
        _quote(accession=AccessionNumber.parse("0001354457-21-001151")),
    ],
    ids=["another_document", "another_filing"],
)
def test_a_quote_from_another_document_or_filing_is_refused(quote: TextLocator) -> None:
    with pytest.raises((InputValidationError, ValidationError)):
        _reading(classes=(ClassFound(kind="common_equity", quote=quote),))


def test_quotes_of_two_companies_are_refused() -> None:
    other = ClassFound(kind="warrants", quote=_quote("Warrants", cik=1841024))
    with pytest.raises((InputValidationError, ValidationError)):
        _reading(classes=(COMMON, other))


def test_the_reading_is_strict_frozen_and_closed() -> None:
    reading = _reading()
    with pytest.raises(ValidationError):
        _assign(reading, "effect", "class_removal")
    with pytest.raises(ValidationError):
        _reading(extra="x")
    with pytest.raises(ValidationError):
        _reading(effect="delisted")
    with pytest.raises(ValidationError):
        ClassFound.model_validate({"kind": "shares", "quote": _quote()})
