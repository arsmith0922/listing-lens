"""The v2 vocabularies of the fact schema (D88) are copies of the three new tools' Literals, and a
test pins each copy equal to its tool's own, in order, so a new tool member fails here until it is
decided (D45's precedent). The calibrated phrases are pinned to the route layer's own table, the
severity of each flag kind to the flag layer's, and the quoted kinds to the tool's."""

from __future__ import annotations

from typing import get_args

import pytest

from listinglens.domain.pathway import Pathway
from listinglens.flags.models import SEVERITY
from listinglens.memo import vocab_v2
from listinglens.routes.phrases import PHRASES
from listinglens.tools import models_flags, models_route, models_settle
from listinglens.tools.models_structure import FilerFormsView, IncorporationView
from tests.test_memo_vocab import members

PINS = [
    ("FilesAs", vocab_v2.FilesAs, FilerFormsView.model_fields["files_as"].annotation),
    ("Route", vocab_v2.Route, Pathway),
    ("Outcome", vocab_v2.Outcome, models_route.Outcome),
    ("Reason", vocab_v2.Reason, models_route.Reason),
    ("Stage", vocab_v2.Stage, models_route.Stage),
    ("SettleStatus", vocab_v2.SettleStatus, models_settle.SettleStatus),
    ("LookupFailure", vocab_v2.LookupFailure, models_route.LookupFailure),
    ("SearchStatus", vocab_v2.SearchStatus, models_route.LookupStatus),
    ("FlagKind", vocab_v2.FlagKind, models_flags.FlagKind),
    ("Severity", vocab_v2.Severity, models_flags.Severity),
    ("ContextKind", vocab_v2.ContextKind, models_flags.ContextKind),
    ("DeadlineStatus", vocab_v2.DeadlineStatus, models_flags.DeadlineStatus),
    ("Side", vocab_v2.Side, models_flags.Side),
    ("StopKind", vocab_v2.StopKind, models_flags.StopKind),
    ("Detail", vocab_v2.Detail, models_flags.Detail),
    ("QuoteKind", vocab_v2.QuoteKind, models_flags.QuoteKind),
]


@pytest.mark.parametrize(("name", "copy", "tool"), PINS, ids=[p[0] for p in PINS])
def test_each_v2_vocabulary_equals_its_tool_source_in_order(
    name: str, copy: object, tool: object
) -> None:
    assert members(copy) == members(tool), name


def test_as_of_is_the_two_timings_the_structure_tool_marks() -> None:
    served = get_args(IncorporationView.model_fields["as_of"].annotation)
    cutoff = get_args(FilerFormsView.model_fields["as_of"].annotation)
    assert members(vocab_v2.AsOf) == (*served, *cutoff) == ("record_as_served", "cutoff")


def test_the_phrases_are_the_calibrated_phrases_of_the_route_layer_in_order() -> None:
    calibrated = tuple(
        phrase.phrase
        for phrases in PHRASES.values()
        for phrase in phrases
        if phrase.status == "calibrated"
    )
    assert members(vocab_v2.Phrase) == calibrated
    assert len(calibrated) == 5


def test_each_search_reads_the_kinds_the_flags_tool_says_it_reads() -> None:
    assert vocab_v2.SEARCH_KINDS["notice"] == tuple(sorted(models_flags.QUOTED_FLAGS))
    reads = {kind for kinds in vocab_v2.SEARCH_KINDS.values() for kind in kinds}
    assert reads == set(models_flags.FLAG_QUOTES)
    assert set(vocab_v2.SEARCH_KINDS) == set(get_args(vocab_v2.SearchName))


def test_the_memo_owned_v2_vocabularies_are_pinned_as_literals() -> None:
    assert members(vocab_v2.Relation) == (
        "same",
        "differ",
        "among_candidates",
        "not_among_candidates",
        "not_established",
    )
    assert members(vocab_v2.SettledBy) == ("forms", "phrase")
    assert members(vocab_v2.WindowMark) == ("in", "before")
    assert members(vocab_v2.SearchName) == ("notice", "auditor", "going_concern")
    assert members(vocab_v2.LookupTool) == ("classify_pathway", "list_red_flags")
    assert members(vocab_v2.LookupName) == (
        "ipo_header",
        "counterparty",
        "form25",
        "settlement_document",
        "abandonment",
    )
    # Why a lookup fact exists: a tool's own failure, or a search past the limit of one call (D96).
    assert members(vocab_v2.LookupReason) == (*members(vocab_v2.LookupFailure), "limit_reached")


def test_the_severity_of_each_kind_is_the_flag_layers_own_in_order() -> None:
    assert dict(vocab_v2.SEVERITY) == SEVERITY
    assert tuple(vocab_v2.SEVERITY) == get_args(vocab_v2.FlagKind)
    medium = [kind for kind, severity in vocab_v2.SEVERITY.items() if severity == "medium"]
    assert medium == [
        "late_filing_notice",
        "auditor_change",
        "reported_auditor_change",
        "obligation_triggered",
    ]


def test_the_quoted_kinds_and_their_quotes_are_the_tools_own() -> None:
    assert dict(vocab_v2.FLAG_QUOTES) == models_flags.FLAG_QUOTES
    assert dict(vocab_v2.FLAG_QUOTES) == {
        "exchange_deficiency_notice": "text",
        "exchange_delisting_step": "text",
        "going_concern_doubt": "passage",
        "reported_auditor_change": "passage",
    }
