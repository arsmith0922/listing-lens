from __future__ import annotations

import re
from typing import Final

from listinglens.domain.statement import MAX_LABEL, SectionKind

# The titles a prospectus's contents are read by (D97), and the one file in reader/ that holds
# their words. A title is compared with case, curly quotes, extra spaces and end punctuation
# ignored, and with nothing else forgiven. Each rule is met by the whole title, and each form it
# takes is traced to a recorded or an observed statement, but for a title that begins Underwriting
# and goes on, which is taken from general knowledge. No two rules can be met by one title today,
# because none share a first word. If two ever are, the title gets no kind, and nothing is guessed.
READING_RULES: Final = "1"
COVER: Final = "Cover"  # the label of what comes before the first section the contents list
FURNITURE: Final = "table of contents"  # a link back to the contents, at the top of a page
REQUIRED: Final = "risk factors"  # the one title that every contents list, exactly once
_CURLY: Final = str.maketrans({"\u2018": "'", "\u2019": "'"})
_END: Final = " .,:;"
_STRUCTURE: Final = r"(?:our|corporate|history|structure|and)"
KINDS: Final[tuple[tuple[SectionKind, re.Pattern[str]], ...]] = (
    ("summary", re.compile(r"(?:prospectus )?summary")),
    ("offering", re.compile(r"the offering")),
    ("risk_factors", re.compile(REQUIRED)),
    ("corporate_structure", re.compile(rf"(?=.*\bstructure\b){_STRUCTURE}(?: {_STRUCTURE})*")),
    ("management_discussion", re.compile(r"management's discussion and analysis\b.*")),
    (
        "principal_shareholders",
        re.compile(
            r"principal (?:.* )?(?:share|stock)holders?"
            r"|security ownership of certain beneficial owners\b.*"
        ),
    ),
    ("underwriting", re.compile(r"underwriting\b.*")),
    ("experts", re.compile(r"experts")),
    ("financial_statements", re.compile(r"(?:index to (?:.* )?)?financial statements")),
)


def plain(title: str) -> str:
    """The title as the rules compare it."""
    return " ".join(title.translate(_CURLY).split()).casefold().rstrip(_END)


def kind_of(title: str) -> SectionKind | None:
    """The kind whose rule the whole title meets, or None when no rule or more than one is met."""
    met = [kind for kind, rule in KINDS if rule.fullmatch(plain(title))]
    return met[0] if len(met) == 1 else None


def label_of(title: str) -> str:
    """The title as a label: its own words with single spaces, at most 120 characters."""
    return " ".join(title.split())[:MAX_LABEL].rstrip()
