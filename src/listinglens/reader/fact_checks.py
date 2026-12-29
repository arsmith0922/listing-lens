from __future__ import annotations

from collections.abc import Callable
from typing import NamedTuple

from listinglens.domain.citation import PassageLocator
from listinglens.domain.reading import (
    AuditorFacts,
    Commitment,
    Confirmed,
    FactNotRead,
    NameFact,
    NotStated,
    Unconfirmed,
    UnderwritingFacts,
    Unproven,
)
from listinglens.reader import fact_words as w
from listinglens.reader.fact_forms import AuditorForm, NamedUnderwriter, UnderwritingForm
from listinglens.reader.quote_search import (
    MIN_WORDS,
    Searchable,
    Source,
    find_quote,
    find_words,
    has_row,
    one_space,
    place_of,
)

# Whether a model's answer about the underwriting or the experts can be confirmed (D98). A name must
# stand in the section and in its own quote, and the quote must hold the words that make it an
# answer. The section is read as well: it may not say the opposite, and an answer of "not stated"
# is taken only when the section has none of the words that would state it. Some documents end a
# line at every printed line, so the lines are joined for the auditor's quote and for a silence
# about the auditor or the underwriters.


class Read(NamedTuple):
    """One section made ready: its searchable text, its sentences, and what a citation needs."""

    held: Searchable
    sentences: tuple[str, ...]
    source: Source


def ready(held: Searchable, source: Source) -> Read:
    return Read(held, w.sentences_of(held.text), source)


def silent(quote: str | None, spoken: bool) -> NotStated | FactNotRead:
    """An answer of "not stated", taken only when it comes with no quote and the section does not
    speak."""
    return FactNotRead(reason="not_silent") if quote is not None or spoken else NotStated()


def _named(
    name: str,
    quote: str | None,
    read: Read,
    unproven: Callable[[str, PassageLocator], Unproven | None],
    *,
    least_words: int = MIN_WORDS,
) -> Confirmed[str] | Unconfirmed[str] | FactNotRead:
    """A name or a place, confirmed when it stands in the section and in its own quote and nothing
    is left unproven. One that stands nowhere is the model's own text, so its characters are
    checked before it is carried."""
    written = one_space(name)
    if find_words(read.held, written) is None:
        if w.OWN_NAME.fullmatch(name) is None:
            return FactNotRead(reason="answer_invalid")
        return Unconfirmed[str](claimed=written, reason="name_not_in_section")
    found = find_quote(read.held, quote, read.source, least_words=least_words)
    if not isinstance(found, PassageLocator):
        return Unconfirmed[str](claimed=written, reason=found)
    if place_of(written, one_space(found.anchor_text)) is None:
        return Unconfirmed[str](claimed=written, reason="name_not_in_quote")
    reason = unproven(written, found)
    if reason is not None:
        return Unconfirmed[str](claimed=written, reason=reason)
    return Confirmed[str](answer=written, citations=(found,))


def _underwriters(
    entries: tuple[NamedUnderwriter, ...], read: Read
) -> tuple[Confirmed[str] | Unconfirmed[str], ...] | NotStated | FactNotRead:
    if not entries:
        return silent(None, w.holds((read.held.flat,), w.ROLE))
    roles = [each for each in read.sentences if w.says((each,), w.ROLE)]

    def unshown(name: str, _: PassageLocator) -> Unproven | None:
        """The section shows the firm as one that underwrites by a table row of its name, or by a
        sentence that holds its name and its role."""
        shown = has_row(read.held, name) or any(place_of(name, each) is not None for each in roles)
        return None if shown else "not_shown_as_underwriter"

    firms: list[Confirmed[str] | Unconfirmed[str]] = []
    for entry in entries:
        firm = _named(entry.name, entry.quote, read, unshown, least_words=1)
        if isinstance(firm, FactNotRead):
            return firm
        firms.append(firm)
    return tuple(firms)


def _commitment(
    form: UnderwritingForm, read: Read
) -> Confirmed[Commitment] | Unconfirmed[Commitment] | NotStated | FactNotRead:
    firm, best = w.says(read.sentences, w.FIRM), w.says(read.sentences, w.BEST)
    if form.commitment == "not_stated":
        return silent(form.commitment_quote, firm or best)
    is_firm = form.commitment == "firm_commitment"
    found = find_quote(read.held, form.commitment_quote, read.source)
    reason: Unproven
    if not isinstance(found, PassageLocator):
        reason = found
    elif not w.says(w.sentences_of(found.anchor_text), w.FIRM if is_firm else w.BEST):
        reason = "words_missing"
    elif (firm, best) != (is_firm, not is_firm):
        reason = "section_disagrees"
    else:
        return Confirmed[Commitment](answer=form.commitment, citations=(found,))
    return Unconfirmed[Commitment](claimed=form.commitment, reason=reason)


def check_underwriting(
    form: UnderwritingForm, held: Searchable, source: Source
) -> UnderwritingFacts:
    """Each firm and the commitment, each confirmed or not by itself."""
    read = ready(held, source)
    return UnderwritingFacts(
        underwriters=_underwriters(form.underwriters, read), commitment=_commitment(form, read)
    )


def _location(form: AuditorForm, auditor: NameFact, read: Read) -> NameFact:
    if form.location is None:
        return silent(form.location_quote, w.holds(read.sentences, w.ADDRESS))

    def elsewhere(_: str, found: PassageLocator) -> Unproven | None:
        """The quote speaks of an office or an address, or it names the confirmed auditor."""
        quote = w.sentences_of(found.anchor_text)
        named = isinstance(auditor, Confirmed) and (
            place_of(auditor.answer, one_space(found.anchor_text)) is not None
        )
        return None if named or w.says(quote, w.ADDRESS) else "words_missing"

    return _named(form.location, form.location_quote, read, elsewhere)


def check_auditor(form: AuditorForm, held: Searchable, source: Source) -> AuditorFacts:
    """The auditor and its location, each confirmed or not by itself. The auditor's name stands for
    an address word only when the auditor itself is confirmed."""
    read = ready(held, source)

    def unaudited(name: str, found: PassageLocator) -> Unproven | None:
        """One sentence of the quote speaks of an audit, and it ties the name to those words."""
        tied = w.audited_by(name)
        quote = w.sentences_of(one_space(found.anchor_text))
        said = any(w.says((each,), w.AUDITED) and w.says((each,), tied) for each in quote)
        return None if said else "words_missing"

    auditor: NameFact
    if form.auditor is None:
        auditor = silent(form.auditor_quote, w.holds((read.held.flat,), w.AUDITED))
    else:
        auditor = _named(form.auditor, form.auditor_quote, read, unaudited)
    return AuditorFacts(auditor=auditor, location=_location(form, auditor, read))
