"""list_red_flags' 6-K views (D84): strict, frozen and closed; every field text the approved one;
the quoted kinds the flags layer's; a quote exactly on a 6-K kind, from its own filing; the eight
6-K counts, the mentions and the lookups not_read adding up to what was read; looked_for false
exactly for the 6-K kinds when the search failed; each search and lookup status with exactly its
fields; the lists capped with whole counts, the hits outside the record shown by accession number
whatever their order; and one rules version per search."""

from __future__ import annotations

import inspect

import pytest
from pydantic import BaseModel

from listinglens.core.errors import InputValidationError
from listinglens.domain.identifiers import AccessionNumber
from listinglens.flags.notices import NOTICE_FLAGS
from listinglens.tools import models_notices as mn
from listinglens.tools.args import ListRedFlagsArgs
from listinglens.tools.echo import TOOL_CONFIG
from listinglens.tools.models_flags import (
    QUOTED_CONTEXT,
    QUOTED_FLAGS,
    ContextKindView,
    FlagView,
    ListRedFlagsResult,
)
from listinglens.tools.models_notices import MentionView, NoticeLookupView, NoticeSearchView
from listinglens.tools.project_notices import NoticeDocument, NoticeStep, notice_search_view
from tests.flags_rows import dated
from tests.notice_flags_support import hand_notice
from tests.notices_texts import NOTICES_FIELDS
from tests.tools_stack import recorded_service

VIEWS = {
    name: model
    for name, model in inspect.getmembers(mn, inspect.isclass)
    if issubclass(model, BaseModel) and model.__module__ == mn.__name__
}
BAD = InputValidationError  # each validator's own refusal, which pydantic never wraps
EIGHT = [
    (kind, where)
    for kind in ("exchange_deficiency_notice", "exchange_delisting_step")
    for where in ("in_window", "before_window")
] + [
    (kind, where)
    for kind in ("exchange_notice_matched", "regained_compliance")
    for where in ("in_window", "before_window")
]


@pytest.fixture(scope="module")
def results(tmp_path_factory: pytest.TempPathFactory) -> dict[str, ListRedFlagsResult]:
    """AGM Group's and GE's results on the tool day, through the tool."""
    found: dict[str, ListRedFlagsResult] = {}
    for stem, cik in (("agmh", "1705402"), ("ge", "40545")):
        with recorded_service(tmp_path_factory.mktemp(stem)) as (service, _, _):
            found[stem] = service.list_red_flags(ListRedFlagsArgs(cik=cik))
    return found


def test_every_view_is_strict_frozen_and_closed() -> None:
    assert set(VIEWS) == {"MentionView", "NoticeLookupView", "NoticeSearchView"}
    for model in VIEWS.values():
        assert model.model_config == TOOL_CONFIG, model.__name__


def test_every_field_text_is_the_approved_one() -> None:
    published = {
        f"{name}.{field}": info.description
        for name, model in VIEWS.items()
        for field, info in model.model_fields.items()
    }
    assert published == NOTICES_FIELDS
    assert all(text.isascii() and ";" not in text for text in NOTICES_FIELDS.values())


def test_the_quoted_kinds_are_the_ones_a_6_k_reading_gives() -> None:
    assert frozenset(NOTICE_FLAGS.values()) == QUOTED_FLAGS
    assert frozenset({"exchange_notice_matched", "regained_compliance"}) == QUOTED_CONTEXT


def test_a_quote_only_on_6_k_kinds_and_from_its_own_filing(
    results: dict[str, ListRedFlagsResult],
) -> None:
    agm = results["agmh"]
    six = [f for f in agm.flags if f.kind in QUOTED_FLAGS]
    other = next(f for f in agm.flags if f.kind not in QUOTED_FLAGS)
    quote = six[0].quote
    assert quote is not None
    own = quote.model_copy(update={"accession_no": other.filing.accession_no})
    for wrong in (
        {**six[0].model_dump(), "quote": None},  # dropped
        {**six[0].model_dump(), "quote": six[1].model_dump()["quote"]},  # another reading's
        {**other.model_dump(), "quote": own.model_dump()},  # on a kind no 6-K gives
    ):
        with pytest.raises(BAD):
            FlagView.model_validate(wrong)
    regained = next(c for c in agm.context if c.kind == "regained_compliance")
    letters = next(c for c in agm.context if c.kind == "comment_letter")
    entry = letters.cited[0]
    for kinds, cited in (
        (regained, ({**regained.cited[0].model_dump(), "quote": None},)),
        (
            letters,
            (
                {
                    **entry.model_dump(),
                    "quote": own.model_copy(
                        update={"accession_no": entry.filing.accession_no}
                    ).model_dump(),
                },
            ),
        ),
    ):
        fields = {**kinds.model_dump(), "cited": cited, "omitted": kinds.in_window - 1}
        with pytest.raises(BAD):
            ContextKindView.model_validate(fields)
    mention = agm.mentions[0]
    with pytest.raises(BAD):
        MentionView.model_validate({**mention.model_dump(), "quote": quote.model_dump()})


def _one_more(result: ListRedFlagsResult, kind: str, where: str, read: int) -> ListRedFlagsResult:
    """The result with one more 6-K of this kind counted here, and read moved by `read`."""
    fields = result.model_dump()
    counts = [
        c.model_copy(update={where: getattr(c, where) + (c.kind == kind)})
        for c in result.flag_counts
    ]
    context = [
        c.model_copy(
            update={where: getattr(c, where) + 1, "omitted": c.omitted + (where == "in_window")}
        )
        if c.kind == kind
        else c
        for c in result.context
    ]
    flags = list(result.flags)
    if kind in QUOTED_FLAGS and where == "in_window":
        flags.append(next(f for f in result.flags if f.kind == kind))
    omitted = result.history_omitted + (kind in QUOTED_FLAGS and where == "before_window")
    search = result.notice_search
    changed = search.model_copy(
        update={"read": search.read + read, "matched": search.matched + read}
    )
    return ListRedFlagsResult.model_validate(
        {
            **fields,
            "flags": tuple(f.model_dump() for f in flags),
            "flag_counts": tuple(c.model_dump() for c in counts),
            "history_omitted": omitted,
            "context": tuple(c.model_dump() for c in context),
            "notice_search": changed.model_dump(),
        }
    )


@pytest.mark.parametrize(("kind", "where"), EIGHT, ids=[f"{k}-{w}" for k, w in EIGHT])
def test_every_6_k_read_is_counted_once(
    results: dict[str, ListRedFlagsResult], kind: str, where: str
) -> None:
    """Each of the eight counts is a term of the sum: one more counted needs one more read."""
    assert _one_more(results["agmh"], kind, where, 1).notice_search.read == 21
    with pytest.raises(BAD):
        _one_more(results["agmh"], kind, where, 0)


def test_the_mentions_and_the_lookups_not_read_are_counted(
    results: dict[str, ListRedFlagsResult],
) -> None:
    agm = results["agmh"]
    fields = agm.model_dump()
    with pytest.raises(BAD):
        ListRedFlagsResult.model_validate({**fields, "mentions": fields["mentions"][1:]})
    search = agm.notice_search
    unread = NoticeLookupView(
        status="not_read",
        filing=agm.mentions[0].filing,
        accession_no=None,
        document="x.htm",
        error=None,
        not_read="no_phrase",
    )
    listed = search.model_copy(update={"notice_lookups": (unread, *search.notice_lookups)})
    with pytest.raises(BAD):  # a reading listed both as a mention and as not_read
        ListRedFlagsResult.model_validate({**fields, "notice_search": listed.model_dump()})


def _failed() -> NoticeSearchView:
    return NoticeSearchView(
        status="unavailable",
        error="upstream_error",
        truncated=False,
        matched=0,
        read=0,
        limit_reached=0,
        not_in_record=0,
        text_rules=None,
        reading_rules=None,
        notice_lookups=(),
    )


def test_looked_for_is_false_exactly_for_the_6_k_kinds_when_the_search_failed(
    results: dict[str, ListRedFlagsResult],
) -> None:
    ge = results["ge"]
    fields = ge.model_dump()

    def counts(false: frozenset[str]) -> tuple[object, ...]:
        return tuple(
            c.model_copy(update={"looked_for": c.kind not in false}).model_dump()
            for c in ge.flag_counts
        )

    failed = {**fields, "notice_search": _failed().model_dump()}
    assert ListRedFlagsResult.model_validate({**failed, "flag_counts": counts(QUOTED_FLAGS)})
    for false in (frozenset(), QUOTED_FLAGS | {"listing_notice"}):
        with pytest.raises(BAD):
            ListRedFlagsResult.model_validate({**failed, "flag_counts": counts(false)})
    with pytest.raises(BAD):  # a search that ran looked for every kind
        ListRedFlagsResult.model_validate({**fields, "flag_counts": counts(QUOTED_FLAGS)})


def test_each_search_status_has_exactly_its_fields(results: dict[str, ListRedFlagsResult]) -> None:
    read = results["agmh"].notice_search.model_dump()
    for wrong in (
        {**_failed().model_dump(), "error": None},
        {**_failed().model_dump(), "status": "not_needed"},
        {**_failed().model_dump(), "read": 1, "matched": 1},
        {**read, "error": "upstream_error"},
        {**read, "matched": 23},
        {**read, "text_rules": None},
        {**read, "reading_rules": None},
        {**read, "notice_lookups": read["notice_lookups"][1:]},
    ):
        with pytest.raises(BAD):
            NoticeSearchView.model_validate(wrong)


def test_each_lookup_status_has_exactly_its_fields(results: dict[str, ListRedFlagsResult]) -> None:
    filing = results["agmh"].mentions[0].filing.model_dump()
    fits = {
        "limit_reached": (filing, None, None, None, None),
        "unavailable": (filing, None, "x.htm", "upstream_error", None),
        "not_read": (filing, None, "x.htm", None, "not_utf8"),
        "not_in_record": (None, "0008888888-25-000001", None, None, None),
    }
    names = ("filing", "accession_no", "document", "error", "not_read")
    for status, values in fits.items():
        NoticeLookupView.model_validate({"status": status, **dict(zip(names, values, strict=True))})
        for wrong in fits.values():
            if wrong != values:
                with pytest.raises(BAD):
                    NoticeLookupView.model_validate(
                        {"status": status, **dict(zip(names, wrong, strict=True))}
                    )
    # Each status with its own fields but one changed: an error alone decides each of these.
    for status, values in (
        ("unavailable", (filing, None, "x.htm", None, None)),
        ("not_read", (filing, None, "x.htm", "upstream_error", "not_utf8")),
        ("limit_reached", (filing, None, None, "upstream_error", None)),
    ):
        with pytest.raises(BAD):
            NoticeLookupView.model_validate(
                {"status": status, **dict(zip(names, values, strict=True))}
            )


def _accessions(count: int) -> tuple[AccessionNumber, ...]:
    return tuple(AccessionNumber.parse(f"0008888888-15-{n:06d}") for n in range(1, count + 1))


def test_the_lists_are_capped_at_ten_and_shown_by_accession_number() -> None:
    rows = tuple(dated(n, "6-K", f"2015-01-{n:02d}") for n in range(1, 13))
    for outside in (_accessions(12), _accessions(12)[::-1]):
        view = notice_search_view(NoticeStep("read", limit_reached=rows, not_in_record=outside))
        assert (view.matched, view.limit_reached, view.not_in_record) == (12, 12, 12)
        shown = [lookup.accession_no for lookup in view.notice_lookups if lookup.accession_no]
        assert shown == [a.dashed for a in _accessions(10)]
        assert view.listed("limit_reached") == 10
    fields = view.model_dump()
    for cut in (9, 11):
        listed = fields["notice_lookups"]
        lookups = (*listed[:cut], *listed[10:]) if cut < 10 else (listed[0], *listed)
        with pytest.raises(BAD):
            NoticeSearchView.model_validate({**fields, "notice_lookups": lookups})


def test_a_search_s_readings_share_one_rules_version() -> None:
    first, second = dated(1, "6-K", "2025-03-10"), dated(2, "6-K", "2025-06-10")
    other = hand_notice(second, "regained").model_copy(update={"text_rules": "2"})
    documents = (
        NoticeDocument(first, "a.htm", hand_notice(first, "deficiency")),
        NoticeDocument(second, "b.htm", other),
    )
    with pytest.raises(InputValidationError):
        notice_search_view(NoticeStep("read", documents=documents))
