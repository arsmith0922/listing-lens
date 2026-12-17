from __future__ import annotations

from listinglens.core.errors import RenderRefused
from listinglens.memo.render_fold import fold
from listinglens.memo.render_model_v2 import FlagLine, RenderedMemoV2
from listinglens.memo.render_text import INDENT, claim_line, source_lines
from listinglens.memo.render_words_v2 import FLAG_LINE, FOLD_LINE, MISSED_LINE, QUOTES_HEADING

# The plain-text projection of a rendered v2 memo (D88), in v1's form (D71) with v1's own claim
# and source lines: the scope note and the AI disclosure, then each section that has claims, its
# heading, each of its notes followed by a blank line, its claims and a blank line, then the
# sources. Then, when the record holds a quote, a blank line, the heading Quotes, the fold line
# once when any quote was folded, and each quote under its flag's line, folded and indented four
# spaces, then its document's address, indented four spaces (commit 5c). A quote is never inside a
# claim. LF line endings, a final newline, ASCII only.


def flag_words(line: FlagLine, kind: str, filing: str) -> str:
    """A flag's line, with its kind and its filing as the caller writes them: plain words in the
    text, and on the page a term and a link. A missed annual report has its own line."""
    template = MISSED_LINE if line.due else FLAG_LINE
    return template.format(**{"kind": kind, "date": line.date, "filing label": filing})


def to_text_v2(memo: RenderedMemoV2) -> str:
    lines = [memo.scope_note.text, "", memo.ai_disclosure.text, ""]
    for section in memo.sections:
        if not section.claims:
            continue
        lines.append(section.heading)
        for note in section.notes:
            lines += [note.text, ""]
        lines += [claim_line(claim) for claim in section.claims]
        lines.append("")
    lines += source_lines(memo.sources)
    if memo.quotes:
        folded = [fold(entry.quote) for entry in memo.quotes]
        lines += ["", QUOTES_HEADING]
        if any(text != entry.quote for text, entry in zip(folded, memo.quotes, strict=True)):
            lines.append(FOLD_LINE)
        for entry, text in zip(memo.quotes, folded, strict=True):
            line = entry.flag
            lines += [flag_words(line, line.kind.text, line.filing), INDENT + text]
            lines.append(INDENT + entry.document)
    text = "\n".join(lines) + "\n"
    if not text.isascii() or "\r" in text:
        raise RenderRefused("text", "a character that is not ASCII or a carriage return")
    return text
