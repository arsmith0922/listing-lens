from __future__ import annotations

import pytest

from listinglens.reader.normalize import (
    CELL,
    DOCUMENT,
    LINE,
    NO_ELEMENT,
    TEXT_RULES,
    Element,
    Normalized,
    element_path,
    element_span,
    elements_at,
    normalize,
    runs,
    strip,
)

# The text rules, version 1 (D81), each on a hand-built document.


def _text(markup: str, xml: bool = False) -> str:
    return normalize(markup, xml=xml).text


def _owner(found: Normalized, char: str) -> tuple[str, ...]:
    """The path of the element the one such character came from."""
    assert found.text.count(char) == 1, char
    return element_path(found, found.owners[found.text.index(char)])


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
    found = normalize(
        "<Root><descriptionClassSecurity>x</descriptionClassSecurity></Root>", xml=True
    )
    paths = [element_path(found, index) for index in range(len(found.elements))]
    assert paths == [(), ("root",), ("root", "descriptionclasssecurity")]


def test_an_element_holds_its_tag_and_its_parent_and_gives_its_path_when_asked() -> None:
    found = normalize("<r><a><b>x</b></a><b>y</b></r><s/>", xml=True)
    assert found.elements == (
        NO_ELEMENT,
        Element("r", DOCUMENT),
        Element("a", 1),
        Element("b", 2),
        Element("b", 1),
        Element("s", DOCUMENT),
    )
    assert element_path(found, DOCUMENT) == ()  # no element
    assert element_path(found, 1) == ("r",)  # the root
    assert element_path(found, 3) == ("r", "a", "b")
    assert element_path(found, 4) == ("r", "b")
    assert element_path(found, 5) == ("s",)


def test_the_elements_at_a_path_are_those_whose_whole_path_it_is() -> None:
    found = normalize("<r><a><b>x</b></a><b>y</b><b>z</b></r>", xml=True)
    assert elements_at(found, ("r",)) == [1]
    assert elements_at(found, ("r", "a", "b")) == [3]  # once
    assert elements_at(found, ("r", "b")) == [4, 5]  # twice
    for nowhere in (("b",), ("a", "b"), ("r", "a", "c"), ("r", "r", "a", "b"), ("",), ("", "r")):
        assert elements_at(found, nowhere) == [], nowhere
    assert elements_at(found, ()) == [DOCUMENT]


def test_each_character_is_owned_by_its_element() -> None:
    found = normalize("lead<p>a<b>b</b></p><table><tr><td>c</td><td>d</td></tr></table>", xml=False)
    assert found.text == "lead\nab\nc\td"
    assert element_path(found, found.owners[5]) == ("p",)
    assert element_path(found, found.owners[6]) == ("p", "b")
    assert [found.owners[i] for i in (0, 4, 9)] == [DOCUMENT, LINE, CELL]
    assert len(found.owners) == len(found.text)


def test_an_end_tag_closes_what_its_element_left_open() -> None:
    found = normalize("<p><font>a</p>b<font>c</font>", xml=False)
    assert found.text == "a\nbc"
    assert _owner(found, "b") == ()


def test_an_end_tag_closes_its_innermost_element_and_all_that_is_open_in_it() -> None:
    found = normalize("<b>1<b>2<i>3<u>4</b>5</b>6", xml=False)
    paths = [("b",), ("b", "b"), ("b", "b", "i"), ("b", "b", "i", "u"), ("b",), ()]
    assert [_owner(found, char) for char in "123456"] == paths


def test_an_end_tag_for_nothing_open_closes_nothing() -> None:
    found = normalize("</i>1<p><b>2</i>3</b>4</b>5</p>6</p>", xml=False)
    assert [_owner(found, char) for char in "123456"] == [
        (), ("p", "b"), ("p", "b"), ("p",), ("p",), ()
    ]  # fmt: skip


def test_an_element_an_outer_end_tag_closed_is_no_longer_open() -> None:
    found = normalize("<u><div><b>1<b>2</div>3</b>4</div>5</u>6", xml=False)
    assert [_owner(found, char) for char in "3456"] == [("u",), ("u",), ("u",), ()]


def test_text_is_dropped_inside_script_and_style_and_nowhere_after_them() -> None:
    markup = "<div><b>1<style>x</style>2<script>y</script>3</div>4<script>z"
    found = normalize(markup, xml=False)
    assert found.text == "123\n4"
    assert [_owner(found, char) for char in "1234"] == [("div", "b")] * 3 + [()]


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
    assert {element_path(found, found.owners[i]) for i in range(start, start + 5)} == {("p",)}
    ended = normalize("<p>1<br>2</br>3<img>4</img>5</p>", xml=False)
    assert [_owner(ended, char) for char in "12345"] == [("p",)] * 5  # its end tag closes nothing
