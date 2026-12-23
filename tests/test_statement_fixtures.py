"""The 13 whole prospectuses (D97), each compressed in tests/fixtures/edgar/: each gives back the
document whose size and hash its manifest entry records, and that document begins with the window
an earlier run committed. Where the window was cut from the same fetch, the whole document's hash
is also the one recorded with it. The four windows D86 recorded are of an earlier fetch."""

from __future__ import annotations

import hashlib
import json
import lzma

import pytest

from tests.conftest import EDGAR_FIXTURES_DIR

# The run that committed each document's window, by the document's own name.
WINDOWS = {
    "aacg_0001145549-08-000165_h00839b4e424b4.htm": "settling",
    "agmh_0001213900-18-002113_f424b4022018_agmgroup.htm": "settling",
    "aixi_0001213900-23-019350_f424b40323_xiaoicorp.htm": "settling",
    "cnfinance_0001193125-18-318460_d544187df1a.htm": "reading",
    "cnfinance_0001193125-18-320893_d544187d424b4.htm": "reading",
    "ddc_0001213900-23-087762_ff12023a7_ddc.htm": "reading",
    "ddc_0001213900-23-088829_f424b41123_ddc.htm": "reading",
    "fitness_fanatics_0001493152-26-049736_formf-1a.htm": "statement",
    "guitar_group_0001185185-26-005604_guitarf1a1111726.htm": "reading",
    "hacker_interstellar_0001213900-26-128116_ea0243202-22.htm": "reading",
    "jingrui_wang_pu_0001104659-26-125497_tm2611036d2_f1a.htm": "reading",
    "lafayette_energy_0001654954-25-003034_lafa_s1a.htm": "abandonment",
    "luckin_0001047469-19-003174_a2238747z424b4.htm": "settling",
}
MANIFEST: dict[str, dict[str, str | int | bool]] = {
    entry["file"]: entry
    for entry in json.loads((EDGAR_FIXTURES_DIR / "manifest.json").read_bytes())
}
# Every whole document there is, so one with no window named above fails.
WHOLES = sorted(path.name for path in EDGAR_FIXTURES_DIR.glob("whole_*"))


@pytest.mark.parametrize("name", WHOLES)
def test_each_whole_prospectus_gives_back_its_document_and_begins_with_its_window(
    name: str,
) -> None:
    document = name.removeprefix("whole_").removesuffix(".xz")
    window = f"{WINDOWS[document]}_{document}"
    entry, cut = MANIFEST[name], MANIFEST[window]
    whole = lzma.decompress((EDGAR_FIXTURES_DIR / name).read_bytes(), format=lzma.FORMAT_XZ)
    digest = hashlib.sha256(whole).hexdigest()
    assert (entry["compression"], entry["whole_size"], entry["whole_sha256"]) == (
        "xz",
        len(whole),
        digest,
    )
    first = (EDGAR_FIXTURES_DIR / window).read_bytes()
    assert 0 < len(first) < len(whole) and whole.startswith(first)
    assert entry["url"] == cut["url"]
    assert (cut["full_sha256"] == digest) == (WINDOWS[document] != "settling")
