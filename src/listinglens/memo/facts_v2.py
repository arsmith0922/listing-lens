from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Final

from listinglens.core.errors import FactInvalid
from listinglens.memo.citations import FactCitation
from listinglens.memo.ids import lookup_id
from listinglens.memo.quotes import PassageQuote, TextQuote, check_quotes
from listinglens.memo.values import CountValue
from listinglens.memo.values_v2 import FlagValue, FlagWindowValue, LookupValue

if TYPE_CHECKING:
    from listinglens.memo.facts import Fact

# What a memo-facts-v2 set must hold together beyond each fact's own rules (D88): the counts of
# flags agree with each other and with the flags listed (ruling 12), each flag sits on its side of
# the window, a lookup's id is built from its value, the route question rests on the route, and
# the quote table fits its flags.
WINDOW_COUNTS: Final = (
    "flags.window.all",
    "flags.window.high",
    "flags.window.medium",
    "flags.before.all",
    "flags.before.omitted",
)
KIND_COUNT: Final = "flags.window.kind."


def _check_window_marks(flags: Sequence[Fact], window: FlagWindowValue | None) -> None:
    """Each flag is in the window exactly when its date is in it, and before it otherwise."""
    for fact in flags:
        value = fact.value
        if not isinstance(value, FlagValue) or window is None:
            raise FactInvalid(fact.id, "a flag in a set with no flag window")
        inside = window.first_day <= value.on <= window.last_day
        before = value.on < window.first_day
        if (value.window == "in" and not inside) or (value.window == "before" and not before):
            raise FactInvalid(fact.id, "a flag's window mark disagrees with the window")


def _check_counts(counts: Mapping[str, int], flags: Sequence[FlagValue]) -> None:
    """flags.before.all is the older flags listed plus those omitted, and flags.window.all is the
    high and the medium flags of the window, and the sum of its kind counts (ruling 12)."""
    if any(name not in counts for name in WINDOW_COUNTS):
        raise FactInvalid("count.flags.window.all", "a flag window without its flag counts")
    listed = sum(1 for flag in flags if flag.window == "before")
    if counts["flags.before.all"] != listed + counts["flags.before.omitted"]:
        raise FactInvalid(
            "count.flags.before.all", "the older flags are not those listed and those omitted"
        )
    everything = counts["flags.window.all"]
    if everything != counts["flags.window.high"] + counts["flags.window.medium"]:
        raise FactInvalid("count.flags.window.all", "the window's flags are not high and medium")
    kinds = sum(count for name, count in counts.items() if name.startswith(KIND_COUNT))
    if everything != kinds:
        raise FactInvalid("count.flags.window.all", "the window's flags are not its kind counts")


def _check_lookup(fact: Fact, value: LookupValue) -> None:
    """lookup.<tool>.<lookup>, and .<n> for a lookup its tool lists more than once (ruling 4)."""
    tail = fact.id.removeprefix(f"lookup.{value.tool}.{value.lookup}")
    place = int(tail[1:]) if tail[:1] == "." and tail[1:].isdigit() else None
    if lookup_id(value, place) != fact.id:
        raise FactInvalid(fact.id, "the id is not built from the value")


def check_v2(
    facts: Sequence[Fact],
    quotes: Mapping[str, TextQuote | PassageQuote],
    table: Mapping[str, FactCitation],
) -> None:
    by_id = {fact.id: fact for fact in facts}
    flags = [fact for fact in facts if fact.kind == "flag"]
    window = by_id.get("flags.window")
    marks = window.value if window is not None else None
    _check_window_marks(flags, marks if isinstance(marks, FlagWindowValue) else None)
    if window is not None:
        counts = {
            fact.value.name: fact.value.count
            for fact in facts
            if isinstance(fact.value, CountValue)
        }
        _check_counts(counts, [f.value for f in flags if isinstance(f.value, FlagValue)])
    for fact in facts:
        if isinstance(fact.value, LookupValue):
            _check_lookup(fact, fact.value)
    question = by_id.get("route.question")
    if question is not None and question.rests_on != ("route",):
        raise FactInvalid(question.id, "the route question rests on the route alone")
    check_quotes(quotes, by_id, table)
