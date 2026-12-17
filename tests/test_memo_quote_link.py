"""A quoted flag's link to its document (D88, commit 5c, rulings 1, 2, 4 to 6): the document's
address from the quote's own fields, the text fragment's words (five opening and five closing,
never across a tab or a line end, a short part alone), every character but an ASCII letter or digit
percent-encoded in uppercase hex, the check that passes exactly such a link, v1's check_link still
refusing a fragment, an unquoted flag keeping its filing index, and the text's address the page's
link without its fragment."""

from __future__ import annotations

import re
from typing import Final
from urllib.parse import unquote

import pytest

from listinglens.core.errors import LinkRefused, RenderRefused
from listinglens.memo.facts import FactSet
from listinglens.memo.render_model_v2 import DisclosedFlag, RenderedMemoV2
from listinglens.memo.render_quote_link import (
    check_quote_link,
    document_link,
    encode,
    quote_link,
    text_fragment,
)
from listinglens.memo.render_sources import check_link
from tests.record_support_v2 import ABOVE, agmh_built
from tests.render_v2_support import LABELS, agmh_memo, agmh_text, facts_v2, memo_of
from tests.test_memo_page_v2 import OCTOBER_13, page_v2

TERM: Final = r"(?:[A-Za-z0-9]|%[0-9A-F]{2})+"
FRAGMENT: Final = re.compile(f":~:text={TERM}(?:,{TERM})?")
DOCUMENT: Final = OCTOBER_13.split("#")[0]
INDENT: Final = "    "
LEFT, RIGHT = chr(0x201C), chr(0x201D)


def address(fact_set: FactSet, fact_id: str) -> str:
    """The quote's document, built here from its fields: the CIK as an integer, no dashes."""
    quote = fact_set.quotes[fact_id]
    accession = quote.accession_no.replace("-", "")
    return f"https://www.sec.gov/Archives/edgar/data/{int(quote.cik)}/{accession}/{quote.document_name}"


def test_the_october_13_quote_links_its_document_and_highlight_as_typed_by_hand() -> None:
    entry = next(e for e in agmh_memo().quotes if "26-004716" in e.flag.fact_id)
    assert entry.document == DOCUMENT
    assert quote_link(entry.document, entry.quote) == OCTOBER_13
    assert f'<a href="{OCTOBER_13}" ' in page_v2("agmh")


def test_the_encoder_leaves_only_ascii_letters_and_digits_raw_and_writes_uppercase_hex() -> None:
    pairs = {
        "Az09": "Az09",
        " ": "%20",
        ",": "%2C",
        "-": "%2D",
        "&": "%26",
        ".": "%2E",
        "%": "%25",
        "#": "%23",
        "~": "%7E",
        "_": "%5F",
        LEFT: "%E2%80%9C",
        chr(0x2019): "%E2%80%99",
        ABOVE: "%F0%9F%98%80",
        chr(0xE9): "%C3%A9",
        chr(0x4E2D): "%E4%B8%AD",
    }
    for raw, written in pairs.items():
        assert encode(raw) == written, raw


def test_a_quote_with_letters_beyond_ascii_gives_a_link_the_check_passes() -> None:
    quote = f"Caf{chr(0xE9)} {chr(0x4E2D)}{chr(0x56FD)} notice was received by the company today"
    link = quote_link(DOCUMENT, quote)
    assert check_quote_link("t", link) == link
    assert "Caf%C3%A9%20%E4%B8%AD%E5%9B%BD%20notice" in link


@pytest.mark.parametrize(
    ("quote", "fragment"),
    [
        ("Too short to split.", "Too%20short%20to%20split%2E"),
        (
            "one two three four five six seven eight nine ten",
            "one%20two%20three%20four%20five%20six%20seven%20eight%20nine%20ten",
        ),
        (
            "one two three four five six seven eight nine ten eleven",
            "one%20two%20three%20four%20five,seven%20eight%20nine%20ten%20eleven",
        ),
        (
            "(i)\tOn April 5, 2022, AGM dismissed its auditor that day as told.",
            "On%20April%205%2C%202022%2C%20AGM,auditor%20that%20day%20as%20told%2E",
        ),
        (
            "one two three four five\nsix seven eight nine ten",
            "one%20two%20three%20four%20five,six%20seven%20eight%20nine%20ten",
        ),
        ("a b\tc d e\tf", "c%20d%20e"),
        ("a b\tc d", "a%20b"),
        ("a   b", "a%20b"),
    ],
)
def test_the_fragment_rule_on_built_quotes(quote: str, fragment: str) -> None:
    assert text_fragment(quote) == ":~:text=" + fragment


def test_a_quote_with_no_word_is_refused() -> None:
    with pytest.raises(LinkRefused):
        text_fragment("\t \n ")


def test_the_canary_gives_only_the_allowed_characters_and_decodes_to_its_chosen_words() -> None:
    first = "#1 &2 \"3\" '4' <5> ,6 -7 %8 /9 ?10 =11"
    last = f"{LEFT}twelve{RIGHT} 13 14 15 {ABOVE}"
    fragment = text_fragment(first + "\t" + last)
    assert FRAGMENT.fullmatch(fragment) is not None
    opening, closing = fragment.removeprefix(":~:text=").split(",")
    assert (unquote(opening), unquote(closing)) == ("#1 &2 \"3\" '4' <5>", last)
    assert check_quote_link("t", f"{DOCUMENT}#{fragment}") == f"{DOCUMENT}#{fragment}"


@pytest.mark.parametrize(
    "bad",
    [
        OCTOBER_13.replace("%2E", "%2e"),
        OCTOBER_13.replace("%20", " ", 1),
        OCTOBER_13 + ",more",
        OCTOBER_13 + "#again",
        DOCUMENT + "#:~:text=a,b,c",
        DOCUMENT + "#:~:text=",
        DOCUMENT + "#:~:text=,b",
        DOCUMENT + "#:~:text=a-,b",
        DOCUMENT + "#:~:text=a,-b",
        DOCUMENT + "#:~:text=a&b",
        DOCUMENT + "#:~:text=a%2",
        DOCUMENT + "#top",
        DOCUMENT,
        DOCUMENT + "?q=1#:~:text=a",
        "http://www.sec.gov/a.htm#:~:text=a",
        "https://example.com/a.htm#:~:text=a",
    ],
)
def test_the_quote_link_check_refuses_anything_but_a_checked_text_fragment(bad: str) -> None:
    with pytest.raises(LinkRefused):
        check_quote_link("t", bad)


def _shown(memo: RenderedMemoV2) -> list[DisclosedFlag]:
    return [
        flag
        for section in memo.sections
        for claim in section.claims
        if claim.disclosure is not None
        for flag in claim.disclosure.flags
    ]


@pytest.mark.parametrize("label", LABELS)
def test_v1s_check_link_refuses_every_quote_link_and_passes_its_document(label: str) -> None:
    for quote in facts_v2(label).quotes.values():
        document = document_link(quote)
        assert check_link("t", document) == document
        with pytest.raises(LinkRefused):
            check_link("t", quote_link(document, quote.anchor_text))


@pytest.mark.parametrize("label", LABELS)
def test_a_quoted_flag_links_its_own_document_and_an_unquoted_flag_its_filing(label: str) -> None:
    memo, fact_set = (
        (agmh_memo(), agmh_built().facts)
        if label == "agmh"
        else (
            memo_of(label),
            facts_v2(label),
        )
    )
    wanted = []
    for flag in _shown(memo):
        fact_id = flag.flag.fact_id
        if fact_id in fact_set.quotes:
            quote = fact_set.quotes[fact_id].anchor_text
            assert (flag.quote, flag.document) == (quote, address(fact_set, fact_id))
            wanted.append(f"{address(fact_set, fact_id)}#{text_fragment(quote)}")
        else:
            assert (flag.quote, flag.document) == (None, None)
            assert flag.flag.link.endswith("/") and "#" not in flag.flag.link
            wanted.append(flag.flag.link)
    details = re.findall(r"<details>.*?</details>", page_v2(label), re.S)
    assert [h for block in details for h in re.findall(r'<a href="([^"]+)"', block)] == wanted


def test_a_document_comes_exactly_with_a_quote() -> None:
    line = agmh_memo().quotes[0].flag
    for quote, document in (("q", None), (None, DOCUMENT)):
        with pytest.raises(RenderRefused):
            DisclosedFlag(flag=line, quote=quote, document=document)


def test_the_texts_address_is_the_pages_link_without_its_fragment_after_the_quote() -> None:
    lines = agmh_text()[:-1].split("\n")
    entries = lines[lines.index("Quotes") + 2 :]
    page = page_v2("agmh")
    fact_set = agmh_built().facts
    for place, entry in enumerate(agmh_memo().quotes):
        shown = entries[3 * place + 2]
        assert shown == INDENT + address(fact_set, entry.flag.fact_id)
        assert "#" not in shown
        assert f'<a href="{shown.strip()}#{text_fragment(entry.quote)}" ' in page
