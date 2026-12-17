"""The drafting script's scenario (D68, D88 commit 6R), kept here so the script stays under 300
lines: the nine v1 fact sets of runs 1 and 2, one tier for each of the seven recorded companies
and three tiers for two of them, built offline from the recorded fixtures with a fixed clock by
production's own builders (build_fact_set and build_writer_view), copying no rule. The body is the
script's own, moved byte for byte, so the script hands in its constants and its Draft under their
own names. Nothing here calls a model."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from listinglens.memo.build import build_fact_set
from listinglens.memo.view import WriterView, build_writer_view
from tests.memo_results import results_for
from tests.tools_stack import CIKS


def drafts_v1[T](
    DIRECTORY_TIER: Sequence[str], THREE_TIERS: Sequence[str], Draft: Callable[[str, WriterView], T]
) -> tuple[T, ...]:
    one = [
        (f"{label}.one", label, "check_dir" if label in DIRECTORY_TIER else "check_one")
        for label in sorted(CIKS)
    ]
    three = [(f"{label}.three", label, "check_three") for label in sorted(THREE_TIERS)]
    return tuple(
        Draft(name, build_writer_view(build_fact_set(results_for(label, check)).facts))
        for name, label, check in (*one, *three)
    )
