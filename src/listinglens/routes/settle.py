from __future__ import annotations

from collections.abc import Sequence

from listinglens.core.errors import InputValidationError
from listinglens.domain.pathway import Pathway
from listinglens.routes.models import (
    CandidateSet,
    PhraseStatus,
    ReadDocument,
    RouteResult,
    Settlement,
    SettlingDocument,
)

# How step 4 settles a candidate set (D78, D86): only with a cited match of one of its calibrated
# phrases, and never while a blocking phrase is found. A match counts only in the one file read for
# each of the set's documents, whatever file the record names (D97). The route layer never reads
# filing text: the reads and the matches arrive as arguments, each match the reader's own.


def _check(
    candidates: CandidateSet, reads: Sequence[ReadDocument], earlier: Sequence[SettlingDocument]
) -> None:
    """Refused unless there is one read for each of the set's documents, in the set's order, each
    of the document's own filing or of one of the entry's earlier statements in the same role."""
    fits = len(reads) == len(candidates.documents) and all(
        read.role == own.role
        and read.filing in (own.filing, *(e.filing for e in earlier if e.role == own.role))
        for own, read in zip(candidates.documents, reads, strict=True)
    )
    if not fits:
        raise InputValidationError(field="read_documents", value=candidates.why)


def _accepted(
    candidates: CandidateSet,
    reads: Sequence[ReadDocument],
    settlement: Settlement,
    status: PhraseStatus,
) -> bool:
    """The settlement names one of its route's phrases of this status in this set, and its match
    lies in a file that was read for a role the phrase is looked for in. An exhibit can carry
    either route's phrase, so it never counts."""
    match = settlement.found.match
    for phrase in candidates.settle_by:
        if (phrase.route, phrase.phrase) != (settlement.route, settlement.found.phrase):
            continue
        return phrase.status == status and any(
            read.role in phrase.roles
            and read.filing.accession_no == match.accession_no
            and read.filing.cik == match.cik
            and read.document == match.document_name
            for read in reads
        )
    return False


def settle(
    candidates: CandidateSet,
    reads: Sequence[ReadDocument],
    earlier: Sequence[SettlingDocument],
    settlements: Sequence[Settlement],
) -> Pathway | None:
    """The one candidate route every accepted settlement names, or None: settlements for two
    routes, none accepted, or a blocking phrase found leave the candidates as they are. The earlier
    statements are what earlier_statements gives for the same record and result."""
    _check(candidates, reads, earlier)
    if any(_accepted(candidates, reads, s, "blocking") for s in settlements):
        return None
    accepted = {s.route for s in settlements if _accepted(candidates, reads, s, "calibrated")}
    if len(accepted) != 1 or not accepted <= set(candidates.routes):
        return None
    return next(iter(accepted))


def settled(
    result: RouteResult,
    reads: Sequence[ReadDocument],
    earlier: Sequence[SettlingDocument],
    settlements: Sequence[Settlement],
) -> RouteResult:
    """The result settled when its candidates settle: outcome route with that route, the
    candidates kept as the set it settled and the accepted settlements in settled_by. Every other
    part is copied, so the stage and the events never change. Otherwise the result unchanged."""
    candidates = result.candidates
    route = None if candidates is None else settle(candidates, reads, earlier, settlements)
    if candidates is None or route is None:
        return result
    accepted = tuple(
        s for s in settlements if s.route == route and _accepted(candidates, reads, s, "calibrated")
    )
    return RouteResult.model_validate(
        {**dict(result), "outcome": "route", "route": route, "settled_by": accepted}
    )
