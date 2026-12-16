"""The workflow's page, text and files for either record (D88, commit 5b, ruling 10): a v2 record's
three files (its JSON ASCII-escaped, its page and its text), agmh-live-1's record written through
record_json to its committed bytes, and the v1 path through save.py writing the bytes it wrote at
6a3b302 (digests taken by running that commit's own save.py on the same records)."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Final

import pytest

from listinglens.workflow.page import memo_page, memo_text
from listinglens.workflow.record_v2 import load_record, record_json
from listinglens.workflow.save import FILES, folder_name, memo_files, save_memo
from tests.record_support import NINE, record_of
from tests.record_support_v2 import record_v2
from tests.test_memo_page_v2 import DIGEST

LIVE: Final = Path(__file__).parent / "fixtures" / "memos" / "agmh-live-1" / "record.json"
TEXT_DIGEST: Final = "0c7d52c60e0311aab7e51417f301e5835ee2557e5c2baa4477bd03aefe566c94"
# The SHA-256 of record.json, memo.html and memo.txt in that order, as 6a3b302's save.py wrote them.
AT_6A3B302: Final = {
    "aacg.one": "c8f756d2271ea9f437932e72ed8c217df0c024c97b6943283661bdd101155e5d",
    "agmh.one": "3bedd87e1a954955b9625ea1b81bcb2a002c7d148a63acece2082923379c1566",
    "aixi.one": "49ca7637c21d793546c23150144eedd086bbc46baa4f0bca3f18fd7b374722f7",
    "credit_suisse.one": "ea30fe19e6e294babab1e2b79f60f1d3b3288a159ad246c3b5b589ed8fbb2a8c",
    "ge.one": "11ce83c0d225d953b765ad007d9f27f9a3c5dcf833b5ed9b30a5ba019564ea7d",
    "luckin.one": "a6114d37037b695f351e16e4289245b9147ccd76317dbd3ee900b655845b0a1b",
    "trans_american.one": "0df6a137c37016dfa5b50738cdfae65863d51640d34a8684bde7fe45c242bacf",
    "aixi.three": "859e356443ea3c3241102e0f98a6a72a191061b4b01eba8d1c47660f5ffae14a",
    "trans_american.three": "94d6cba219059f098539dd16bc06505c797be0147e9bb4a42e2a89b53d6a39b5",
}


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def test_a_v2_records_files_are_its_escaped_json_its_page_and_its_text() -> None:
    record = record_v2()
    files = memo_files(record)
    assert tuple(files) == FILES
    assert files["record.json"] == record_json(record) == record.model_dump_json(ensure_ascii=True)
    assert files["record.json"].isascii() and files["record.json"] != record.model_dump_json()
    assert (_sha(files["memo.html"]), _sha(files["memo.txt"])) == (DIGEST, TEXT_DIGEST)
    assert files["memo.html"] == memo_page(record) and files["memo.txt"] == memo_text(record)
    assert load_record(files["record.json"]) == record


def test_a_v2_record_is_saved_under_its_own_folder_name(tmp_path: Path) -> None:
    record = record_v2()
    assert folder_name(record) == "AGMH-20261122T120000Z"
    folder = save_memo(tmp_path, folder_name(record), memo_files(record))
    for name, text in memo_files(record).items():
        assert (folder / name).read_bytes() == text.encode("ascii"), name


def test_agmh_live_1s_record_written_through_record_json_is_its_committed_bytes() -> None:
    saved = LIVE.read_bytes()
    loaded = load_record(saved)
    assert record_json(loaded).encode("ascii") == saved
    assert memo_files(loaded)["record.json"].encode("ascii") == saved


@pytest.mark.parametrize("name", NINE)
def test_the_v1_path_through_save_writes_the_bytes_it_wrote_at_6a3b302(
    name: str, tmp_path: Path
) -> None:
    record = record_of(name)
    folder = save_memo(tmp_path, folder_name(record), memo_files(record))
    written = hashlib.sha256()
    for file in FILES:
        written.update((folder / file).read_bytes())
    assert written.hexdigest() == AT_6A3B302[name]
    assert memo_files(record)["record.json"] == record.model_dump_json()
