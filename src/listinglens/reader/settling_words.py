from __future__ import annotations

import re
from typing import Final

# The words and bounds of the settling reading (D86), reading rules version 1, and the one file in
# reader/ that holds them. Fixed rules, no model. reader/ holds no settling phrase: the phrases
# arrive as an argument, and the candidate sets that name them are the route layer's.
READING_RULES: Final = "1"
# The bytes of a main document's start that are read: the smallest round figure at least twice
# the furthest line that settles a recorded company (45,175, AGM Group's F-1/A).
READ_BUDGET: Final = 100_000
SETTLING_SECTION: Final = "Settling phrase"  # the section label of a match and of its quote

# A phrase is negated when one of these is among the NEGATED_WITHIN words before it in its
# sentence. A word is a run of letters, digits, apostrophes (straight or curly) and hyphens.
NEGATORS: Final = ("no", "not", "nor", "without", "other than", "unlike", "none", "neither")
NEGATED_WITHIN: Final = 4
WORD: Final = re.compile(rf"[\w'{chr(0x2019)}-]+")
