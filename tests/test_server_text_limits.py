"""The length of every text a client shows the model (D83), and of every result it receives
(D84). Claude Code cuts each MCP tool description, and the server instructions, at 2,048
characters by default, and cuts a description silently, so anything past the limit never reaches
the model. Every published text is held to the limit as the server sends it, and the guard is
checked against a text padded past it. Claude Code also saves a successful text result longer
than 50,000 characters to a file and gives the model its path instead, so every result ceiling
stays below that but one named exception; the ceilings count bytes, never fewer than characters."""

from __future__ import annotations

from pathlib import Path
from typing import Final

import pytest
from mcp import Client

from listinglens.server import descriptions
from tests.server_support import recorded_server
from tests.test_tools_sizes import CEILINGS

# Claude Code's default cut for a tool description and for the server instructions (D83).
CLIENT_TEXT_LIMIT: Final = 2_048
# Past this many characters Claude Code saves a text result to a file (D84; its docs, "MCP output
# limits and warnings", read 2026-12-01 and 2026-12-02).
CLIENT_SAVE_CHARS: Final = 50_000
# The most a client may receive for the busiest real case (D84), held well under the save.
BUSIEST_CHARS: Final = 30_000
# The one result ceiling past the busiest-case rule (D87): list_red_flags, with its three
# full-text searches read, AGM Group's result about 36,850 bytes, still under the save.
BUSIEST_EXCEPTIONS: Final = frozenset({"list_red_flags"})
# The one result ceiling past the save (D85): all three tiers in full, given only to a caller that
# sets full_detail with no tier named, as the memo does over its own client. full_detail's text
# warns that a client may save it to a file and says to name a tier instead.
SAVE_EXCEPTIONS: Final = frozenset({"check_standards (three tiers, full detail)"})


def over_limit(texts: dict[str, str]) -> list[str]:
    """The names whose text a client would cut."""
    return sorted(name for name, text in texts.items() if len(text) > CLIENT_TEXT_LIMIT)


@pytest.mark.anyio
async def test_every_published_description_and_the_instructions_fit_the_client_limit(
    tmp_path: Path,
) -> None:
    async with Client(recorded_server(tmp_path)) as client:
        tools = (await client.list_tools()).tools
        texts = {tool.name: tool.description or "" for tool in tools}
        texts["instructions"] = client.instructions or ""
    assert len(texts) == 8
    assert over_limit(texts) == []


def test_every_text_in_the_code_fits_the_client_limit() -> None:
    texts = {
        name: value
        for name, value in vars(descriptions).items()
        if name.isupper() and isinstance(value, str)
    }
    assert len(texts) == 8
    assert over_limit(texts) == []


def test_every_result_ceiling_but_one_stays_below_the_client_s_file_save() -> None:
    over = {name for name, ceiling in CEILINGS.items() if ceiling >= CLIENT_SAVE_CHARS}
    assert over == SAVE_EXCEPTIONS


def test_list_red_flags_is_the_one_exception_to_the_busiest_case_rule() -> None:
    held = {"list_red_flags", "check_standards (three tiers)"}
    over = {name for name in held if CEILINGS[name] > BUSIEST_CHARS}
    assert over == BUSIEST_EXCEPTIONS
    assert CEILINGS["list_red_flags"] < CLIENT_SAVE_CHARS


def test_the_brief_three_tier_ceiling_holds_the_busiest_case_rule() -> None:
    """D85: check_standards with no tier named for an initial listing, in brief."""
    assert CEILINGS["check_standards (three tiers)"] <= BUSIEST_CHARS


def test_a_text_one_character_past_the_limit_is_caught() -> None:
    assert over_limit({"fits": "x" * CLIENT_TEXT_LIMIT}) == []
    assert over_limit({"cut": "x" * (CLIENT_TEXT_LIMIT + 1)}) == ["cut"]
