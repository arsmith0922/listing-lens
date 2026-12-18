"""The accusation list is frozen by D90, as D69 froze D67's lists: the live list is held to a
pinned copy and its digest, the five known misses still pass it, the three false-positive
candidates still fire, and the record that names them verbatim is D90. A change that closes a
miss, removes a candidate or touches an entry fails here until a new record supersedes D90 and the
recorded drafts are classified again."""

from __future__ import annotations

import hashlib
from pathlib import Path

from listinglens.memo import rules_text as rt
from listinglens.memo.canonical import dumps
from listinglens.memo.layouts import V2
from listinglens.memo.rules_accusation import ACCUSATION_PHRASES
from tests import memo_frozen_accusations as frozen

FROZEN = (
    "This list is frozen by D90. A change needs a new decision record that supersedes D90 and a "
    "new classification of recorded drafts."
)
DECISIONS = Path(__file__).resolve().parents[1] / "DECISIONS.md"


def test_the_live_list_equals_the_pinned_copy_entry_for_entry() -> None:
    assert ACCUSATION_PHRASES == frozen.ACCUSATION_PHRASES, FROZEN
    assert len(ACCUSATION_PHRASES) == len(set(ACCUSATION_PHRASES)) == 67
    assert V2.accusations is ACCUSATION_PHRASES
    assert len(FROZEN) == 129


def test_the_digest_of_the_list_is_pinned() -> None:
    digest = hashlib.sha256(dumps(list(ACCUSATION_PHRASES)).encode("ascii")).hexdigest()
    assert digest == frozen.DIGEST, FROZEN
    pinned = hashlib.sha256(dumps(list(frozen.ACCUSATION_PHRASES)).encode("ascii")).hexdigest()
    assert pinned == frozen.DIGEST


def test_the_five_known_misses_still_pass_the_list() -> None:
    assert len(frozen.KNOWN_MISSES) == 5
    for text in frozen.KNOWN_MISSES:
        assert rt.phrases_in(text, ACCUSATION_PHRASES) == (), f"{text}: {FROZEN}"


def test_the_three_false_positive_candidates_still_fire_on_the_entry_named() -> None:
    assert len(frozen.FALSE_POSITIVE_CANDIDATES) == 3
    for text, entry in frozen.FALSE_POSITIVE_CANDIDATES:
        assert rt.phrases_in(text, ACCUSATION_PHRASES) == (entry,), f"{text}: {FROZEN}"


def test_d90_is_the_record_and_names_the_misses_and_the_candidates_verbatim() -> None:
    text = DECISIONS.read_text(encoding="utf-8")
    start = text.index("### D90: ")
    record = text[start : text.index("### D89: ", start)]
    assert "frozen" in record and "67" in record
    for wording in frozen.KNOWN_MISSES:
        assert wording in record, wording
    for wording, _ in frozen.FALSE_POSITIVE_CANDIDATES:
        assert wording in record, wording
