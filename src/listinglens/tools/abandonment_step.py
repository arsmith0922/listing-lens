from __future__ import annotations

from datetime import date

from listinglens.domain.abandonment import Abandonment, AbandonmentStatus
from listinglens.domain.identifiers import Cik
from listinglens.domain.issuer import IssuerRecord
from listinglens.ingestion.service import IngestionService
from listinglens.routes.abandonment import (
    AbandonmentCheck,
    abandonment_found,
    abandonment_query,
    abandonment_to_check,
)
from listinglens.tools.project_abandonment import AbandonmentLookup, AbandonmentStep
from listinglens.tools.project_route import LOOKUP_FAILURES

# The searches for an SEC order declaring a registration abandoned (D96), one for each the plan
# names up to its limit, before any other request but the record. It calls the same functions the
# recorder calls (routes/abandonment.py), so what was recorded is what the tool asks for. A search
# that fails with one of the seven kinds is reported by its kind and says nothing about whether
# the registration was abandoned. Any other error is not caught (D80).


def _nothing(check: AbandonmentCheck, status: AbandonmentStatus) -> Abandonment:
    return Abandonment(file_number=check.file_number, status=status, order=None, document=None)


def _search(ingestion: IngestionService, cik: Cik, check: AbandonmentCheck) -> AbandonmentLookup:
    query = abandonment_query(cik, check.file_number)
    try:
        found = ingestion.search_documents(
            query.query, forms=query.forms, ciks=query.ciks, window=query.window
        )
    except LOOKUP_FAILURES as error:
        return AbandonmentLookup(check, "unavailable", _nothing(check, "unavailable"), error)
    return AbandonmentLookup(check, "read", abandonment_found(check, found.hits))


def abandonment_step(
    ingestion: IngestionService, record: IssuerRecord, today: date
) -> AbandonmentStep:
    plan = abandonment_to_check(record, today)
    searched = [_search(ingestion, record.cik, check) for check in plan.to_search]
    past = [
        AbandonmentLookup(check, "limit_reached", _nothing(check, "limit_reached"))
        for check in plan.limit_reached
    ]
    return AbandonmentStep((*searched, *past))
