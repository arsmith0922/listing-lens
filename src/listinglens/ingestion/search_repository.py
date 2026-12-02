from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from listinglens.core.errors import InputValidationError, OutsideFullTextCoverage
from listinglens.domain.identifiers import Cik
from listinglens.domain.search import FullTextHit, FullTextSearchResult
from listinglens.ingestion import endpoints
from listinglens.ingestion.client import EdgarClient
from listinglens.ingestion.payloads.search import SearchResponse
from listinglens.ingestion.responses import decode_json, ensure_success
from listinglens.ingestion.search_hits import first_per_accession, project_hits

# EFTS indexes filings from 2001 on; earlier ranges return HTTP 200 with zero hits (a silent
# wrong answer), so the policy lives here and the pure URL builder stays policy-free.
_COVERAGE_START = date(2001, 1, 1)


class FullTextSearchRepository:
    """Pages EFTS results and stops at the result window by arithmetic, never by probing it.

    full_text_search_url sends no size, so page_size must equal EFTS's server default (100)
    for the offsets to tile contiguously.
    """

    def __init__(
        self, client: EdgarClient, *, page_size: int = 100, result_window: int = 10000
    ) -> None:
        self._client = client
        self._page_size = page_size
        self._result_window = result_window

    def search(
        self,
        query: str,
        *,
        forms: frozenset[str] = frozenset(),
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> FullTextSearchResult:
        """Every filing that matches, by its first document (D24), up to the result window."""
        if start_date is not None and start_date < _COVERAGE_START:
            raise OutsideFullTextCoverage(start_date=start_date, coverage_start=_COVERAGE_START)
        found = self._pages(query, forms, (), start_date, end_date, self._result_window)
        return found.model_copy(update={"hits": tuple(first_per_accession(found.hits))})

    def search_documents(
        self, query: str, *, forms: frozenset[str], ciks: Sequence[Cik], window: int
    ) -> FullTextSearchResult:
        """Every matching document, one hit each, so a filing's cover and its exhibit both come
        back (D84), for these companies only and up to window hits: a whole number of pages no
        larger than the result window, so the paging arithmetic stays D24's."""
        if window % self._page_size or not 0 < window <= self._result_window:
            raise InputValidationError(field="window", value=str(window))
        return self._pages(query, forms, ciks, None, None, window)

    def _pages(
        self,
        query: str,
        forms: frozenset[str],
        ciks: Sequence[Cik],
        start_date: date | None,
        end_date: date | None,
        window: int,
    ) -> FullTextSearchResult:
        collected: list[FullTextHit] = []
        total: int | None = None
        total_is_estimate = False
        truncated = False
        offset = 0
        while True:
            url = endpoints.full_text_search_url(
                query,
                forms=forms,
                ciks=ciks,
                start_date=start_date,
                end_date=end_date,
                from_offset=offset,
            )
            response = ensure_success(self._client.get(url), url)
            page = SearchResponse.parse(decode_json(response, url), url)
            if offset == 0 and page.hits.total is not None:
                total = page.hits.total.value
                total_is_estimate = page.hits.total.relation != "eq"
            collected.extend(project_hits(page.hits.hits, url))
            if len(page.hits.hits) < self._page_size:
                break
            if offset >= window - self._page_size:
                truncated = True
                break
            offset += self._page_size

        return FullTextSearchResult(
            hits=tuple(collected),
            truncated=truncated,
            total=total,
            total_is_estimate=total_is_estimate,
        )
