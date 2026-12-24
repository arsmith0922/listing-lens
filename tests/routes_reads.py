"""The choice of the reading step (D94) for a result whose settle step read the set's own filings,
each in the file its record names, and stepped over none: the usual case, for the tests that are
about the choice and not about the reads. A result with no candidate set has no read."""

from __future__ import annotations

from listinglens.routes.document import DocumentChoice, NotRead, document_to_read
from listinglens.routes.models import RouteResult
from tests.test_routes_settle import reads_of


def to_read(result: RouteResult) -> DocumentChoice | NotRead:
    reads = () if result.candidates is None else reads_of(result.candidates)
    return document_to_read(result, reads, ())
