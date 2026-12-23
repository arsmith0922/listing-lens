from __future__ import annotations

from collections.abc import Sequence

from listinglens.domain.pathway import Pathway
from listinglens.domain.settling import PhraseMatch
from listinglens.tools.models_settle import (
    FoundPhraseView,
    PassedOverView,
    PhraseStatus,
    SettlementDocumentView,
    SettlementView,
    settled_route,
)
from listinglens.tools.project_removal import quote_view
from listinglens.tools.project_route import cite, failure_kind
from listinglens.tools.settle_step import SettleDocument, SettleStep

# The settle step as classify_pathway shows it (D86): for each of the set's documents, in its order,
# the filing looked at last with the file its own page types as its form, and each statement stepped
# over before it (D97). For each route a phrase was found for, its first calibrated or blocking
# phrase in the text's order, or its first provisional one when it has neither, with how often the
# route's phrases count.


def settlement_view(step: SettleStep) -> SettlementView:
    documents = tuple(_document(step, document) for document in step.documents)
    return SettlementView(
        status=step.status,
        text_rules=step.text_rules,
        reading_rules=step.reading_rules,
        documents=documents,
        settled=settled_route(documents),
    )


def _document(step: SettleStep, done: SettleDocument) -> SettlementDocumentView:
    reading = done.reading
    return SettlementDocumentView(
        role=done.document.role,
        filing=cite(done.document.filing),
        document=done.name,
        status=done.status,
        error=failure_kind(done.error),
        not_read=None if reading is None else reading.not_read,
        found=() if reading is None else _found(step, reading.matches),
        passed_over=tuple(
            PassedOverView(filing=cite(passed.document.filing), note=quote_view(passed.note))
            for passed in done.passed_over
        ),
    )


def _found(step: SettleStep, matches: Sequence[PhraseMatch]) -> tuple[FoundPhraseView, ...]:
    """Per route, in the order each route's first match comes: its matches, the one shown and
    how many there are."""
    by_route: dict[Pathway, list[tuple[PhraseMatch, PhraseStatus]]] = {}
    for match in matches:
        for phrase in step.phrases:
            if phrase.phrase == match.phrase:
                by_route.setdefault(phrase.route, []).append((match, phrase.status))
    views: list[FoundPhraseView] = []
    for route, uses in by_route.items():
        shown, status = next(((m, s) for m, s in uses if s != "provisional"), uses[0])
        views.append(
            FoundPhraseView(
                route=route,
                phrase=shown.phrase,
                status=status,
                uses=len(uses),
                quote=quote_view(shown.quote),
            )
        )
    return tuple(views)
