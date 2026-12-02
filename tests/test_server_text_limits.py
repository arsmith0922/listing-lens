"""The length of every text a client shows the model (D83). Claude Code cuts each MCP tool
description, and the server instructions, at 2,048 characters by default, and cuts a description
silently, so anything past the limit never reaches the model. Every published text is held to
the limit as the server sends it, and the guard is checked against a text padded past it."""

from __future__ import annotations

from pathlib import Path
from typing import Final

import pytest
from mcp import Client

from listinglens.server import descriptions
from tests.server_support import recorded_server

# Claude Code's default cut for a tool description and for the server instructions (D83).
CLIENT_TEXT_LIMIT: Final = 2_048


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


def test_a_text_one_character_past_the_limit_is_caught() -> None:
    assert over_limit({"fits": "x" * CLIENT_TEXT_LIMIT}) == []
    assert over_limit({"cut": "x" * (CLIENT_TEXT_LIMIT + 1)}) == ["cut"]
