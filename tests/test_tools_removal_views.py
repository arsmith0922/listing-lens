"""classify_pathway's Form 25 lookups (D81): every view strict, frozen and closed; every field text
the approved one; a quote with TextLocator's exact keys; the status fitting its parts; each
recorded reading reaching the view value for value; and each class not read shown with its reason
and its quote (D83)."""

from __future__ import annotations

import inspect
from datetime import date
from typing import get_args

import pytest
from pydantic import BaseModel, ValidationError

from listinglens.core.errors import InputValidationError
from listinglens.domain.citation import TextLocator
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.reader.form25 import read_form25
from listinglens.tools import models_removal as mv
from listinglens.tools import models_route as mr
from listinglens.tools.echo import TOOL_CONFIG
from listinglens.tools.models_removal import Form25LookupView
from listinglens.tools.models_structure import SecRecordCitationView
from listinglens.tools.project_removal import form25_view
from tests.form25_oracles import ORACLES
from tests.removal_texts import REMOVAL_FIELDS
from tests.routes_records import FORM25, reading_of

VIEWS = {
    name: model
    for name, model in inspect.getmembers(mv, inspect.isclass)
    if issubclass(model, BaseModel) and model.__module__ == mv.__name__
}
FILING = SecRecordCitationView(
    cik="0001811210",
    field="filing",
    accession_no="0001354457-21-001150",
    form_type="25-NSE",
    filed_date=date(2021, 10, 12),
    index_url="https://www.sec.gov/Archives/edgar/data/1811210/000135445721001150/",
)


def test_every_view_is_strict_frozen_and_closed() -> None:
    assert set(VIEWS) == {
        "QuoteView",
        "ClassView",
        "UnreadClassView",
        "ProvisionView",
        "Form25LookupView",
    }
    for model in VIEWS.values():
        assert model.model_config == TOOL_CONFIG, model.__name__
    view = form25_view(FILING, "limit_reached", None, None)
    with pytest.raises(ValidationError):
        view.model_copy().__setattr__("status", "read")
    with pytest.raises(ValidationError):
        Form25LookupView.model_validate({**view.model_dump(), "quote": None})


def test_every_field_text_is_the_approved_one() -> None:
    published = {
        f"{name}.{field}": info.description
        for name, model in VIEWS.items()
        for field, info in model.model_fields.items()
    }
    assert published == REMOVAL_FIELDS
    assert all(text.isascii() for text in REMOVAL_FIELDS.values())


def test_a_quote_view_has_text_locator_s_exact_keys() -> None:
    assert list(VIEWS["QuoteView"].model_fields) == list(TextLocator.model_fields)


def test_the_failure_kinds_are_d80_s() -> None:
    assert get_args(mv.LookupFailure) == get_args(mr.LookupFailure)


@pytest.mark.parametrize(
    ("status", "error"),
    [("no_document", None), ("unavailable", "filing_not_found"), ("limit_reached", None)],
)
def test_a_status_with_nothing_read_fits_its_parts(
    status: mv.Form25Status, error: mv.LookupFailure | None
) -> None:
    view = form25_view(FILING, status, None, error)
    assert (view.document, view.effect, view.classes, view.error) == (None, None, (), error)


@pytest.mark.parametrize(
    "parts",
    [
        {"status": "read"},  # nothing read
        {"status": "unavailable"},  # no error
        {"status": "no_document", "error": "filing_not_found"},
        {"status": "limit_reached", "document": "primary_doc.xml"},
        {"status": "no_document", "not_read": "not_text"},
        {"status": "limit_reached", "unread": (mv.UnreadClassView(reason="too_long", quote=None),)},
    ],
)
def test_a_status_that_does_not_fit_its_parts_is_refused(parts: dict[str, object]) -> None:
    base = form25_view(FILING, "limit_reached", None, None).model_dump()
    with pytest.raises((InputValidationError, ValidationError)):
        Form25LookupView.model_validate({**base, **parts, "filing": FILING})


@pytest.mark.parametrize("stem", list(FORM25))
def test_each_recorded_reading_reaches_the_view_value_for_value(stem: str) -> None:
    reading = reading_of(stem)
    view = form25_view(FILING, "read", reading, None)
    oracle = ORACLES[FORM25[stem]]
    assert (view.document, view.text_rules, view.effect, view.not_read) == (
        oracle.document,
        "1",
        oracle.effect,
        None,
    )
    assert [(c.kind, c.quote.anchor_text) for c in view.classes] == list(oracle.classes)
    assert view.unread == ()
    assert view.provision is not None
    assert (view.provision.provision, view.provision.quote.anchor_text) == oracle.provision
    for found, shown in zip(reading.classes, view.classes, strict=True):
        assert shown.quote.model_dump() == {
            **found.quote.model_dump(),
            "cik": found.quote.cik.padded,
            "accession_no": found.quote.accession_no.dashed,
        }


def test_a_class_beside_common_equity_that_was_not_read_reaches_the_view() -> None:
    """Ruling 7 at the view: a delisting keeps the reason of the class beside it not read."""
    form = (
        b'<?xml version="1.0"?>\n<notificationOfRemoval><descriptionClassSecurity>Common Stock; '
        b"Gizmos</descriptionClassSecurity><ruleProvision>17 CFR 240.12d2-2(b)</ruleProvision>"
        b"</notificationOfRemoval>"
    )
    reading = read_form25(
        form, "primary_doc.xml", Cik.parse(1811210), AccessionNumber.parse(FILING.accession_no)
    )
    view = form25_view(FILING, "read", reading, None)
    assert (view.effect, view.not_read) == ("delisting", "unknown_class")
    assert [c.kind for c in view.classes] == ["common_equity"]
    assert [(u.reason, u.quote and u.quote.anchor_text) for u in view.unread] == [
        ("unknown_class", "Gizmos")
    ]
    gizmos = view.unread[0].quote
    assert gizmos is not None and gizmos.model_dump() == {
        **reading.unread[0].model_dump()["quote"],
        "cik": "0001811210",
        "accession_no": FILING.accession_no,
    }


def test_a_class_too_long_to_quote_reaches_the_view_with_no_quote() -> None:
    form = (
        b'<?xml version="1.0"?>\n<notificationOfRemoval><descriptionClassSecurity>Gizmos '
        + b"x" * 300
        + b"</descriptionClassSecurity></notificationOfRemoval>"
    )
    reading = read_form25(
        form, "primary_doc.xml", Cik.parse(1811210), AccessionNumber.parse(FILING.accession_no)
    )
    view = form25_view(FILING, "read", reading, None)
    assert (view.effect, view.not_read, view.classes) == ("not_read", "too_long", ())
    assert [(u.reason, u.quote) for u in view.unread] == [("too_long", None)]
