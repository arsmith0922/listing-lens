from __future__ import annotations

from collections.abc import Sequence
from typing import Final, get_args

from listinglens.core.errors import FactInvalid
from listinglens.memo import vocab, vocab_v2
from listinglens.memo.citations import FactCitation, SecRecordCite
from listinglens.memo.fact_value import FactValue
from listinglens.memo.ids import flag_id
from listinglens.memo.values import CountValue
from listinglens.memo.values_v2 import (
    AuditorNoteValue,
    BusinessAddressValue,
    DeadlinesValue,
    FilerCategoryValue,
    FilerFormsValue,
    FlagValue,
    FlagWindowValue,
    IncorporationValue,
    LookupValue,
    RouteQuestionValue,
    SearchValue,
)

# What each v2 kind must be beyond its value's shape (D88): its lead mark, decided from its own
# value (ruling 6), and the fields of the submissions record it cites. Every v2 fact cites that
# record only: a company fact its own field, a flag its filing row (and the late report's row), a
# lookup the filing it could not read, and the route, the window, the deadlines and the searches
# the list of filings the tools read. Counts of flags cite the flags they count, and the tool's
# own numbers and every zero count the list of filings (counts.py).
KINDS: Final = frozenset(get_args(vocab.FactKind)[vocab.V1_KINDS :])
ALWAYS_PRIMARY: Final = frozenset(
    {"incorporation", "business_address", "filer_forms", "filer_category", "route", "lookup"}
)
PRIMARY_RELATIONS: Final = frozenset({"differ", "among_candidates", "not_among_candidates"})
OWN_FIELD: Final = {
    "incorporation": "state_of_incorporation",
    "business_address": "business_address",
    "filer_category": "filer_category",
}
ROW: Final = "filing"
LIST: Final = "filings"


def lead(value: FactValue) -> vocab.Lead:
    """The lead mark of a fact of a v2 kind."""
    if value.type in ALWAYS_PRIMARY:
        return "primary"
    if isinstance(value, RouteQuestionValue):
        return "primary" if value.relation in PRIMARY_RELATIONS else "secondary"
    if isinstance(value, FlagValue):
        return "primary" if value.severity == "high" and value.window == "in" else "secondary"
    if isinstance(value, DeadlinesValue):
        return "context" if value.status == "computed" else "primary"
    if isinstance(value, SearchValue):
        failed = value.status == "unavailable" or value.truncated or value.unavailable > 0
        return "primary" if failed else "context"
    return "secondary"  # the flag window and the auditor note


def count_lead(value: CountValue) -> vocab.Lead | None:
    """The lead mark of a count of flags, or None for a count of another kind."""
    if value.name == "flags.window.all":
        return "primary"
    if value.name == "flags.before.all":
        return "primary" if value.count > 0 else "context"
    if value.flag is not None:
        return "primary" if vocab_v2.SEVERITY[value.flag] == "medium" else "context"
    return None


def _fields(value: FactValue) -> list[str] | None:
    """The record fields a v2 fact cites, sorted, one entry per citation. None for the route and
    its question, which cite the list of filings and any number of filing rows."""
    if isinstance(value, IncorporationValue | BusinessAddressValue | FilerCategoryValue):
        return [OWN_FIELD[value.type]]
    if isinstance(value, FilerFormsValue):
        return [ROW, LIST] if value.form_type is not None else [LIST]
    if isinstance(value, LookupValue):
        return [ROW]
    if isinstance(value, FlagValue):
        return [ROW, ROW] if value.report_filed is not None else [ROW]
    if isinstance(value, DeadlinesValue):
        return [ROW, LIST] if value.stopped_by is not None else [LIST]
    if isinstance(value, AuditorNoteValue):
        held = {
            "business_address": value.business_address is not None,
            "filer_category": value.filer_category is not None,
            ROW: value.filer_forms is not None,
        }
        return sorted(field for field, there in held.items() if there)
    if isinstance(value, FlagWindowValue | SearchValue):
        return [LIST]
    return None


def _check_flag(fact_id: str, value: FlagValue, rows: list[SecRecordCite]) -> None:
    """One row is the flag's own filing, the one its id is built from. The other, if any, is the
    late report's."""
    own = [
        row
        for row in rows
        if row.accession_no is not None
        and flag_id(value, row.accession_no) == fact_id
        and (row.form_type, row.filed_date) == (value.form_type, value.filed)
    ]
    others = [row for row in rows if row not in own]
    report = [row.filed_date for row in others]
    wanted = [] if value.report_filed is None else [value.report_filed]
    if len(own) != 1 or report != wanted:
        raise FactInvalid(fact_id, "a flag's filing citations disagree with the flag")


def check_citations(fact_id: str, value: FactValue, cites: Sequence[FactCitation]) -> None:
    """A v2 fact cites the fields of the submissions record its kind cites, and a filing row it
    cites agrees with the value where the value names the filing."""
    records = [c for c in cites if isinstance(c, SecRecordCite) and c.record == "submissions"]
    if len(records) != len(cites):
        raise FactInvalid(fact_id, "its citations are not of the kinds this kind of fact cites")
    fields = sorted(record.field for record in records)
    wanted = _fields(value)
    if wanted is None:
        fits = fields.count(LIST) == 1 and set(fields) <= {LIST, ROW}
    else:
        fits = fields == wanted
    if not fits:
        raise FactInvalid(fact_id, "a record citation names another field")
    rows = [record for record in records if record.field == ROW]
    if isinstance(value, FilerFormsValue) and any(
        (row.form_type, row.filed_date) != (value.form_type, value.filed) for row in rows
    ):
        raise FactInvalid(fact_id, "a filing citation disagrees with the filing")
    if isinstance(value, FlagValue):
        _check_flag(fact_id, value, rows)
