"""The views of list_red_flags' auditor-change and going-concern searches and of the auditor note
(D87 commit 3): strict, frozen and closed, each field text the approved draft, each literal the
layer's own, a passage quote with PassageLocator's exact keys, and every validator refusing one
field changed at a time on AGM Group's and L Catterton's results through the tool."""

from __future__ import annotations

import inspect
from datetime import UTC, datetime
from typing import get_args

import pytest
from pydantic import BaseModel, ValidationError

from listinglens.core.errors import InputValidationError
from listinglens.domain.citation import PassageLocator
from listinglens.domain.warning import AuditorOutcome, GoingConcernOutcome, PassageUnread
from listinglens.flags import models as fm
from listinglens.tools import models_flags as mf
from listinglens.tools import models_warnings as mw
from listinglens.tools.args import ListRedFlagsArgs
from listinglens.tools.echo import TOOL_CONFIG
from listinglens.tools.models_flags import FlagView, ListRedFlagsResult
from tests.notices_texts import NOTICES_FIELDS
from tests.removal_texts import REMOVAL_FIELDS
from tests.tools_stack import recorded_service
from tests.warnings_texts import NOTE_TEXT, WARNINGS_FIELDS

VIEWS = {
    name: model
    for name, model in inspect.getmembers(mw, inspect.isclass)
    if issubclass(model, BaseModel) and model.__module__ == mw.__name__
}
BAD = (InputValidationError, ValidationError)
Dump = dict[str, object]


@pytest.fixture(scope="module")
def results(tmp_path_factory: pytest.TempPathFactory) -> dict[str, ListRedFlagsResult]:
    found: dict[str, ListRedFlagsResult] = {}
    for stem, cik in (("agmh", "1705402"), ("lcaa", "1841024")):
        start = datetime(2026, 11, 25, 12, tzinfo=UTC)
        with recorded_service(tmp_path_factory.mktemp(stem), start=start) as (service, _, _):
            found[stem] = service.list_red_flags(ListRedFlagsArgs(cik=cik))
    return found


def test_every_view_is_strict_frozen_and_closed() -> None:
    assert set(VIEWS) == {
        "_Counts", "PassageQuoteView", "WarningMentionView", "WarningLookupView",
        "AuditorSearchView", "GoingConcernSearchView", "NoteFactView", "AuditorNoteView",
    }  # fmt: skip
    for model in VIEWS.values():
        assert model.model_config == TOOL_CONFIG, model.__name__


def test_every_field_text_is_the_approved_draft() -> None:
    published = {
        f"{name}.{field}": info.description
        for name, model in VIEWS.items()
        if not name.startswith("_")
        for field, info in model.model_fields.items()
    }
    assert published == WARNINGS_FIELDS
    reused = {*REMOVAL_FIELDS.values(), *NOTICES_FIELDS.values()}  # D81's and D84's own
    assert all(text.isascii() for text in WARNINGS_FIELDS.values())
    assert all(";" not in text for text in WARNINGS_FIELDS.values() if text not in reused)
    assert mw.AuditorNoteView.model_fields["text"].default == NOTE_TEXT and len(NOTE_TEXT) == 421


def test_each_literal_is_the_layer_s_own() -> None:
    assert get_args(mf.Detail) == get_args(fm.Detail)
    assert get_args(mw.NoteFactKind) == get_args(fm.NoteFactKind) == fm.NOTE_FACTS
    assert mf.DETAILS == fm.DETAILS
    auditor: frozenset[str] = frozenset(get_args(AuditorOutcome)) - {"change"}
    concern: frozenset[str] = frozenset(get_args(GoingConcernOutcome)) - {"existing", "alleviated"}
    assert auditor == mw.AUDITOR_REASONS and concern == mw.CONCERN_REASONS
    assert frozenset(get_args(mw.MentionReason)) == auditor | concern
    not_read = mw.WarningLookupView.model_fields["not_read"].annotation
    assert get_args(not_read) == (PassageUnread, type(None))
    passage = {k: v for k, v in mf.FLAG_QUOTES.items() if v == "passage"}
    assert set(passage) == {"going_concern_doubt", "reported_auditor_change"}
    assert {k for k, v in mf.CONTEXT_QUOTES.items() if v == "passage"} == {
        "going_concern_alleviated"
    }


def test_a_passage_quote_has_the_locator_s_exact_keys() -> None:
    assert set(mw.PassageQuoteView.model_fields) == set(PassageLocator.model_fields) | {"kind"}


def refused(model: type[BaseModel], dump: Dump, **changes: object) -> None:
    with pytest.raises(BAD):
        model.model_validate({**dump, **changes})


def test_each_search_view_refuses_counts_that_are_not_whole(
    results: dict[str, ListRedFlagsResult],
) -> None:
    search = results["agmh"].auditor_search.model_dump()
    concern = results["agmh"].going_concern_search.model_dump()
    mentions = list(search["mentions"])
    mw.AuditorSearchView.model_validate(search)
    counted: list[Dump] = [
        {"matched": 11}, {"read": 11, "matched": 11}, {"after_decision": 1},
        {"limit_reached": 1}, {"readings": 11}, {"mentions": mentions[:2]},
        {"mentions": [*mentions, mentions[0]]}, {"mentions": mentions[::-1]},
        {"text_rules": None}, {"error": "upstream_error"}, {"status": "not_needed"},
        {"mentions": [{**mentions[0], "reason": "hypothetical"}, *mentions[1:]]},
    ]  # fmt: skip
    for changes in counted:
        refused(mw.AuditorSearchView, search, **changes)
    mw.GoingConcernSearchView.model_validate(concern)
    lookups = list(concern["lookups"])
    wrong: list[Dump] = [
        {"limit_reached": 1}, {"lookups": lookups[:1]}, {"alleviations_beside": 5},
        {"read": 3}, {"reading_rules": "2", "text_rules": None},
    ]  # fmt: skip
    for changes in wrong:
        refused(mw.GoingConcernSearchView, concern, **changes)


def test_a_mention_and_a_lookup_hold_their_parts(results: dict[str, ListRedFlagsResult]) -> None:
    mention = results["agmh"].auditor_search.mentions[0].model_dump()
    other = results["agmh"].auditor_search.mentions[1].model_dump()
    refused(mw.WarningMentionView, mention, quote=other["quote"])
    lookup = results["agmh"].going_concern_search.lookups[0].model_dump()
    mw.WarningLookupView.model_validate(lookup)
    for changes in (
        {"document": None}, {"error": "upstream_error"}, {"not_read": "not_text"},
        {"status": "not_in_record"}, {"accession_no": "0001705402-20-000001"},
    ):  # fmt: skip
        refused(mw.WarningLookupView, lookup, **changes)


def test_the_note_holds_its_text_count_and_facts(results: dict[str, ListRedFlagsResult]) -> None:
    note = results["agmh"].auditor_note
    assert note is not None and note.covers == 6
    dump = note.model_dump()
    facts = list(dump["facts"])  # business_address, filer_category, filer_forms
    wrong: list[Dump] = [
        {"text": "x"}, {"covers": 0}, {"facts": facts[::-1]}, {"facts": facts[:2]},
        {"facts": []}, {"facts": [facts[0], facts[0]]},
    ]  # fmt: skip
    for changes in wrong:
        refused(mw.AuditorNoteView, dump, **changes)
    refused(mw.NoteFactView, facts[2], cite=facts[0]["cite"])
    refused(mw.NoteFactView, facts[0], cite=facts[2]["cite"])


def first(result: ListRedFlagsResult, kind: str) -> FlagView:
    return next(f for f in (*result.flags, *result.history) if f.kind == kind)


def test_a_flag_holds_its_quote_kind_detail_and_letter(
    results: dict[str, ListRedFlagsResult],
) -> None:
    agm = results["agmh"]
    change, doubt = first(agm, "reported_auditor_change"), first(agm, "going_concern_doubt")
    notice = first(agm, "exchange_deficiency_notice")
    assert change.quote is not None and notice.quote is not None
    text = notice.quote.model_copy(update={"accession_no": change.filing.accession_no})
    passage = change.quote.model_copy(update={"accession_no": notice.filing.accession_no})
    wrong: list[tuple[FlagView, Dump]] = [
        (change, {"detail": "company"}), (change, {"detail": None}),
        (doubt, {"detail": "dismissed"}), (doubt, {"auditor_letter": "x.htm"}),
        (change, {"quote": text.model_dump()}), (notice, {"quote": passage.model_dump()}),
        (notice, {"detail": "dismissed"}), (change, {"quote": None}),
    ]  # fmt: skip
    for view, changes in wrong:
        refused(mf.FlagView, view.model_dump(), **changes)


def test_the_result_holds_each_search_s_identity_and_the_note(
    results: dict[str, ListRedFlagsResult],
) -> None:
    agm = results["agmh"].model_dump()
    auditor, concern = dict(agm["auditor_search"]), dict(agm["going_concern_search"])
    note = dict(agm["auditor_note"])
    counts = [dict(c) for c in agm["flag_counts"]]
    looked = [{**c, "looked_for": c["kind"] != "reported_auditor_change"} for c in counts]
    for changes in (
        {"auditor_search": {**auditor, "mentions_omitted": 2}},
        {"going_concern_search": {**concern, "readings": 5, "matched": 7, "read": 5}},
        {"auditor_note": {**note, "covers": 5}},
        {"flag_counts": looked},
        {"auditor_search": {**auditor, "status": "unavailable", "error": "upstream_error"}},
    ):
        refused(ListRedFlagsResult, agm, **changes)
    lcaa = results["lcaa"].model_dump()
    beside = dict(lcaa["going_concern_search"])
    assert beside["alleviations_beside"] == 1
    refused(ListRedFlagsResult, lcaa, going_concern_search={**beside, "alleviations_beside": 0})
