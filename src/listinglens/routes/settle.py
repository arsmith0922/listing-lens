from __future__ import annotations

from collections.abc import Sequence

from listinglens.domain.pathway import Pathway
from listinglens.routes.models import CandidateSet, PhraseStatus, RouteResult, Settlement

# How step 4 settles a candidate set (D78, D86): only with a cited match of one of its calibrated
# phrases, and never while a blocking phrase is found. The route layer never reads filing text:
# the matches arrive as Settlements, each the reader's own match and quote.


def _accepted(candidates: CandidateSet, settlement: Settlement, status: PhraseStatus) -> bool:
    """The settlement names one of its route's phrases of this status in this set, and its match
    lies in the primary document of a filing of a role the phrase is looked for in. An exhibit can
    carry either route's phrase, so it never counts."""
    match = settlement.found.match
    for phrase in candidates.settle_by:
        if (phrase.route, phrase.phrase) != (settlement.route, settlement.found.phrase):
            continue
        return phrase.status == status and any(
            document.role in phrase.roles
            and document.filing.accession_no == match.accession_no
            and document.filing.cik == match.cik
            and document.primary_document is not None
            and document.primary_document == match.document_name
            for document in candidates.documents
        )
    return False


def settle(candidates: CandidateSet, settlements: Sequence[Settlement]) -> Pathway | None:
    """The one candidate route every accepted settlement names, or None: settlements for two
    routes, none accepted, or a blocking phrase found leave the candidates as they are."""
    if any(_accepted(candidates, s, "blocking") for s in settlements):
        return None
    accepted = {s.route for s in settlements if _accepted(candidates, s, "calibrated")}
    if len(accepted) != 1 or not accepted <= set(candidates.routes):
        return None
    return next(iter(accepted))


def settled(result: RouteResult, settlements: Sequence[Settlement]) -> RouteResult:
    """The result settled when its candidates settle: outcome route with that route, the
    candidates kept as the set it settled and the accepted settlements in settled_by. Every other
    part is copied, so the stage and the events never change. Otherwise the result unchanged."""
    candidates = result.candidates
    route = None if candidates is None else settle(candidates, settlements)
    if candidates is None or route is None:
        return result
    accepted = tuple(
        s for s in settlements if s.route == route and _accepted(candidates, s, "calibrated")
    )
    return RouteResult.model_validate(
        {**dict(result), "outcome": "route", "route": route, "settled_by": accepted}
    )
