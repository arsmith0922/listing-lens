from __future__ import annotations

import re
from typing import Final

# The words of the auditor-change reading (D87), reading rules version 1, and the one file in
# reader/ that holds them. Fixed rules, no model. Each word is traced to a recorded or built
# sentence (D87 commit 2). The retelling opener, the event date and the conditional markers are
# D84's, in reader/notice_words.py; the window that makes an event a retelling is this one's own.
READING_RULES: Final = "1"
AUDITOR_SECTION: Final = "Auditor change"
# A change dated more than this before its filing is a retelling (ruling 2): far from the recorded
# own changes (0 to 22 days) and from the restatements in AGM Group's proxies (184 to 973 days).
AUDITOR_RETELLING_DAYS: Final = 90

# An auditor: a bare "accountant" is a person (DDC's "an accountant at East Asia Sentinel Group").
AUDITOR: Final = re.compile(
    r"\bauditors?\b|\baccounting\s+firms?\b|\b(?:certifying|principal|independent)\s+accountants?\b",
    re.IGNORECASE,
)
# Who ended the engagement: the company dismissed it, or did not re-appoint or re-elect it, or the
# auditor resigned, declined to stand, chose not to stand or did not seek re-appointment or
# re-election (D87 commit 3, ruling 8: real 20-Fs' wordings). A sentence with one of these is a
# change, never a ratification, though "re-appoint" is a ratification word too.
DISMISSED: Final = re.compile(
    r"\bdismiss(?:es|ed|al)?\b|\bnot\s+to\s+re-?appoint\b|\bnot\s+to\s+re-?elect\b"
    r"|\bnot\s+(?:be\s+)?re-?appointed\b|\bnot\s+(?:be\s+)?re-?elected\b",
    re.IGNORECASE,
)
RESIGNED: Final = re.compile(
    r"\bresign(?:s|ed|ation)?\b|\bdeclin(?:ed|es?)\s+to\s+stand\b|\bnot\s+to\s+stand\s+for\b"
    r"|\bnot\s+(?:to\s+)?seek\s+re-?election\b|\bnot\s+(?:to\s+)?seek\s+re-?appointment\b",
    re.IGNORECASE,
)
# A replacement that does not say who ended it (not_stated).
REPLACED: Final = re.compile(r"\bsucceed(?:s|ed)?\b|\breplac(?:e|es|ed|ing)\b", re.IGNORECASE)
# A ratification or re-appointment: a mention, never a change (ruling 4).
RATIFIED: Final = re.compile(
    r"\bratif(?:y|ies|ied|ying|ication)\b|\bre-?appoint(?:s|ed|ing|ment)?\b", re.IGNORECASE
)
# The outgoing auditor's own letter (R3), which never decides, whatever its exhibit number.
LETTER: Final = re.compile(r"\bwe\s+agree\s+with\s+(?:such|the)\s+statements\b", re.IGNORECASE)
