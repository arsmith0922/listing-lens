"""check_standards' three tiers through the protocol (D85): in brief with no tier named for an
initial listing, and in full with full_detail, each arriving as the service returned it and under
its wire ceiling (content text plus structured content plus isError, compact JSON-RPC encoding).
The brief ceiling is shared with the live smoke script through tests/test_server_calls.CEILINGS;
the full one is reached only by asking for full_detail, as the memo does over its own client."""

from __future__ import annotations

from pathlib import Path

import pytest
from mcp import Client

from listinglens.tools.args import CheckStandardsArgs
from listinglens.tools.models_brief import TierBriefView
from listinglens.tools.models_check import CheckStandardsResult
from listinglens.tools.models_tier import TierView
from tests.server_support import recorded_server
from tests.test_server_calls import CEILINGS, COMPANIES, call, expected, wire_bytes

# The three tiers in full (D47): ATA Creativity measures 164,226 bytes on the wire (D85).
FULL_WIRE_CEILING = 180_000


@pytest.mark.anyio
@pytest.mark.parametrize("full", [False, True], ids=["brief", "full_detail"])
@pytest.mark.parametrize("cik", COMPANIES)
async def test_the_three_tiers_arrive_as_the_service_returned_them(
    tmp_path: Path, cik: str, full: bool
) -> None:
    arguments: dict[str, object] = {
        "cik": cik,
        "listing_type": "initial",
        "pathway": "traditional_ipo",
        **({"full_detail": True} if full else {}),
    }
    async with Client(recorded_server(tmp_path / "s")) as client:
        text, structured = await call(client, "check_standards", arguments, CheckStandardsResult)
    args = CheckStandardsArgs.model_validate(arguments)
    assert structured == await expected(tmp_path, "check_standards", args)
    parsed = CheckStandardsResult.model_validate_json(text)
    assert all(isinstance(t, TierView if full else TierBriefView) for t in parsed.tiers)
    ceiling = FULL_WIRE_CEILING if full else CEILINGS["check_standards (three tiers)"]
    assert wire_bytes(text, structured) <= ceiling
