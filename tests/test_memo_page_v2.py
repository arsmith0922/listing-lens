"""The v2 memo page (D88, commit 5b): AGM Group's page pinned by its digest, the v2 style as v1's
and exactly the four approved lines with v1's kept byte for byte, the policy naming the v2 style's
hash, the footer counting v2's rules, each section's notes before its claims, and each disclosure
closed after its claim with its flags' lines linked and their quotes escaped, a quoted flag linked
to its quote's own document with the quote highlighted (commit 5c)."""

from __future__ import annotations

import base64
import hashlib
import re
from functools import cache
from typing import Final

import pytest

from listinglens.core.errors import RenderRefused
from listinglens.memo import render_page_v2
from listinglens.memo.build import build_fact_set_v2
from listinglens.memo.render_page_css import PAGE_CSS, PAGE_CSS_V2, style_hash
from listinglens.memo.render_page_head import page_header
from listinglens.memo.render_page_v2 import page_html_v2
from listinglens.workflow.page import memo_page
from tests.memo_results_v2 import results_v2
from tests.page_support import PROVENANCE, STAMP, page_of, walk
from tests.record_support_v2 import agmh_built, record_v2
from tests.render_v2_support import agmh_memo, memo_of
from tests.test_memo_page_safety import csp_of

HEADER: Final = page_header(agmh_built().context, agmh_built().facts)
DIGEST: Final = "bc71187e6c61d61ae00ea7542fc1461aaa0ec5913e850a1bd8f4ffdc83f38a83"
SIZE: Final = 48_263
V1_HASH: Final = "sha256-CUvhEPvpVHZSoQ5vwtvq7pAIO58GWOJAqhZ/qEZLp0c="
V2_HASH: Final = "sha256-owhvOwsjz7Q6OEBvErhxmazoUesjNM8oaBa9w6QYYh0="
# The four approved lines, typed fresh.
V2_LINES: Final = (
    "details { margin: 0 0 0.8rem\x3b font-size: 0.9375rem\x3b }",
    "summary { cursor: pointer\x3b color: var(--quiet)\x3b font-variant-caps: all-small-caps\x3b"
    " letter-spacing: 0.08em\x3b }",
    "details a { color: inherit\x3b }",
    ".quote { padding-left: 1.25rem\x3b border-left: 1px solid var(--rule)\x3b }",
)
SEC: Final = "https://www.sec.gov/Archives/edgar/data/1705402/"
REL: Final = 'rel="noopener noreferrer"'
# The October 13, 2026 quote's own document and the fragment that highlights it, typed by hand.
OCTOBER_13: Final = (
    "https://www.sec.gov/Archives/edgar/data/1705402/000118518526004716/agmhex99-1.htm"
    "#:~:text=bid%20price%20per%20share%20of,in%20Nasdaq%20Listing%20Rule%205550%28a%29%282%29%2E"
)
FIRST: Final = (
    '<p><span class="term">exchange deficiency notice</span>, October 13, 2026. '
    f'<a href="{OCTOBER_13}" {REL}>'
    "Form 6-K, filed October 13, 2026, accession 0001185185-26-004716</a></p>"
)
MISSED: Final = (
    '<p><span class="term">missed annual report</span>, due May 29, 2026. The last annual report'
    f' before the missed year is <a href="{SEC}000121390025042324/" {REL}>'
    "Form 20-F, filed May 13, 2025, accession 0001213900-25-042324</a></p>"
)


@cache
def agmh_page() -> str:
    return memo_page(record_v2())


@cache
def page_v2(label: str) -> str:
    """AGM Group's page from its record, and another company's from its primary-facts draft."""
    if label == "agmh":
        return agmh_page()
    built = build_fact_set_v2(results_v2(label))
    return page_html_v2(memo_of(label), PROVENANCE, page_header(built.context, built.facts), STAMP)


def details_of(label: str) -> list[str]:
    return re.findall(r"<details>\n.*?</details>", page_v2(label), re.DOTALL)


def test_the_agmh_page_is_pinned_by_its_digest_and_is_ascii_with_lf_and_one_final_newline() -> None:
    page = agmh_page()
    assert (hashlib.sha256(page.encode("ascii")).hexdigest(), len(page)) == (DIGEST, SIZE)
    assert page.isascii() and "\r" not in page and page.endswith("</html>\n")


def test_v1_keeps_its_style_and_the_v2_style_is_it_and_exactly_the_four_lines() -> None:
    assert (len(PAGE_CSS), style_hash(PAGE_CSS)) == (2_647, V1_HASH)
    assert PAGE_CSS + "".join(line + "\n" for line in V2_LINES) == PAGE_CSS_V2
    assert [len(line) for line in V2_LINES] == [53, 108, 29, 69]
    assert (len(PAGE_CSS_V2), style_hash(PAGE_CSS_V2)) == (2_910, V2_HASH)
    assert f"style-src '{V1_HASH}'" in csp_of(walk(page_of("agmh.one")))


def test_the_policy_names_the_hash_of_the_v2_style_as_computed_here() -> None:
    parsed = walk(agmh_page())
    (style,) = [text for tag, text in parsed.texts if tag == "style"]
    assert style == PAGE_CSS_V2
    digest = base64.b64encode(hashlib.sha256(style.encode("ascii")).digest()).decode("ascii")
    assert digest == V2_HASH.removeprefix("sha256-")
    assert csp_of(parsed) == (
        f"default-src 'none'\x3b style-src 'sha256-{digest}'\x3b base-uri 'none'\x3b "
        "form-action 'none'"
    )


def test_the_footer_counts_v2s_rules_and_names_its_record_and_v1_still_counts_its_own() -> None:
    assert "<p>Checked against 27 rules with no findings." in agmh_page()
    assert "<p>Record memo-record-v2, made November 22, 2026" in agmh_page()
    assert "<p>Checked against 24 rules" in page_of("agmh.one")


def test_the_headings_and_the_notes_come_before_the_claims_of_their_section() -> None:
    page = agmh_page()
    headings = re.findall(r"<h2>([^<]*)</h2>", page)
    assert headings[:3] == ["Company", "Route to market", "Red flags"]
    assert headings[-3:] == ["Listing standards verdict", "Terms", "Sources"]
    red = page[page.index("<h2>Red flags</h2>") : page.index("<h2>Reported financials</h2>")]
    tags = re.findall(r"^<(p class=\"note\"|p|details|/details|section|/section)", red, re.M)
    assert tags[:3] == ['p class="note"', 'p class="note"', "p"]
    assert tags.count('p class="note"') == 2 and "details" in tags


def test_each_disclosure_is_closed_follows_its_claim_and_opens_with_its_summary() -> None:
    page = agmh_page()
    found = details_of("agmh")
    assert len(found) == 7 and "<details open" not in page
    labels = [re.match(r"<details>\n<summary>([^<]*)</summary>", d) for d in found]
    assert [m.group(1) if m else "" for m in labels] == ["Filings and quotes"] * 2 + ["Filings"] + [
        "Filings and quotes"
    ] * 4
    for details in found:
        before = page[: page.index(details)].rstrip("\n").rsplit("\n", 1)[-1]
        assert re.match(r"<p( class=\"reading\")?>", before) and before.endswith("</p>"), before


def test_a_flags_line_is_its_kind_as_a_term_its_date_and_its_filing_linked() -> None:
    first = details_of("agmh")[0].split("\n")
    assert first[2] == FIRST
    assert first[3].startswith('<p class="quote">bid price per share of its Class A ordinary')
    assert first[4] == MISSED


def test_a_quote_is_escaped_with_each_character_above_ascii_as_an_uppercase_reference() -> None:
    quotes = re.findall(r'<p class="quote">(.*)</p>', agmh_page())
    assert len(quotes) == 26
    references = {ref for quote in quotes for ref in re.findall(r"&#x([0-9A-Za-z]+)\x3b", quote)}
    assert references == {"201C", "201D", "2019"}
    for label in ("aacg", "aixi"):
        assert "&#x2014\x3b" in page_v2(label), label


def test_a_term_with_no_definition_refuses_the_page(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delitem(render_page_v2.TERMS, ("count.flag", "late_filing_notice"))
    with pytest.raises(RenderRefused):
        page_html_v2(agmh_memo(), PROVENANCE, HEADER, STAMP)
