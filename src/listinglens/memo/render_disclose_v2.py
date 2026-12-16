from __future__ import annotations

from collections.abc import Mapping
from typing import Final

from listinglens.core.errors import RenderRefused
from listinglens.memo.facts import Fact
from listinglens.memo.narrative import Claim
from listinglens.memo.values import CountValue
from listinglens.memo.values_v2 import FlagValue

# Which flags a claim's disclosure lists (D88, ruling 18 and the commit 5 rulings 3e and 4): the
# flag facts in its refs, the flag facts its counts rest on (the counts of the window), and for a
# count of older flags the older flags the tool lists, all of them for flags.before.all and those
# of the count's severity for .high and .medium, never any for .omitted. Each once, in the fact
# set's order. Only refs are read, never basis: refs are what a claim is about. A count of older
# flags also says how many it holds beyond those it lists, which the page states in one line.
BEFORE: Final = "flags.before."
OMITTED: Final = "count.flags.before.omitted"
LISTING: Final = {"all": None, "high": "high", "medium": "medium"}


def _listed(facts: Mapping[str, Fact], severity: str | None) -> list[str]:
    """The older flags the tool lists, of one severity or of every one."""
    return [
        fact.id
        for fact in facts.values()
        if isinstance(fact.value, FlagValue)
        and fact.value.window == "before"
        and severity in (None, fact.value.severity)
    ]


def _omitted(facts: Mapping[str, Fact]) -> int:
    fact = facts.get(OMITTED)
    if fact is None or not isinstance(fact.value, CountValue):
        raise RenderRefused("count", "a set with no count of the older flags it omits")
    return fact.value.count


def claim_flags(claim: Claim, facts: Mapping[str, Fact]) -> tuple[tuple[str, ...], int]:
    """The flags a claim names or counts, in the fact set's order, and how many older flags its
    counts hold beyond those it lists: flags.before.omitted when the claim counts flags.before.all,
    otherwise each counted severity's count less its listed flags, added up. A number below zero is
    refused."""
    found: set[str] = set()
    beyond: dict[str, int] = {}
    for ref in claim.refs:
        fact = facts[ref]
        if isinstance(fact.value, FlagValue):
            found.add(ref)
            continue
        if not isinstance(fact.value, CountValue):
            continue
        found.update(r for r in fact.rests_on if isinstance(facts[r].value, FlagValue))
        part = fact.value.name.removeprefix(BEFORE)
        if not fact.value.name.startswith(BEFORE) or part not in LISTING:
            continue
        listed = _listed(facts, LISTING[part])
        found.update(listed)
        more = _omitted(facts) if part == "all" else fact.value.count - len(listed)
        if more < 0:
            raise RenderRefused("count", "a count of older flags below the flags it lists")
        beyond[part] = more
    more = beyond["all"] if "all" in beyond else sum(beyond.values())
    return tuple(sorted(found, key=lambda fact_id: facts[fact_id].order)), more
