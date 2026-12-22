"""list_red_flags' views (D82): strict, frozen and closed; every field text and the scope note the
approved ones; each literal the flags layer's own; the caps (the window's flags never capped, the
latest ten of the history and the latest five per context kind in the window cited, every count
whole); and the validators that tie the counts, the cutoff and the deadline facts together."""

from __future__ import annotations

import inspect
from datetime import date
from typing import get_args

import pytest
from pydantic import BaseModel, ValidationError

from listinglens.core.errors import InputValidationError
from listinglens.flags import models as fm
from listinglens.flags.deadlines import Side
from listinglens.issuer.models import FilesAs
from listinglens.tools import models_flags as mf
from listinglens.tools.echo import TOOL_CONFIG
from listinglens.tools.models_flags import DeadlinesView, ListRedFlagsResult
from listinglens.tools.project_abandonment import AbandonmentStep
from listinglens.tools.project_flags import flags_result
from listinglens.tools.project_notices import NOT_SEARCHED
from listinglens.tools.project_route import NOT_NEEDED
from listinglens.tools.warnings_step import AuditorStep, ConcernStep, WarningStep
from tests.conftest import RepositoryFactory
from tests.flags_oracles_more import PUDA_2026_11_25, TRANS_AMERICAN_2026_11_25
from tests.flags_rows import dated, hand_flags, recorded
from tests.flags_texts import FLAGS_FIELDS, FLAGS_SCOPE_NOTE
from tests.test_tools_route_projection import echo

VIEWS = {
    name: model
    for name, model in inspect.getmembers(mf, inspect.isclass)
    if issubclass(model, BaseModel) and model.__module__ == mf.__name__
}
DAY = date(2026, 11, 25)
UNSEARCHED: tuple[AuditorStep, ConcernStep, AbandonmentStep] = (
    WarningStep("not_needed"),
    WarningStep("not_needed"),
    AbandonmentStep(),
)


def project(factory: RepositoryFactory, stem: str) -> ListRedFlagsResult:
    found = recorded(factory, stem, DAY.isoformat())
    return flags_result(echo(stem), DAY, found, NOT_NEEDED, (), NOT_SEARCHED, *UNSEARCHED)


def test_every_view_is_strict_frozen_and_closed() -> None:
    assert set(VIEWS) == {
        "ListRedFlagsResult", "FlagWindowView", "FlagView", "FlagCountView", "ContextKindView",
        "ContextEntryView", "DeadlinesView", "StopView",
    }  # fmt: skip
    for model in VIEWS.values():
        assert model.model_config == TOOL_CONFIG, model.__name__


def test_every_field_text_is_the_approved_one() -> None:
    published = {
        f"{name}.{field}": info.description
        for name, model in VIEWS.items()
        for field, info in model.model_fields.items()
        if not (name == "ListRedFlagsResult" and field in ("company", "evaluated_on"))
    }
    assert published == FLAGS_FIELDS
    assert all(text.isascii() for text in FLAGS_FIELDS.values())


def test_the_scope_note_is_the_approved_one() -> None:
    assert ListRedFlagsResult.model_fields["scope_note"].default == FLAGS_SCOPE_NOTE
    assert FLAGS_SCOPE_NOTE.isascii()


def test_each_literal_is_the_flags_layer_s_own() -> None:
    pairs: dict[str, tuple[object, object]] = {
        "FlagKind": (mf.FlagKind, fm.FlagKind),
        "Severity": (mf.Severity, fm.Severity),
        "ContextKind": (mf.ContextKind, fm.ContextKind),
        "MatchedBy": (mf.MatchedBy, fm.MatchedBy),
        "DeadlineStatus": (mf.DeadlineStatus, fm.DeadlineStatus),
        "StopKind": (mf.StopKind, fm.StopKind),
    }
    for name, (view, layer) in pairs.items():
        assert get_args(view) == get_args(layer), name
    assert get_args(mf.Side) == get_args(Side)
    assert set(get_args(Side)) == set(get_args(FilesAs)) - {"no_deciding_filing"}


def test_the_history_cites_its_latest_ten_and_counts_every_one(
    repository_factory: RepositoryFactory,
) -> None:
    """Puda at 2026-11-25: 18 flags before the window, the newest ten cited."""
    result = project(repository_factory, "puda")
    history = PUDA_2026_11_25[1]
    assert [f.on.isoformat() for f in result.history] == [f.on for f in history[:10]]
    assert (len(result.history), result.history_omitted) == (10, 8)
    assert sum(c.before_window for c in result.flag_counts) == 18


def test_the_window_s_flags_are_never_capped(repository_factory: RepositoryFactory) -> None:
    result = project(repository_factory, "trans_american")
    assert len(result.flags) == len(TRANS_AMERICAN_2026_11_25[0]) == 14
    medium = {f.kind for f in result.flags if f.severity == "medium"}
    assert medium == {"late_filing_notice", "auditor_change", "obligation_triggered"}


def test_the_context_cites_its_latest_five_per_kind_and_counts_every_one() -> None:
    notices = [dated(n, "8-K", f"2025-0{n}-02", "5.02") for n in range(1, 8)]
    found = hand_flags(*notices, cutoff=DAY.isoformat())
    result = flags_result(echo("ge"), DAY, found, NOT_NEEDED, (), NOT_SEARCHED, *UNSEARCHED)
    officer = result.context[0]
    assert (officer.kind, officer.in_window, len(officer.cited), officer.omitted) == (
        "officer_change",
        7,
        5,
        2,
    )
    assert [e.filing.filed_date for e in officer.cited] == [
        date(2025, n, 2) for n in (7, 6, 5, 4, 3)
    ]


def test_the_counts_and_the_cutoff_are_whole(repository_factory: RepositoryFactory) -> None:
    result = project(repository_factory, "agmh")
    fields = result.model_dump()
    for wrong in (
        {"history_omitted": 1},
        {"flags": fields["flags"][1:]},
        {"flag_counts": fields["flag_counts"][::-1]},
        {"context": fields["context"][::-1]},
        {"cutoff": date(2026, 11, 24)},
    ):
        with pytest.raises((InputValidationError, ValidationError)):
            ListRedFlagsResult.model_validate({**fields, **wrong})
    with pytest.raises(InputValidationError):
        flags_result(
            echo("agmh"),
            date(2026, 11, 26),
            recorded(repository_factory, "agmh", "2026-11-25"),
            NOT_NEEDED,
            (),
            NOT_SEARCHED,
            *UNSEARCHED,
        )


def test_the_deadline_view_fits_its_status(repository_factory: RepositoryFactory) -> None:
    computed = project(repository_factory, "lcaa").deadlines.model_dump()
    assert computed["stopped_by"]["kind"] == "form_15"
    for wrong in (
        {"next_deadline": date(2027, 4, 29)},
        {"stopped_by": None},
        {"status": "no_annual_report"},
        {"side": None},
    ):
        with pytest.raises((InputValidationError, ValidationError)):
            DeadlinesView.model_validate({**computed, **wrong})
