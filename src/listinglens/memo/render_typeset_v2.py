from __future__ import annotations

import re
from typing import Final, Literal

from listinglens.memo.render_model import Segment, Text, Value
from listinglens.memo.render_rules_v2 import RULES_V2

# Two typographic rules for a v2 claim (D92), applied to its segments when it is rendered, after
# v1's fill, and never to the narrative the record keeps. render_fill_v2 is the one module that
# calls them, so v1 never reaches them.
#
# The article. Where the writer's prose puts "a", "A", "an" or "An" directly before a placeholder,
# as a word of its own and one space from it, the article is set to "a" or "an" by how the value
# filled in is read aloud, and keeps the writer's capital. A value that starts with a digit is read
# by its leading number, commas ignored: "an" when it begins with 8, or when it is 11 or 18 followed
# by nothing or by whole groups of three digits, and "a" for every other number. A run of capitals
# (two or more, or one not followed by a small letter) is spelled out letter by letter when it is
# four letters or fewer, or when no letter after its first is a vowel, and any other run is read as
# a word. A run of three or four capitals followed by a space and another run of two or more
# capitals is read as a word, as the first word of a name written in capitals (NEW YORK, HONG KONG,
# SPAC IPO). Spelled out, a run takes "an" when its first letter's name begins with a vowel sound.
# A word takes "an" when it begins with a vowel letter, except a word that begins with a "you"
# sound. A value that starts with neither a letter nor a digit leaves the writer's article as
# written.
#
# The quotation marks. Where the renderer puts a value between its own straight double quotation
# marks (a field whose rule is "quoted") and the writer's prose has a straight double quotation mark
# directly before the placeholder and another directly after it, the writer's two marks are dropped.
# A mark on one side only, and marks around any other value, are left as written.
Article = Literal["a", "an"]
QUOTED: Final = frozenset(key for key, rule in RULES_V2.items() if rule == "quoted")
VOWELS: Final = frozenset("AEIOU")
VOWEL_NAMED: Final = frozenset("AEFHILMNORSX")  # letters whose names begin with a vowel sound
YOU_SOUND: Final = ("uni", "use", "usu", "uti", "eu")  # words that begin with a "you" sound
_BEFORE: Final = re.compile(r"\b(a|A|an|An) \Z")
_NUMBER: Final = re.compile(r"[0-9][0-9,]*")
_CAPITALS: Final = re.compile(r"[A-Z]+(?![a-z])")
_NEXT_CAPITALS: Final = re.compile(r" [A-Z]{2,}(?![a-z])")


def _of_number(value: str) -> Article:
    """By the leading number, commas ignored: eight, eleven or eighteen begin with a vowel."""
    found = _NUMBER.match(value)
    digits = "" if found is None else found.group(0).replace(",", "")
    if digits.startswith("8"):
        return "an"
    if digits[:2] in ("11", "18") and (len(digits) - 2) % 3 == 0:
        return "an"
    return "a"


def _spelled(value: str, run: re.Match[str]) -> bool:
    """Whether a run of capitals at the start of the value is read letter by letter."""
    letters = run.group(0)
    if not VOWELS & set(letters[1:]):
        return True
    named = len(letters) > 2 and _NEXT_CAPITALS.match(value, run.end()) is not None
    return len(letters) <= 4 and not named


def article_for(value: str) -> Article | None:
    """The article a careful reader puts before the value, or None when the value starts with
    neither a letter nor a digit, so the writer's article stands."""
    first = value[:1]
    if not (first.isascii() and first.isalnum()):
        return None
    if first.isdigit():
        return _of_number(value)
    run = _CAPITALS.match(value)
    if run is not None and _spelled(value, run):
        return "an" if run.group(0)[0] in VOWEL_NAMED else "a"
    word = value.lower()
    if word.startswith(YOU_SOUND):
        return "a"
    return "an" if word[0] in "aeiou" else "a"


def _articles(segments: list[Segment]) -> None:
    """Each article directly before a value set by the value's reading, keeping its capital."""
    for index in range(1, len(segments)):
        before, value = segments[index - 1], segments[index]
        if not isinstance(before, Text) or isinstance(value, Text):
            continue
        found = _BEFORE.search(before.text)
        wanted = None if found is None else article_for(value.text)
        if found is None or wanted is None:
            continue
        article = wanted.capitalize() if found.group(1)[0] == "A" else wanted
        segments[index - 1] = Text(text=before.text[: found.start(1)] + article + " ")


def _unquoted(segments: list[Segment]) -> None:
    """The writer's two marks dropped around a value the renderer quotes itself."""
    for index in range(1, len(segments) - 1):
        before, value, after = segments[index - 1], segments[index], segments[index + 1]
        if not (isinstance(value, Value) and value.key in QUOTED):
            continue
        if not (isinstance(before, Text) and isinstance(after, Text)):
            continue
        if before.text.endswith('"') and after.text.startswith('"'):
            segments[index - 1] = Text(text=before.text[:-1])
            segments[index + 1] = Text(text=after.text[1:])


def typeset(segments: tuple[Segment, ...]) -> tuple[Segment, ...]:
    """A claim's segments with both rules applied, and no prose left empty by a dropped mark."""
    typed = list(segments)
    _articles(typed)
    _unquoted(typed)
    return tuple(
        segment for segment in typed if not (isinstance(segment, Text) and not segment.text)
    )
