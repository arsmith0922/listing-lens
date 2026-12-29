from __future__ import annotations

from collections.abc import Sequence

import httpx

from listinglens.core.errors import (
    CompanyNotFound,
    FilingNotFound,
    IngestionError,
    InputValidationError,
    MalformedPayload,
    UndecodableDocument,
)
from listinglens.domain.company import CompanyRef, ResolvedCompany
from listinglens.domain.filing import (
    FilingDocument,
    FilingHeader,
    FilingRef,
    ListedDocument,
    RawDocument,
    SourceText,
)
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.issuer import IssuerRecord
from listinglens.domain.profile import CompanyProfile
from listinglens.ingestion import endpoints
from listinglens.ingestion.client import EdgarClient
from listinglens.ingestion.company_index import CompanyIndex
from listinglens.ingestion.filing_rows import page_to_filing_refs
from listinglens.ingestion.issuer_rows import issuer_record_of
from listinglens.ingestion.payloads.archives import ArchivesIndex
from listinglens.ingestion.payloads.header import header_document_name, parse_filing_header
from listinglens.ingestion.payloads.index_page import index_page_name, parse_index_page
from listinglens.ingestion.payloads.submissions import FilingIndexPage, SubmissionsDocument
from listinglens.ingestion.payloads.tickers import CompanyTickersMap
from listinglens.ingestion.responses import decode_json, ensure_success


def _without_exchange(tickers: Sequence[str], exchanges: Sequence[str | None]) -> tuple[str, ...]:
    """The tickers the record lists with a null exchange, each by its place in the two lists. Empty
    when the lists differ in length, since then no place is sure."""
    if len(tickers) != len(exchanges):
        return ()
    pairs = zip(tickers, exchanges, strict=True)
    return tuple(ticker for ticker, exchange in pairs if exchange is None)


class EdgarRepository:
    def __init__(self, client: EdgarClient) -> None:
        self._client = client

    def resolve_company(self, ref: CompanyRef) -> ResolvedCompany:
        """Resolve ref to a company, taking the first field present in the order cik, ticker, name.

        No cross-check is made when a ref carries more than one field. Submissions are always
        fetched, on the cik path too, to validate the CIK exists and to canonicalize issuer_name.
        """
        cik = self._cik_for(ref)
        document = self._submissions(cik)
        return ResolvedCompany(cik=cik, issuer_name=document.name, ref=ref)

    def company_profile(self, company: ResolvedCompany) -> CompanyProfile:
        """The company's tickers and exchanges, from the same submissions the resolution read. A
        null exchange is left out (D95), and its ticker is named in without_exchange (D99)."""
        document = self._submissions(company.cik)
        return CompanyProfile(
            cik=company.cik,
            name=document.name,
            entity_type=document.entity_type,
            tickers=tuple(document.tickers),
            exchanges=tuple(name for name in document.exchanges if name is not None),
            without_exchange=_without_exchange(document.tickers, document.exchanges),
        )

    def list_filings(self, company: ResolvedCompany) -> list[FilingRef]:
        """All filings, newest first: filings.recent, then each overflow page in listed order."""
        return self._all_refs(company.cik, self._submissions(company.cik))

    def issuer_record(self, company: ResolvedCompany) -> IssuerRecord:
        """The company fields of the submissions record and every filing, read exactly as
        list_filings reads them (D77)."""
        document = self._submissions(company.cik)
        return issuer_record_of(document, company.cik, self._all_refs(company.cik, document))

    def _all_refs(self, cik: Cik, document: SubmissionsDocument) -> list[FilingRef]:
        refs = page_to_filing_refs(document.filings.recent, cik, endpoints.submissions_url(cik))
        for overflow in document.filings.files:
            try:
                url = endpoints.submissions_overflow_url(cik, overflow.name)
            except InputValidationError as exc:
                raise MalformedPayload(
                    url=endpoints.submissions_url(cik), field="filings.files", detail=str(exc)
                ) from exc
            missing = MalformedPayload(url=url, field="filings.files", detail="listed file is 404")
            response = self._get_ok(url, not_found=missing)
            page = FilingIndexPage.parse(decode_json(response, url), url)
            refs.extend(page_to_filing_refs(page, cik, url))
        return refs

    def fetch_document(
        self, company: ResolvedCompany, accession: AccessionNumber, document_name: str
    ) -> FilingDocument:
        index_url = endpoints.filing_index_url(company.cik, accession)
        no_filing = FilingNotFound(identifier=accession.dashed, identifier_kind="accession_no")
        index_response = self._get_ok(index_url, not_found=no_filing)
        index = ArchivesIndex.parse(decode_json(index_response, index_url), index_url)
        if document_name not in {item.name for item in index.directory.item}:
            raise FilingNotFound(identifier=document_name, identifier_kind="document")
        try:
            url = endpoints.filing_document_url(company.cik, accession, document_name)
        except InputValidationError as exc:
            raise MalformedPayload(
                url=index_url, field="directory.item.name", detail=str(exc)
            ) from exc
        no_document = FilingNotFound(identifier=document_name, identifier_kind="document")
        body = self._get_ok(url, not_found=no_document).content
        try:
            text = body.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise UndecodableDocument(url=url, detail=str(exc)) from exc
        return FilingDocument(
            accession_no=accession, document_name=document_name, content=SourceText(text=text)
        )

    def filing_header(self, company: ResolvedCompany, accession: AccessionNumber) -> FilingHeader:
        """The filing's SEC header (D78): the one {accession}-index-headers.html its index lists,
        read strictly for CIKs and SICs, never a name."""
        index_url = endpoints.filing_index_url(company.cik, accession)
        no_filing = FilingNotFound(identifier=accession.dashed, identifier_kind="accession_no")
        index_response = self._get_ok(index_url, not_found=no_filing)
        index = ArchivesIndex.parse(decode_json(index_response, index_url), index_url)
        name = header_document_name(accession)
        listed = sum(1 for item in index.directory.item if item.name == name)
        if listed == 0:
            raise FilingNotFound(identifier=name, identifier_kind="document")
        if listed > 1:
            detail = f"{name} is listed {listed} times"
            raise MalformedPayload(url=index_url, field="directory.item.name", detail=detail)
        url = endpoints.filing_document_url(company.cik, accession, name)
        no_header = FilingNotFound(identifier=name, identifier_kind="document")
        return parse_filing_header(self._get_ok(url, not_found=no_header).content, url, accession)

    def filing_documents(
        self, company: ResolvedCompany, accession: AccessionNumber
    ) -> tuple[ListedDocument, ...]:
        """The documents the filing's own index page lists, each with the type the filing gives it
        (D97): one request for {accession}-index.htm under the company's own CIK, never the
        index.json, which types no file. A 404 is FilingNotFound and a page that cannot be read is
        MalformedPayload."""
        url = endpoints.filing_document_url(company.cik, accession, index_page_name(accession))
        missing = FilingNotFound(identifier=accession.dashed, identifier_kind="accession_no")
        return parse_index_page(self._get_ok(url, not_found=missing).content, url, accession)

    def primary_document(
        self, company: ResolvedCompany, accession: AccessionNumber, listed: str
    ) -> RawDocument:
        """A filing's primary document, by the name the submissions record gives it (D81) or the
        filing's own index page types as its form (D97), fetched by that name alone: one request
        under the company's own CIK, never the index. An XML form's raw document is fetched, never
        its rendering. A name that cannot be one is MalformedPayload, a 404 is FilingNotFound, and
        the exact bytes are returned."""
        try:
            name = endpoints.raw_document_name(listed)
            url = endpoints.filing_document_url(company.cik, accession, name)
        except InputValidationError as exc:
            source = endpoints.submissions_url(company.cik)
            raise MalformedPayload(url=source, field="primaryDocument", detail=str(exc)) from exc
        missing = FilingNotFound(identifier=name, identifier_kind="document")
        content = self._get_ok(url, not_found=missing).content
        return RawDocument(accession_no=accession, document_name=name, url=url, content=content)

    def _cik_for(self, ref: CompanyRef) -> Cik:
        if ref.cik is not None:
            return ref.cik
        if ref.ticker is not None:
            return self._ticker_index().by_ticker(ref.ticker)
        if ref.name is None:
            raise InputValidationError(field="company_ref", value="<empty>")
        return self._ticker_index().by_name(ref.name)

    def _ticker_index(self) -> CompanyIndex:
        url = endpoints.company_tickers_url()
        response = self._get_ok(url, not_found=None)
        return CompanyIndex.from_map(CompanyTickersMap.parse(decode_json(response, url), url))

    def _submissions(self, cik: Cik) -> SubmissionsDocument:
        url = endpoints.submissions_url(cik)
        missing = CompanyNotFound(identifier=cik.padded, identifier_kind="cik")
        response = self._get_ok(url, not_found=missing)
        return SubmissionsDocument.parse(decode_json(response, url), url)

    def _get_ok(self, url: str, *, not_found: IngestionError | None) -> httpx.Response:
        response = self._client.get(url)
        if response.status_code == 404 and not_found is not None:
            raise not_found
        return ensure_success(response, url)
