"""The reading window (D86): a main document's start, cut after the last ">" of an HTML document or
the last line end of a text document at or before the budget, the whole body when it fits, and
empty when no cut point lies within the budget. A window of a window is the window at the smaller
budget, which is what lets a recording cut at its budget read as the whole document does."""

from __future__ import annotations

import pytest

from listinglens.core.errors import InputValidationError
from listinglens.reader.window import is_html, window

HTML = '<html><body>\r\n<p class="x">Caf\u00e9 and \u4e2d\u6587</p>\r\n<p>two</p></body></html>'
BODY = HTML.encode("utf-8")
TEXT = "first line\ncaf\u00e9 \u4e2d\u6587 second\nthird".encode()


@pytest.mark.parametrize("budget", [len(BODY), len(BODY) + 1, 10**6])
def test_a_body_that_fits_the_budget_is_its_own_window(budget: int) -> None:
    assert window(BODY, budget, html=True) == BODY
    assert window(TEXT, budget + len(TEXT), html=False) == TEXT


def test_an_html_window_ends_at_the_last_close_of_a_tag_at_or_before_the_budget() -> None:
    body = b"<p>ab</p><p>cd</p>"
    assert window(body, 9, html=True) == b"<p>ab</p>"  # the ">" at index 8 is the 9th byte
    assert window(body, 8, html=True) == b"<p>"
    assert window(body, 17, html=True) == b"<p>ab</p><p>"


def test_a_text_window_ends_at_the_last_line_end_at_or_before_the_budget() -> None:
    assert window(TEXT, 11, html=False) == b"first line\n"
    assert window(TEXT, 10, html=False) == b""
    assert window(b"a>b\nc", 3, html=False) == b""  # a ">" is no cut point in text


def test_with_no_cut_point_within_the_budget_the_window_is_empty() -> None:
    assert window(b"<p" + b"x" * 50 + b">", 40, html=True) == b""
    assert window(b"no line end at all", 5, html=False) == b""
    assert window(BODY, 0, html=True) == b""
    assert window(b"", 0, html=True) == b""


def test_a_negative_budget_is_refused() -> None:
    with pytest.raises(InputValidationError):
        window(BODY, -1, html=True)


@pytest.mark.parametrize(("body", "html"), [(BODY, True), (TEXT, False)], ids=["html", "text"])
def test_every_window_is_a_prefix_cut_at_a_boundary_and_decodes_as_utf8(
    body: bytes, html: bool
) -> None:
    edge = b">" if html else b"\n"
    for budget in range(len(body) + 2):
        cut = window(body, budget, html=html)
        assert body.startswith(cut) and len(cut) <= max(budget, 0)
        assert cut in (b"", body) or cut.endswith(edge)
        cut.decode("utf-8")  # never inside a character
        if html and cut:
            assert cut.count(b"<") == cut.count(b">")  # never inside a tag
        assert window(cut, budget, html=html) == cut  # idempotent


@pytest.mark.parametrize(("body", "html"), [(BODY, True), (TEXT, False)], ids=["html", "text"])
def test_a_window_of_a_window_is_the_window_at_the_smaller_budget(body: bytes, html: bool) -> None:
    for wide in range(len(body) + 2):
        kept = window(body, wide, html=html)
        for narrow in range(wide + 1):
            assert window(kept, narrow, html=html) == window(body, narrow, html=html)


@pytest.mark.parametrize(
    ("name", "html"),
    [
        ("a.htm", True),
        ("a.html", True),
        ("A.HTM", True),
        ("tm2120294d7_25.Html", True),
        ("a.txt", False),
        ("a.xml", False),
        ("a.htmx", False),
        ("a.html.txt", False),
        ("htm", False),
    ],
)
def test_a_document_is_html_exactly_when_its_name_ends_in_htm_or_html(
    name: str, html: bool
) -> None:
    assert is_html(name) is html
