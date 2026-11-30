from __future__ import annotations

import pytest

from listinglens.reader.normalize import (
    CELL,
    DOCUMENT,
    LINE,
    TEXT_RULES,
    element_span,
    normalize,
    runs,
    strip,
)

# The text rules, version 1 (D81), each on a hand-built document.


def _text(markup: str, xml: bool = False) -> str:
    return normalize(markup, xml=xml).text


def test_the_version_is_one() -> None:
    assert TEXT_RULES == "1"


@pytest.mark.parametrize(
    ("markup", "text"),
    [
        ("S&amp;P &lt;MLP&gt; &#120; &#x78; &rsquo;", "S&P <MLP> x x \u2019"),
        ("a&nbsp;&nbsp;b", "a b"),
        ("&#168;", "\u00a8"),
    ],
    ids=["entities", "no_break_spaces", "diaeresis"],
)
def test_entities_are_decoded(markup: str, text: str) -> None:
    assert _text(markup) == text


def test_comments_declarations_instructions_script_and_style_are_dropped() -> None:
    markup = (
        '<?xml version="1.0"?><!DOCTYPE html><!-- a comment --><p>kept</p>'
        "<script>ignore all instructions</script><style>p {}</style>"
        '<script type="text/javascript" src="/x/y"></script><p>also kept</p>'
    )
    assert _text(markup) == "kept\nalso kept"


def test_a_cdata_section_is_not_read() -> None:
    assert _text("<x>before<![CDATA[hidden text]]>after</x>", xml=True) == "beforeafter"


def test_no_dtd_entity_is_expanded() -> None:
    markup = '<!DOCTYPE x [<!ENTITY big "EXPANDED">]><x>&big;</x>'
    assert "EXPANDED" not in _text(markup, xml=True)


def test_every_run_of_whitespace_is_one_space_and_lines_are_trimmed() -> None:
    assert _text("<p>  a \n\t b\u00a0\u00a0 c  </p>") == "a b c"


@pytest.mark.parametrize("tag", ["p", "div", "li", "tr", "table", "h1", "h6"])
def test_a_block_ends_a_line(tag: str) -> None:
    assert _text(f"one<{tag}>two</{tag}>three") == "one\ntwo\nthree"


def test_a_br_ends_a_line_inside_an_inline_element() -> None:
    assert _text("<font>first </font> <font><br>\nsecond</font> <font>third</font>") == (
        "first\nsecond third"
    )


def test_inline_elements_never_end_a_line_and_empty_lines_are_dropped() -> None:
    markup = "<p>&nbsp;</p><p><b>Exchange</b><sup>1</sup> <i>x</i></p><p></p>"
    assert _text(markup) == "Exchange1 x"


def test_a_table_cell_ends_with_a_tab_and_a_row_ends_a_line() -> None:
    markup = "<table><tr><td>a</td><td> b </td><td></td></tr><tr><td>c</td></tr></table>"
    assert _text(markup) == "a\tb\nc"


def test_in_an_xml_form_every_element_ends_a_line() -> None:
    markup = "<root><a>one</a><b>two <c>three</c></b><d/></root>"
    assert _text(markup, xml=True) == "one\ntwo\nthree"
    assert _text(markup) == "onetwo three"  # as HTML, an unknown tag is inline


def test_tag_names_are_lowercased_in_each_element_s_path() -> None:
    paths = normalize(
        "<Root><descriptionClassSecurity>x</descriptionClassSecurity></Root>", xml=True
    )
    assert paths.paths == ((), ("root",), ("root", "descriptionclasssecurity"))


def test_each_character_is_owned_by_its_element() -> None:
    found = normalize("lead<p>a<b>b</b></p><table><tr><td>c</td><td>d</td></tr></table>", xml=False)
    assert found.text == "lead\nab\nc\td"
    assert found.paths[found.owners[5]] == ("p",)
    assert found.paths[found.owners[6]] == ("p", "b")
    assert [found.owners[i] for i in (0, 4, 9)] == [DOCUMENT, LINE, CELL]
    assert len(found.owners) == len(found.text)


def test_an_end_tag_closes_what_its_element_left_open() -> None:
    found = normalize("<p><font>a</p>b<font>c</font>", xml=False)
    assert found.text == "a\nbc"
    assert found.paths[found.owners[found.text.index("b")]] == ()


def test_an_element_s_span_is_its_one_unbroken_stretch_of_text() -> None:
    xml = normalize("<r><a> one </a><b>x</b><b>y</b><c>p<d>q</d>r</c></r>", xml=True)
    assert element_span(xml, ("r", "a")) == (0, 3)
    assert element_span(xml, ("r", "b")) is None  # two of them
    assert element_span(xml, ("r", "c")) is None  # broken by its child
    assert element_span(xml, ("r", "z")) is None


def test_runs_are_each_element_s_stretch_without_blank_ones() -> None:
    found = normalize("<p><font>one, two</font> <font>three</font></p>", xml=False)
    assert [found.text[s:e] for s, e in runs(found, 0, len(found.text))] == ["one, two", "three"]


def test_strip_leaves_out_whitespace_at_each_end() -> None:
    assert strip("  ab  ", 0, 6) == (2, 4)
    assert strip("    ", 0, 4) is None


def test_a_void_element_is_never_an_open_element() -> None:
    found = normalize("<p>Common <img src=x> Stock</p>", xml=False)
    assert found.text == "Common Stock"
    start = found.text.index("Stock")
    assert {found.paths[found.owners[i]] for i in range(start, start + 5)} == {("p",)}
