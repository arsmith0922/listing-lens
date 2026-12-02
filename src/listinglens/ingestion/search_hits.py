from __future__ import annotations

from collections.abc import Sequence

from listinglens.core.errors import InputValidationError, MalformedPayload
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.search import FullTextHit
from listinglens.ingestion import endpoints
from listinglens.ingestion.payloads.search import Hit


def _document_name(hit: Hit, url: str) -> str:
    """The document a hit's _id names. EFTS writes it as accession:filename; the accession must be
    the hit's own and the name a plain file name (D23), or the page is malformed."""
    accession, colon, name = hit.id.partition(":")
    if not colon or accession != hit.source.adsh:
        raise MalformedPayload(url=url, field="_id", detail=f"{hit.id!a} is not {hit.source.adsh}")
    try:
        return endpoints.document_name(name)
    except InputValidationError as exc:
        raise MalformedPayload(url=url, field="_id", detail=str(exc)) from exc


def project_hits(hits: Sequence[Hit], url: str) -> list[FullTextHit]:
    """One page's hits, one per document and in EFTS's order, each projected; a malformed adsh,
    cik or _id fails loudly with the page's URL."""
    return [
        FullTextHit(
            accession=AccessionNumber.parse(hit.source.adsh),
            document_name=_document_name(hit, url),
            ciks=tuple(Cik.parse(cik) for cik in hit.source.ciks),
            form=hit.source.form,
            file_date=hit.source.file_date,
            file_type=hit.source.file_type,
            file_description=hit.source.file_description,
        )
        for hit in hits
    ]


def first_per_accession(hits: Sequence[FullTextHit]) -> list[FullTextHit]:
    """The first hit of each filing, in order (D24): a filing's other documents are dropped."""
    seen: set[str] = set()
    kept: list[FullTextHit] = []
    for hit in hits:
        if hit.accession.dashed not in seen:
            seen.add(hit.accession.dashed)
            kept.append(hit)
    return kept
