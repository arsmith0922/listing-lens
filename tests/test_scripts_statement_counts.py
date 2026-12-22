"""The five counts of a whole main document (D97), on hand-made documents: how often each wording is
used, whatever tags or spaces stand between its words, and which uses of "risk factors" stand alone
on a line of the text. Every count here is written by hand."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "statement_counts.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("statement_counts_under_test", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


COUNTS = _load()
LEAD, TAIL = "<p>The company sells tea.</p>\n", "\n<p>It was founded in 2019.</p>"
STYLE = f'<font style="{"font-size:10pt;" * 40}">'  # 600 bytes, longer than a line of text
ALONE = {
    "a heading": "<p><b>Risk Factors</b></p>",
    "capitals": "<h1>RISK FACTORS</h1>",
    "a contents entry": '<tr><td><a href="#r">Risk Factors</a></td><td>12</td></tr>',
    "a page number on its line": "<p>Risk Factors 12</p>",
    "a page number before it": "<p>16 &nbsp; Risk Factors</p>",
    "a lettered page number": "<tr><td>Risk Factors</td><td>S-12</td></tr>",
    "dots before the page number": "<p>Risk Factors . . . . . . . . 12</p>",
    "quotes": "<div>&ldquo;Risk Factors.&rdquo;</div>",
    "a no-break space": "<p>Risk&nbsp;Factors</p>",
    "a no-break space in UTF-8": "<p>Risk\u00a0Factors</p>",
    "a numbered space": "<p>Risk&#160;Factors</p>",
    "tags between the words": f"<p><b>Risk</b>{STYLE} <b>Factors</b></p>",
    "a line break in the source": "<p>Risk\r\n   Factors</p>",
}
BESIDE = {
    "a sentence": "<p>You should read the risk factors before you buy.</p>",
    "a sentence that ends with it": "<p>See Risk Factors.</p>",
    "a sentence that begins with it": "<p>Risk factors are listed below.</p>",
    "a tag of its own": f"<p>{STYLE}See &ldquo;</font>{STYLE}Risk Factors</font>&rdquo;</p>",
    "a cell that says more": "<tr><td>Risk Factors</td><td>See page 12 of this.</td></tr>",
    "a longer title": "<p>Summary of Risk Factors</p>",
    "a title it begins": "<p>Risk Factors Summary</p>",
    "a number that is no page": "<p>Risk Factors 202612</p>",
    "two lines": "<p>Risk<br>Factors</p>",
    "a comment": '<!-- link1 "RISK FACTORS" -->',
    "a tag's own words": '<a name="Risk Factors"></a>',
}


@pytest.mark.parametrize("why", list(ALONE))
def test_a_use_with_only_punctuation_or_a_page_number_beside_it_is_alone(why: str) -> None:
    for body in (ALONE[why], LEAD + ALONE[why] + TAIL):
        assert COUNTS.counts(body.encode()) == (1, 1, 0, 0, 0)


@pytest.mark.parametrize("why", list(BESIDE))
def test_a_use_with_words_beside_it_or_in_no_text_is_counted_and_not_alone(why: str) -> None:
    for body in (BESIDE[why], LEAD + BESIDE[why] + TAIL):
        assert COUNTS.counts(body.encode()) == (1, 0, 0, 0, 0)


def test_a_use_in_a_sentence_under_a_heading_is_not_alone_because_the_heading_is() -> None:
    body = "<p>Risk Factors</p><p>See &ldquo;Risk Factors&rdquo; for more.</p>"
    assert COUNTS.counts(body.encode()) == (2, 1, 0, 0, 0)


FIRM = "firm commitment initial public offering"


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        (f"<p>This is a {FIRM}.</p>", (0, 0, 1, 1, 0)),
        (f"<p>THIS IS A {FIRM.upper()}.</p>", (0, 0, 1, 1, 0)),
        (f"<p>Unlike a {FIRM}, this is a direct listing.</p>", (0, 0, 0, 1, 0)),
        (f"<p>This is <b>a</b>&nbsp;<i>{FIRM}</i>. A {FIRM}.</p>", (0, 0, 1, 2, 0)),
        ("<p>This is a firm commitment offering.</p>", (0, 0, 0, 0, 0)),
        ("<p>An exhibit-only filing. EXHIBIT-ONLY.</p>", (0, 0, 0, 0, 2)),
        ("<p>exhibit&#8209;only, exhibit\u2011only</p>", (0, 0, 0, 0, 2)),
        ("<p>exhibit-\r\nonly, exhibit<b>-only</b></p>", (0, 0, 0, 0, 2)),
        ("<p>exhibit only, exhibits-only</p>", (0, 0, 0, 0, 0)),
        ("", (0, 0, 0, 0, 0)),
    ],
)
def test_each_wording_is_counted_whatever_stands_between_its_words(
    body: str, expected: tuple[int, ...]
) -> None:
    assert COUNTS.counts(body.encode()) == expected


@pytest.mark.parametrize("filler", ["x ", "<p>x</p>"])
def test_only_a_small_cut_of_a_document_is_ever_made_into_text(
    monkeypatch: pytest.MonkeyPatch, filler: str
) -> None:
    real, sizes = COUNTS.normalize, list[int]()

    def normalize(markup: str, *, xml: bool) -> object:
        sizes.append(len(markup))
        return real(markup, xml=xml)

    monkeypatch.setattr(COUNTS, "normalize", normalize)
    many = filler * 100_000
    body = f"{many}<p>Risk Factors</p>{many}".encode()
    assert COUNTS.counts(body) == (1, 1, 0, 0, 0)
    assert len(sizes) == 1 and sizes[0] < 12_100 < len(body)


def test_the_line_gives_the_five_counts_with_what_each_is() -> None:
    assert COUNTS.counts_line("x/y.htm", COUNTS.Counts(5, 4, 3, 2, 1)) == (
        'x/y.htm: "risk factors" 5, alone on a line 4, '
        '"this is a firm commitment initial public offering" 3, '
        '"firm commitment initial public offering" 2, "exhibit-only" 1'
    )
