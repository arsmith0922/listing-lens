"""The disclosures of a v2 page (D88, ruling 18 and the commit 5 rulings 3e and 4): which flags a
claim names or counts, in the fact set's order, under which label, and how many older flags its
count holds beyond those it lists. AGM Group's seven are held against flag ids written by hand."""

from __future__ import annotations

from typing import Final

import pytest

from listinglens.core.errors import RenderRefused
from listinglens.memo.facts import Fact
from listinglens.memo.narrative import Claim
from listinglens.memo.render_disclose_v2 import claim_flags
from listinglens.memo.render_fill_v2 import render_memo_v2
from listinglens.memo.render_page_v2 import page_html_v2
from listinglens.memo.render_text_v2 import to_text_v2
from listinglens.memo.values import CountValue
from tests.memo_v2_draft import agmh_draft
from tests.page_support import PROVENANCE, STAMP
from tests.render_v2_support import agmh_memo, facts_v2, memo_of
from tests.test_memo_page_v2 import HEADER, details_of

D = "exchange_deficiency_notice"
S = "exchange_delisting_step"
M = "missed_annual_report"
L = "late_filing_notice"
A = "reported_auditor_change"
G = "going_concern_doubt"


def ids(*flags: tuple[str, str, str]) -> tuple[str, ...]:
    return tuple(f"flag.{kind}.{day}.{accession}" for kind, day, accession in flags)


NOTICES: Final = ids(
    (D, "2026-10-13", "0001185185-26-004716"),
    (D, "2026-05-26", "0001185185-26-002113"),
    (D, "2025-03-19", "0001213900-25-025133"),
    (D, "2024-07-19", "0001213900-24-063028"),
    (D, "2024-05-24", "0001213900-24-046674"),
)
MISSED: Final = ids(
    (M, "2026-05-29", "0001213900-25-042324"), (M, "2024-05-29", "0001213900-23-085777")
)
STEPS: Final = ids(
    (S, "2025-06-09", "0001213900-25-052376"), (S, "2025-04-04", "0001213900-25-029052")
)
LATE_AND_AUDITOR: Final = ids(
    (L, "2026-04-30", "0001185185-26-001656"),
    (L, "2025-04-28", "0001213900-25-036151"),
    (A, "2024-05-10", "0001213900-24-041757"),
    (L, "2024-04-30", "0001213900-24-037829"),
    (A, "2024-03-27", "0001213900-24-026255"),
)
WINDOW: Final = (
    *(NOTICES[0], MISSED[0], NOTICES[1], *STEPS, NOTICES[2], NOTICES[3], MISSED[1], NOTICES[4]),
    *LATE_AND_AUDITOR,
)
HISTORY: Final = ids(
    (D, "2023-08-08", "0001213900-23-064579"),
    (A, "2023-07-06", "0001213900-23-055185"),
    (M, "2023-05-29", "0001213900-22-027279"),
    (D, "2023-05-19", "0001213900-23-041607"),
    (L, "2023-05-01", "0001213900-23-034755"),
    (L, "2022-05-02", "0001213900-22-022891"),
    (A, "2022-04-11", "0001213900-22-019073"),
    (G, "2021-09-29", "0001213900-21-050614"),
    (G, "2021-04-22", "0001213900-21-022596"),
    (D, "2020-04-01", "0001213900-20-008272"),
)
# Each disclosure of the hand-built draft: its flags, its label, how many have a quote, the line.
AGMH: Final = (
    (WINDOW, "Filings and quotes", 9, 0),
    (NOTICES, "Filings and quotes", 5, 0),
    (MISSED, "Filings", 0, 0),
    (STEPS, "Filings and quotes", 2, 0),
    (LATE_AND_AUDITOR, "Filings and quotes", 2, 0),
    (HISTORY, "Filings and quotes", 7, 3),
    ((NOTICES[0], MISSED[0]), "Filings and quotes", 1, 0),
)
MORE_3: Final = "<p>3 more older flags are counted but not listed here.</p>"


def test_each_disclosure_of_the_agmh_draft_lists_its_flags_in_order_under_its_label() -> None:
    sections = agmh_memo().sections
    shown = [c.disclosure for s in sections for c in s.claims if c.disclosure is not None]
    assert [s.name for s in sections if any(c.disclosure for c in s.claims)] == ["red_flags"]
    assert len(shown) == len(AGMH)
    for disclosure, (flags, label, quoted, more) in zip(shown, AGMH, strict=True):
        assert tuple(flag.flag.fact_id for flag in disclosure.flags) == flags
        assert disclosure.label == label and disclosure.more == more
        assert sum(flag.quote is not None for flag in disclosure.flags) == quoted


def test_the_older_flags_claim_ends_with_the_three_its_count_holds_beyond_those_listed() -> None:
    sixth = details_of("agmh")[5]
    assert sixth.endswith(MORE_3 + "\n</details>")
    assert sum(details.count(MORE_3) for details in details_of("agmh")) == 1


def _with_count(name: str, count: int) -> dict[str, Fact]:
    facts = {fact.id: fact for fact in facts_v2("agmh").facts}
    fact = facts[f"count.{name}"]
    assert isinstance(fact.value, CountValue)
    facts[fact.id] = fact.model_copy(
        update={"value": fact.value.model_copy(update={"count": count})}
    )
    return facts


def _claim(*refs: str) -> Claim:
    return Claim(kind="fact", text="The record shows this.", refs=refs, basis=())


def test_one_omitted_flag_gives_the_singular_line_and_none_gives_no_line() -> None:
    facts = _with_count("flags.before.omitted", 1)
    edited = facts_v2("agmh").model_copy(update={"facts": tuple(facts.values())})
    page = page_html_v2(render_memo_v2(agmh_draft(), edited), PROVENANCE, HEADER, STAMP)
    assert "<p>1 more older flag is counted but not listed here.</p>\n</details>" in page
    assert "more older flags are counted" not in page
    luckin = memo_of("luckin")
    (only,) = [c.disclosure for s in luckin.sections for c in s.claims if c.disclosure]
    assert len(only.flags) == 6 and only.more == 0


def test_a_count_of_one_severity_gives_its_count_less_its_listed_flags() -> None:
    facts = {fact.id: fact for fact in facts_v2("agmh").facts}
    high, more = claim_flags(_claim("count.flags.before.high"), facts)
    assert high == tuple(i for i in HISTORY if i.split(".")[1] in (D, G, M)) and more == 0
    medium, more = claim_flags(_claim("count.flags.before.medium"), facts)
    assert medium == tuple(i for i in HISTORY if i.split(".")[1] in (L, A)) and more == 3
    _, more = claim_flags(_claim("count.flags.before.high"), _with_count("flags.before.high", 8))
    assert more == 2
    both, more = claim_flags(_claim("count.flags.before.high", "count.flags.before.medium"), facts)
    assert both == HISTORY and more == 3
    _, more = claim_flags(_claim("count.flags.before.omitted"), facts)
    assert more == 0


@pytest.mark.parametrize(("name", "count"), [("flags.before.high", 5), ("flags.before.medium", 3)])
def test_a_count_below_the_flags_it_lists_is_refused(name: str, count: int) -> None:
    with pytest.raises(RenderRefused):
        claim_flags(_claim(f"count.{name}"), _with_count(name, count))


def test_refs_alone_decide_a_disclosure_never_basis() -> None:
    facts = {fact.id: fact for fact in facts_v2("agmh").facts}
    claim = Claim(kind="inference", text="It follows.", refs=(NOTICES[0],), basis=(MISSED[0],))
    assert claim_flags(claim, facts) == ((NOTICES[0],), 0)
    assert claim_flags(_claim("count.flags.before.omitted"), facts) == ((), 0)


def test_the_text_shows_no_disclosure() -> None:
    text = to_text_v2(agmh_memo())
    assert "Filings and quotes" not in text and "counted but not listed" not in text
