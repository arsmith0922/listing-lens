"""Each rule of list_red_flags' two notice views decided alone (D84): a view that fits, then one
field changed at a time, each change refused by the validator itself. A lookup's five fields under
each of its four statuses; a search not needed or failed with any field but its status and error
set; and a search that ran with its error, its sum, its rules versions, its listed lookups, its
not_read lookups and each count changed."""

from __future__ import annotations

from datetime import date

import pytest

from listinglens.core.errors import InputValidationError
from listinglens.domain.filing import FilingRef
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.tools.args import ListRedFlagsArgs
from listinglens.tools.models_notices import NoticeLookupView, NoticeSearchView
from listinglens.tools.project_route import cite
from tests.tools_stack import recorded_service

Fields = dict[str, object]
NAMES = ("filing", "accession_no", "document", "error", "not_read")
OUTSIDE = "0008888888-25-000001"
FILING = cite(
    FilingRef(
        accession_no=AccessionNumber.parse("0001213900-24-063028"),
        cik=Cik.parse(1705402),
        form_type="6-K",
        filed_date=date(2024, 7, 19),
    )
).model_dump()
SET: Fields = {
    "filing": FILING,
    "accession_no": OUTSIDE,
    "document": "x.htm",
    "error": "upstream_error",
    "not_read": "not_utf8",
}
FITS: dict[str, tuple[object, ...]] = {
    "limit_reached": (FILING, None, None, None, None),
    "unavailable": (FILING, None, "x.htm", "upstream_error", None),
    "not_read": (FILING, None, "x.htm", None, "not_utf8"),
    "not_in_record": (None, OUTSIDE, None, None, None),
}


def lookup(status: str, values: tuple[object, ...]) -> Fields:
    return {"status": status, **dict(zip(NAMES, values, strict=True))}


@pytest.fixture(scope="module")
def agm_search(tmp_path_factory: pytest.TempPathFactory) -> Fields:
    """AGM Group's notice search on the tool day, through the tool."""
    with recorded_service(tmp_path_factory.mktemp("agmh")) as (service, _, _):
        result = service.list_red_flags(ListRedFlagsArgs(cik="1705402"))
    return result.notice_search.model_dump()


CHANGES = [(status, name) for status in FITS for name in NAMES]


@pytest.mark.parametrize(("status", "name"), CHANGES, ids=[f"{s}-{n}" for s, n in CHANGES])
def test_each_lookup_field_is_decided_alone(status: str, name: str) -> None:
    fields = lookup(status, FITS[status])
    NoticeLookupView.model_validate(fields)
    changed = {**fields, name: SET[name] if fields[name] is None else None}
    with pytest.raises(InputValidationError):
        NoticeLookupView.model_validate(changed)


def _quiet(status: str) -> Fields:
    """A search not needed, or failed, with nothing else set."""
    return {
        "status": status,
        "error": "upstream_error" if status == "unavailable" else None,
        "truncated": False,
        "matched": 0,
        "read": 0,
        "limit_reached": 0,
        "not_in_record": 0,
        "text_rules": None,
        "reading_rules": None,
        "notice_lookups": (),
    }


QUIET = [
    ("error", "flipped"),
    ("truncated", True),
    *((count, 1) for count in ("matched", "read", "limit_reached", "not_in_record")),
    ("text_rules", "1"),
    ("reading_rules", "1"),
    ("notice_lookups", (lookup("limit_reached", FITS["limit_reached"]),)),
]
QUIET_CASES = [
    (status, name, value) for status in ("not_needed", "unavailable") for name, value in QUIET
]


@pytest.mark.parametrize(
    ("status", "name", "value"), QUIET_CASES, ids=[f"{s}-{n}" for s, n, _ in QUIET_CASES]
)
def test_a_search_not_needed_or_failed_sets_nothing_else(
    status: str, name: str, value: object
) -> None:
    fields = _quiet(status)
    NoticeSearchView.model_validate(fields)
    if name == "error":
        value = None if fields["error"] is not None else "upstream_error"
    with pytest.raises(InputValidationError):
        NoticeSearchView.model_validate({**fields, name: value})


def test_a_search_that_ran_has_exactly_its_fields(agm_search: Fields) -> None:
    NoticeSearchView.model_validate(agm_search)
    lookups = agm_search["notice_lookups"]
    assert isinstance(lookups, tuple) and len(lookups) == 2
    matched = agm_search["matched"]
    assert isinstance(matched, int)
    for wrong in (
        {"error": "upstream_error"},
        {"matched": matched + 1},
        {"text_rules": None},
        {"reading_rules": None},
        {"notice_lookups": lookups[1:]},
    ):
        with pytest.raises(InputValidationError):
            NoticeSearchView.model_validate({**agm_search, **wrong})


def test_no_more_lookups_not_read_than_were_read() -> None:
    unread = lookup("not_read", FITS["not_read"])
    fields = {
        **_quiet("read"),
        "matched": 1,
        "read": 1,
        "text_rules": "1",
        "reading_rules": "1",
        "notice_lookups": (unread,),
    }
    NoticeSearchView.model_validate(fields)
    with pytest.raises(InputValidationError):
        NoticeSearchView.model_validate({**fields, "notice_lookups": (unread, unread)})


@pytest.mark.parametrize("count", ["matched", "read", "limit_reached", "not_in_record"])
def test_a_negative_count_is_refused(agm_search: Fields, count: str) -> None:
    with pytest.raises(InputValidationError):
        NoticeSearchView.model_validate({**agm_search, count: -1})
