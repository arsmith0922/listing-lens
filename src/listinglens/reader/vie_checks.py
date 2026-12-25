from __future__ import annotations

from typing import Final

from listinglens.domain.citation import PassageLocator
from listinglens.domain.reading import Confirmed, Unconfirmed, Unproven, VieAnswer, VieFact
from listinglens.reader import fact_words as w
from listinglens.reader.fact_checks import Read, ready, silent
from listinglens.reader.fact_forms import VieForm
from listinglens.reader.quote_search import Searchable, Source, find_quote, one_space
from listinglens.reader.sentences import sentence_spans

# Whether a model's answer about a VIE structure can be confirmed (D98). The form asks for three
# quotes and a value, and the value is confirmed only when its own quote passes, neither other
# quote is given, and the section does not say the opposite. The section is what catches a present
# tense about contracts that a later sentence ends: any sentence that says they ended refuses
# "uses one", whatever quote it came with.
_RULES: Final[dict[VieAnswer, w.Rule]] = {"uses_one": w.CONTROL, "ended": w.ENDED}


def _cut_from_others(found: PassageLocator, read: Read) -> bool:
    """Whether the quote was cut from a sentence about other companies, whose other words it may
    have left out."""
    text = read.held.text
    return any(
        w.about_others(one_space(text[start:end]))
        for start, end in sentence_spans(text)
        if start < found.char_end and found.char_start < end
    )


def _words_state(answer: VieAnswer, found: PassageLocator, read: Read) -> bool:
    """Whether the quote holds the words of its answer. Having none is words of a structure with a
    negator before them, and the other two are their own words with none."""
    if _cut_from_others(found, read):
        return False
    quote = w.sentences_of(found.anchor_text)
    if answer == "has_none":
        return w.denies(quote, w.STRUCTURE)
    return w.says(quote, _RULES[answer])


def _section_allows(answer: VieAnswer, control: bool, ended: bool) -> bool:
    if answer == "uses_one":
        return control and not ended
    return ended if answer == "ended" else not control and not ended


def check_vie(form: VieForm, held: Searchable, source: Source) -> VieFact:
    """One section's answer. A company that ended one set of contracts and kept another gives two
    quotes, and stays unconfirmed: code cannot tell it from one that ended them all."""
    read = ready(held, source)
    control, ended = w.says(read.sentences, w.CONTROL), w.says(read.sentences, w.ENDED)
    quotes = {
        "uses_one": form.control_quote,
        "ended": form.ended_quote,
        "has_none": form.none_quote,
    }
    if form.answer == "not_stated":
        given = next((quote for quote in quotes.values() if quote is not None), None)
        return silent(given, control or ended)
    own = quotes.pop(form.answer)
    found = find_quote(held, own, source)
    reason: Unproven
    if any(quote is not None for quote in quotes.values()):
        reason = "parts_disagree"
    elif not isinstance(found, PassageLocator):
        reason = found
    elif not _words_state(form.answer, found, read):
        reason = "words_missing"
    elif not _section_allows(form.answer, control, ended):
        reason = "section_disagrees"
    else:
        return Confirmed[VieAnswer](answer=form.answer, citations=(found,))
    return Unconfirmed[VieAnswer](claimed=form.answer, reason=reason)
