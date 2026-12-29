from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from listinglens.domain.identifiers import Cik


class CompanyProfile(BaseModel):
    """What the SEC's submissions record about a company beyond its name: its tickers, the
    exchanges it lists, and which of the tickers it lists with no exchange (D99). Filer-supplied
    strings, kept exactly as the SEC spells them."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    cik: Cik
    name: str
    entity_type: str
    tickers: tuple[str, ...]
    exchanges: tuple[str, ...]
    without_exchange: tuple[str, ...]
