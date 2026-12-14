"""The boundary of D87's two readers inside reader/: the auditor-change reading's words sit in
reader/auditor_words.py alone, and the going-concern reading's in reader/going_concern_words.py
alone, so their modules hold no word literal, only the names of outcomes and reasons. Neither
words file holds a search phrase as a constant: they hold the patterns a reading reads by, such
as going\\s+concern, while the searches' phrases stay in flags/forms.py."""

from __future__ import annotations

from pathlib import PurePosixPath

from tests.test_issuer_boundaries import _sources
from tests.test_reader_boundaries import PACKAGE, search_literals, word_literals

AUDITOR_WORDS = (*PACKAGE, "auditor_words.py")
AUDITOR_MODULES = ((*PACKAGE, "auditor.py"),)
CONCERN_WORDS = (*PACKAGE, "going_concern_words.py")
CONCERN_MODULES = ((*PACKAGE, "going_concern.py"), (*PACKAGE, "going_concern_reports.py"))


def _named(files: dict[str, str], prefix: str) -> set[str]:
    return {rel for rel in files if PurePosixPath(rel).name.startswith(prefix)}


def test_the_auditor_reading_s_words_sit_only_in_auditor_words() -> None:
    files = dict(_sources(*PACKAGE))
    words = "/".join(AUDITOR_WORDS)
    assert _named(files, "auditor") == {words, *("/".join(m) for m in AUDITOR_MODULES)}
    for module in AUDITOR_MODULES:
        assert word_literals(files["/".join(module)]) == set()
    held = word_literals(files[words])
    assert "Auditor change" in held and len(held) >= 7  # the home holds them


def test_the_going_concern_reading_s_words_sit_only_in_going_concern_words() -> None:
    files = dict(_sources(*PACKAGE))
    words = "/".join(CONCERN_WORDS)
    assert _named(files, "going_concern") == {words, *("/".join(m) for m in CONCERN_MODULES)}
    for module in CONCERN_MODULES:
        assert word_literals(files["/".join(module)]) == set()
    held = word_literals(files[words])
    assert "Going concern" in held and len(held) >= 12


def test_the_words_files_hold_patterns_and_never_a_search_phrase() -> None:
    files = dict(_sources(*PACKAGE))
    for words in (AUDITOR_WORDS, CONCERN_WORDS):
        assert search_literals(files["/".join(words)]) == set()
    concern = word_literals(files["/".join(CONCERN_WORDS)])
    assert any(r"going\s+concern" in value for value in concern)
    assert any(r"substantial\s+doubt" in value for value in concern)
    auditor = word_literals(files["/".join(AUDITOR_WORDS)])
    assert any(r"we\s+agree\s+with" in value for value in auditor)
