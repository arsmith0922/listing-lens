from __future__ import annotations

from typing import Final

from listinglens.domain.citation import PassageLocator
from listinglens.domain.reading import (
    Confirmed,
    FactNotRead,
    NotStated,
    Unconfirmed,
    Unproven,
    VieAnswer,
    VieFact,
)
from listinglens.reader import fact_words as w
from listinglens.reader.fact_checks import Read, ready, silent
from listinglens.reader.fact_forms import VieForm
from listinglens.reader.quote_search import Searchable, Source, find_quote, one_space
from listinglens.reader.sentences import sentence_spans

# Whether a model's answer about a VIE structure can be confirmed (D98). The form asks for three
# quotes and a value, and the value is confirmed only when its own quote passes, no other quote
# counts against it, and the section does not say the opposite. The section is what catches a
# present tense about contracts that a later sentence ends: any sentence that may say they ended
# refuses "uses one", whatever quote it came with. What may confirm an end is a shorter list than
# what warns of one. Having none, and a silence, are taken only from a section where every sentence
# with words of control is a clean denial or is about other companies.
_RULES: Final[dict[VieAnswer, w.Rule]] = {"uses_one": w.CONTROL, "ended": w.ENDED}


def _whole(found: PassageLocator, read: Read) -> tuple[str, ...]:
    """Each sentence the quote was taken from, whole, with the words that it may have left out."""
    text = read.held.text
    return tuple(
        one_space(text[start:end])
        for start, end in sentence_spans(text)
        if start < found.char_end and found.char_start < end
    )


def _words_state(answer: VieAnswer, found: PassageLocator, read: Read) -> bool:
    """Whether the quote holds the words of its answer. Having none is a clean denial, in the quote
    and in its whole sentence, and the other two are their own words with no negator."""
    whole = _whole(found, read)
    if any(w.about_others(sentence) for sentence in whole):
        return False
    quote = w.sentences_of(found.anchor_text)
    if answer == "has_none":
        return all(any(map(w.clean_denial, sentences)) for sentences in (quote, whole))
    return w.says(quote, _RULES[answer])


def _section_allows(answer: VieAnswer, found: PassageLocator, read: Read) -> bool:
    """Whether the section leaves the answer standing. An end must be said by the whole sentence
    too, where a word that only supposes it can stand before the quote."""
    if answer == "ended":
        return w.says(_whole(found, read), w.ENDED)
    if answer == "uses_one":
        stands = w.says(read.sentences, w.CONTROL)
    else:
        stands = not w.speaks(read.sentences)
    return stands and not w.says(read.sentences, w.OVER)


def _counts(box: VieAnswer, quote: str | None, answer: VieAnswer, read: Read) -> bool:
    """Whether a quote in the box of another answer counts against this one. Having none now is no
    word against an end, and control by shares is none against having no structure."""
    if quote is None or (box, answer) == ("has_none", "ended"):
        return False
    if (box, answer) != ("uses_one", "has_none"):
        return True
    found = find_quote(read.held, quote, read.source)
    return not isinstance(found, PassageLocator) or not all(map(w.by_shares, _whole(found, read)))


def check_vie(form: VieForm, held: Searchable, source: Source) -> VieFact:
    """One section's answer. A company that ended one set of contracts and kept another gives two
    quotes, and stays unconfirmed: code cannot tell it from one that ended them all."""
    read = ready(held, source)
    quotes: dict[VieAnswer, str | None] = {
        "uses_one": form.control_quote,
        "ended": form.ended_quote,
        "has_none": form.none_quote,
    }
    if form.answer == "not_stated":
        given = next((quote for quote in quotes.values() if quote is not None), None)
        return silent(given, w.speaks(read.sentences) or w.says(read.sentences, w.OVER))
    own = quotes.pop(form.answer)
    found = find_quote(held, own, source)
    reason: Unproven
    if any(_counts(box, quote, form.answer, read) for box, quote in quotes.items()):
        reason = "parts_disagree"
    elif not isinstance(found, PassageLocator):
        reason = found
    elif not _words_state(form.answer, found, read):
        reason = "words_missing"
    elif not _section_allows(form.answer, found, read):
        reason = "section_disagrees"
    else:
        return Confirmed[VieAnswer](answer=form.answer, citations=(found,))
    return Unconfirmed[VieAnswer](claimed=form.answer, reason=reason)


def check_summary(form: VieForm, held: Searchable, source: Source) -> VieFact:
    """The VIE check, and one rule more: a silence is not believed either when a sentence about this
    company plainly denies the structure."""
    fact = check_vie(form, held, source)
    if isinstance(fact, NotStated) and any(
        w.clean_denial(sentence) and not w.about_others(sentence)
        for sentence in w.sentences_of(held.text)
    ):
        return FactNotRead(reason="not_silent")
    return fact
