from __future__ import annotations

from listinglens.domain.citation import TextLocator
from listinglens.domain.removal import RemovalReading
from listinglens.tools.models_removal import (
    ClassView,
    Form25LookupView,
    Form25Status,
    LookupFailure,
    ProvisionView,
    QuoteView,
    UnreadClassView,
)
from listinglens.tools.models_structure import SecRecordCitationView

# A Form 25 lookup as the tool shows it (D81, D83): every value copied from the reader's reading,
# never recomputed. The filing arrives already cited, because only the route projection and the
# service may import routes/ (D78), and nothing here imports the reader.


def quote_view(quote: TextLocator) -> QuoteView:
    return QuoteView(
        kind=quote.kind,
        cik=quote.cik.padded,
        accession_no=quote.accession_no.dashed,
        document_name=quote.document_name,
        section_label=quote.section_label,
        anchor_text=quote.anchor_text,
        char_start=quote.char_start,
        char_end=quote.char_end,
    )


def form25_view(
    filing: SecRecordCitationView,
    status: Form25Status,
    reading: RemovalReading | None,
    error: LookupFailure | None,
) -> Form25LookupView:
    if reading is None:
        return Form25LookupView(
            status=status,
            filing=filing,
            document=None,
            text_rules=None,
            effect=None,
            classes=(),
            unread=(),
            not_read=None,
            provision=None,
            error=error,
        )
    box = reading.provision
    return Form25LookupView(
        status=status,
        filing=filing,
        document=reading.document_name,
        text_rules=reading.text_rules,
        effect=reading.effect,
        classes=tuple(ClassView(kind=c.kind, quote=quote_view(c.quote)) for c in reading.classes),
        unread=tuple(
            UnreadClassView(reason=u.reason, quote=None if u.quote is None else quote_view(u.quote))
            for u in reading.unread
        ),
        not_read=reading.not_read,
        provision=None
        if box is None
        else ProvisionView(provision=box.provision, quote=quote_view(box.quote)),
        error=error,
    )
