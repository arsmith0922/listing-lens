"""A v2 page's safety (D88, commit 5b, rulings 2 and 6): v1's allow-list and exactly details and
summary with no attribute (so a disclosure is never open) and the quote class, every link a fragment
or one check_link passed or, for a quoted flag, one check_quote_link passed for its own quote's
document (commit 5c), the quote escape in uppercase references with a tab or a line end as a
space and any other control character refused, and markup in every text slot inert."""

from __future__ import annotations

import re
from typing import Final

import pytest

from listinglens.core.errors import LinkRefused, RenderRefused
from listinglens.memo.render_fill_v2 import render_memo_v2
from listinglens.memo.render_fold import page_escape
from listinglens.memo.render_model import Text
from listinglens.memo.render_model_v2 import RenderedMemoV2
from listinglens.memo.render_page_v2 import page_html_v2
from listinglens.memo.render_quote_link import check_quote_link
from listinglens.memo.render_sources import ALLOWED_HOSTS, check_link
from tests.memo_v2_draft import agmh_draft
from tests.page_support import CANARY, PROVENANCE, STAMP, walk
from tests.record_support_v2 import ABOVE, DASH, edited_facts
from tests.render_v2_support import LABELS, agmh_memo, memo_of
from tests.test_memo_page_safety import allowed
from tests.test_memo_page_v2 import HEADER, OCTOBER_13, page_v2

# A text fragment of one or two terms of ASCII letters, digits and uppercase escapes, typed fresh.
TERM: Final = r"(?:[A-Za-z0-9]|%[0-9A-F]{2})+"
FRAGMENT: Final = re.compile(f":~:text={TERM}(?:,{TERM})?")
DOCUMENT: Final = OCTOBER_13.split("#")[0]


def allowed_v2(tag: str, attrs: dict[str, str | None]) -> bool:
    if tag in ("details", "summary"):
        return not attrs
    if tag == "p" and attrs == {"class": "quote"}:
        return True
    return allowed(tag, attrs)


def allowed_href_v2(href: str) -> bool:
    """A fragment of the page, a link check_link passes, or a quote link check_quote_link passes
    whose fragment is a text fragment of the allowed characters, and nothing more."""
    if href.startswith("#"):
        return True
    _, mark, fragment = href.partition("#")
    try:
        if not mark:
            return check_link("href", href) == href
        return check_quote_link("href", href) == href and FRAGMENT.fullmatch(fragment) is not None
    except LinkRefused:
        return False


def test_the_v2_href_rule_takes_a_checked_quote_link_and_nothing_more() -> None:
    assert allowed_href_v2(OCTOBER_13) and allowed_href_v2(DOCUMENT) and allowed_href_v2("#terms")
    for bad in (
        OCTOBER_13.replace("%2E", "%2e"),
        OCTOBER_13.replace("%20", " ", 1),
        OCTOBER_13 + ",more",
        OCTOBER_13 + "#again",
        DOCUMENT + "#:~:text=",
        DOCUMENT + "#top",
        "https://example.com/a#:~:text=bid",
    ):
        assert not allowed_href_v2(bad), bad


def test_the_v2_walk_refuses_what_it_must() -> None:
    assert allowed_v2("details", {}) and allowed_v2("p", {"class": "quote"})
    refused: tuple[tuple[str, dict[str, str | None]], ...] = (
        ("details", {"open": None}),
        ("summary", {"class": "quote"}),
        ("span", {"class": "quote"}),
        ("script", {}),
    )
    for tag, attrs in refused:
        assert not allowed_v2(tag, attrs), (tag, attrs)


@pytest.mark.parametrize("label", LABELS)
def test_every_tag_and_attribute_of_a_v2_page_is_on_the_allow_list(label: str) -> None:
    parsed = walk(page_v2(label))
    assert parsed.declarations == ["doctype html"]
    assert [(tag, attrs) for tag, attrs in parsed.starts if not allowed_v2(tag, attrs)] == []


@pytest.mark.parametrize("label", LABELS)
def test_every_href_is_a_fragment_or_a_checked_link_of_a_source_or_a_flag(label: str) -> None:
    memo = agmh_memo() if label == "agmh" else memo_of(label)
    checked = {link for source in memo.sources for link in source.links}
    shown = [
        flag
        for section in memo.sections
        for claim in section.claims
        if claim.disclosure is not None
        for flag in claim.disclosure.flags
    ]
    checked |= {flag.flag.link for flag in shown if flag.quote is None}
    documents = {flag.document for flag in shown if flag.quote is not None}
    hrefs = [attrs["href"] or "" for tag, attrs in walk(page_v2(label)).starts if tag == "a"]
    external = {h for h in hrefs if not h.startswith("#")}
    assert {h for h in external if "#" not in h} <= checked
    assert {h.split("#")[0] for h in external if "#" in h} <= documents
    assert all(allowed_href_v2(h) for h in hrefs)
    assert all(h.startswith("https://") and h.split("/")[2] in ALLOWED_HOSTS for h in external)


@pytest.mark.parametrize("quoted", [False, True])
def test_a_disclosures_link_off_the_allowed_hosts_refuses_the_page(quoted: bool) -> None:
    """An unquoted flag's filing link, and a quoted flag's document, each checked on the page."""
    memo = agmh_memo()
    red = next(i for i, s in enumerate(memo.sections) if s.name == "red_flags")
    section = memo.sections[red]
    claim = section.claims[0]
    assert claim.disclosure is not None
    flags = list(claim.disclosure.flags)
    place = next(i for i, flag in enumerate(flags) if (flag.quote is not None) == quoted)
    shown = flags[place]
    if quoted:
        bad = shown.model_copy(update={"document": "https://example.com/a"})
    else:
        bad = shown.model_copy(
            update={"flag": shown.flag.model_copy(update={"link": "https://example.com/a"})}
        )
    flags[place] = bad
    disclosure = claim.disclosure.model_copy(update={"flags": tuple(flags)})
    planted = claim.model_copy(update={"disclosure": disclosure})
    claims = (planted, *section.claims[1:])
    sections = list(memo.sections)
    sections[red] = section.model_copy(update={"claims": claims})
    with pytest.raises(LinkRefused):
        page_html_v2(
            memo.model_copy(update={"sections": tuple(sections)}), PROVENANCE, HEADER, STAMP
        )


def test_the_page_escape_is_html_escape_then_uppercase_references_above_ascii() -> None:
    raw = chr(0x201C) + "A & B <i>" + chr(0x201D) + DASH + ABOVE + chr(0xE9) + "'"
    expected = "&#x201C|A &amp| B &lt|i&gt|&#x201D|&#x2014|&#x1F600|&#xE9|&#x27|"
    assert page_escape(raw) == expected.replace("|", chr(0x3B))
    assert page_escape("a\tb\r\nc\nd\re") == "a b c d e"


@pytest.mark.parametrize("code", [0x00, 0x07, 0x0B, 0x0C, 0x1B, 0x7F, 0x85, 0x9F])
def test_any_other_control_character_in_a_quote_is_refused(code: int) -> None:
    with pytest.raises(RenderRefused):
        page_escape("before" + chr(code) + "after")


def test_the_edited_quote_shows_its_dash_and_its_character_above_u_ffff_as_references() -> None:
    page = page_html_v2(render_memo_v2(agmh_draft(), edited_facts()), PROVENANCE, HEADER, STAMP)
    assert "&#x2014\x3b&#x1F600\x3b</p>" in page and page.isascii()


def _canary(memo: RenderedMemoV2) -> RenderedMemoV2:
    """Markup in every note, a claim's text, a quote, a flag's line and a source's label."""
    sections = []
    for section in memo.sections:
        notes = tuple(note.model_copy(update={"text": CANARY}) for note in section.notes)
        claims = []
        for claim in section.claims:
            planted = claim.model_copy(update={"segments": (Text(text=CANARY),)})
            if claim.disclosure is not None:
                flags = tuple(
                    shown.model_copy(
                        update={
                            "quote": CANARY + ABOVE,
                            "document": shown.document or DOCUMENT,
                            "flag": shown.flag.model_copy(update={"filing": CANARY}),
                        }
                    )
                    for shown in claim.disclosure.flags
                )
                disclosure = claim.disclosure.model_copy(update={"flags": flags})
                planted = planted.model_copy(update={"disclosure": disclosure})
            claims.append(planted)
        sections.append(section.model_copy(update={"notes": notes, "claims": tuple(claims)}))
    source = memo.sources[0].model_copy(update={"label": CANARY})
    return memo.model_copy(
        update={"sections": tuple(sections), "sources": (source, *memo.sources[1:])}
    )


def test_markup_in_every_text_slot_of_a_v2_page_shows_only_as_inert_text() -> None:
    page = page_html_v2(_canary(agmh_memo()), PROVENANCE, HEADER, STAMP)
    parsed = walk(page)
    assert [(tag, attrs) for tag, attrs in parsed.starts if not allowed_v2(tag, attrs)] == []
    assert all(allowed_href_v2(attrs["href"] or "") for tag, attrs in parsed.starts if tag == "a")
    assert "<script" not in page.lower() and "&lt\x3bscript&gt\x3b" in page
    quoted = [text for tag, text in parsed.texts if tag == "p" and CANARY + ABOVE in text]
    assert len(quoted) == 40  # every flag line of the seven disclosures, each given a quote
