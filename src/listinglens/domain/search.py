from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict

from listinglens.domain.identifiers import AccessionNumber, Cik


class FullTextHit(BaseModel):
    """One full-text search hit, one document of one filing, projected from an already-validated
    payload hit. Its document name comes from the hit's _id, held to its accession and checked as
    every upstream document name is before it can become a URL (D23, D84)."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    accession: AccessionNumber
    document_name: str
    ciks: tuple[Cik, ...]
    form: str
    file_date: date
    file_type: str
    file_description: str | None


class FullTextSearchResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    hits: tuple[FullTextHit, ...]
    truncated: bool
    total: int | None
    total_is_estimate: bool
