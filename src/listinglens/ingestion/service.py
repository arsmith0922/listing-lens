from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from listinglens.domain.company import CompanyRef, ResolvedCompany
from listinglens.domain.filing import (
    FilingDocument,
    FilingHeader,
    FilingRef,
    ListedDocument,
    RawDocument,
)
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.issuer import IssuerRecord
from listinglens.domain.profile import CompanyProfile
from listinglens.domain.search import FullTextSearchResult
from listinglens.ingestion.client import EdgarClient
from listinglens.ingestion.repository import EdgarRepository
from listinglens.ingestion.search_repository import FullTextSearchRepository


class IngestionService:
    """Thin facade: both repositories on one shared client, delegated 1:1 with no composition."""

    def __init__(self, client: EdgarClient) -> None:
        self._repository = EdgarRepository(client)
        self._search = FullTextSearchRepository(client)

    def resolve_company(self, ref: CompanyRef) -> ResolvedCompany:
        return self._repository.resolve_company(ref)

    def company_profile(self, company: ResolvedCompany) -> CompanyProfile:
        return self._repository.company_profile(company)

    def list_filings(self, company: ResolvedCompany) -> list[FilingRef]:
        return self._repository.list_filings(company)

    def issuer_record(self, company: ResolvedCompany) -> IssuerRecord:
        return self._repository.issuer_record(company)

    def fetch_document(
        self, company: ResolvedCompany, accession: AccessionNumber, document_name: str
    ) -> FilingDocument:
        return self._repository.fetch_document(company, accession, document_name)

    def filing_header(self, company: ResolvedCompany, accession: AccessionNumber) -> FilingHeader:
        return self._repository.filing_header(company, accession)

    def filing_documents(
        self, company: ResolvedCompany, accession: AccessionNumber
    ) -> tuple[ListedDocument, ...]:
        return self._repository.filing_documents(company, accession)

    def primary_document(
        self, company: ResolvedCompany, accession: AccessionNumber, listed: str
    ) -> RawDocument:
        return self._repository.primary_document(company, accession, listed)

    def search(
        self,
        query: str,
        *,
        forms: frozenset[str] = frozenset(),
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> FullTextSearchResult:
        return self._search.search(query, forms=forms, start_date=start_date, end_date=end_date)

    def search_documents(
        self, query: str, *, forms: frozenset[str], ciks: Sequence[Cik], window: int
    ) -> FullTextSearchResult:
        return self._search.search_documents(query, forms=forms, ciks=ciks, window=window)
