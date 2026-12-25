from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Iterator, Sequence
from typing import Final, NamedTuple

from listinglens.reader.quote_search import one_space
from listinglens.reader.sentences import sentence_spans

# The words a model's answer must rest on (D98), reading rules version 1, and the one file in
# reader/ that holds them. Each entry stands in a recorded prospectus, which its line names, and the
# other numbers, tenses and hyphens of the same words are taken with it. A rule is read in one
# sentence at a time, with one space between words and case ignored. The words count only when no
# negator reaches them. A sentence about other companies says nothing of this one, so it never
# counts for the VIE rules. A denial has a stricter rule of its own, below.
READING_RULES: Final = "1"
ANY_CASE: Final = re.IGNORECASE

# How far a negator reaches: to the end of its sentence, to a "but", or to the next clause that says
# something of its own. Such a clause opens in one of these ways:
# - a comma, a semicolon or "because", then we, it or they
# - the same, then another subject and its verb, at most six words apart with no "and" or "or" among
#   them, so "in Beijing, China or" and "none of the Company, its subsidiaries and its officers has"
#   do not. A comma before "Ltd." or its like is part of a name
# - a comma, then the act of a subject that stands before it, as in "Example, a holding company with
#   no material operations, conducts", unless it stands in a list that ends in "or", as in "none of
#   our officers owns, controls, manages or operates"
# - "and", then we, it or they, or our something and its verb, or an act. "own and control" is one
#   act and denied as one, and so is an act with "any" behind it
# A holding company says that it has no operations of its own before it speaks of its structure, and
# that denies nothing here.
_ACTS: Final = r"(?:controls|conducts|operates|relies|receives|exercises|consolidates)\b"
_ACT: Final = rf"(?:{_ACTS}|(?:control|conduct|operate|rely|receive|exercise|consolidate)\b)"
_VERB: Final = rf"(?:{_ACT}|(?:is|are|was|were|has|have|had|do|does|did|entered)\b)"
_END: Final = r"(?-i:(?:Ltd|Inc|LLC|LLP|Limited|Co|Corp)\b)"
_NAME: Final = rf"(?!{_END})(?-i:[A-Z])[^\s,;]*"
_WORDS: Final = rf"(?:(?: |, (?={_END}))(?!(?:and|or)\b)[^\s,;]+){{0,6}}?"
_FIRST: Final = r"(?:the|our|its|this|these|such|all|most|substantially)\b"
_CLAUSE: Final = rf"(?:(?:we|it|they)\b|(?=(?:{_FIRST}|{_NAME}){_WORDS} {_VERB}))"
_LISTED: Final = r"(?:, \w+){0,3},? or\b"
_NEXT: Final = (
    rf"[,;] (?:(?:and|so|while|instead|therefore|which) )*(?:{_CLAUSE}|{_ACTS}(?!{_LISTED}))"
    rf"|\bbecause {_CLAUSE}"
    rf"|\band (?:(?:we|it|they)\b|(?<!\bwe and )(?=our\b{_WORDS} {_VERB})"
    rf"|(?<!\bown and )(?:(?:instead|therefore) )?{_ACT}(?! any\b))"
)
_NO_OPERATIONS: Final = r"(?! (?:\w+ ){0,2}operations? of (?:its|our|their) own\b)"
_NEGATOR: Final = (
    rf"\b(?:no{_NO_OPERATIONS}|not|nor|never|neither|without|cannot|none)\b"
    r"|\b(?:rather than|instead of)\b"
)
_TURN: Final = re.compile(rf"(\bbut\b|{_NEXT})|{_NEGATOR}", ANY_CASE)
# What also ends a reach where a denial is weighed. A word of owning or permitting, because then it
# is the owning or the permitting that is denied, and any opening of another clause. These words
# confirm nothing. They only keep a sentence from being read as a denial, so no document is named.
_OWNING: Final = (
    r"\b(?:own(?:s|ed|ing|ership)?|equity|shares?|interests? in|allowed|permit(?:s|ted|ting)?"
    r"|directly)\b"
)
_OPENING: Final = r";|\b(?:which|where|whose|who|whether)\b"
_DENIAL: Final = re.compile(rf"(\bbut\b|{_OWNING}|{_OPENING}|{_NEXT})|{_NEGATOR}", ANY_CASE)
_OTHERS: Final = re.compile(
    r"\bcompanies (?:listed|based)\b"  # Guitar Group, Hacker Interstellar, Xiao-I past its cover
    r"|\bcompanies with contractual arrangements\b"  # Xiao-I, of the regulator's filing notice
    r"|-based companies\b",  # Xiao-I, DDC, Fitness Fanatics and three more
    ANY_CASE,
)

_FIRM: Final = re.compile(r"\bfirm[ -]commitment\b", ANY_CASE)  # Xiao-I, Jingrui, Lafayette
# To buy, then all, then if any, in that order: all ten firm companies
_BUY: Final = re.compile(r"\b(?:purchase|take)\b", ANY_CASE)
_ALL: Final = re.compile(r"\ball\b", ANY_CASE)
_IF_ANY: Final = re.compile(r"\bif\b(?: \w+){0,2} any\b", ANY_CASE)
_BEST: Final = re.compile(r"\bbest[ -]efforts\b", ANY_CASE)  # AGM Group
_AUDITED: Final = re.compile(
    r"\baudited by\b"  # Xiao-I, CNFinance, Fitness Fanatics, Lafayette, Luckin
    r"|\bindependent registered public accounting firm\b",  # all
    ANY_CASE,
)
_ADDRESS: Final = re.compile(r"\b(?:offices?|address)\b", ANY_CASE)  # all but Xiao-I and Lafayette
_ROLE: Final = re.compile(
    r"\brepresentatives? (?:of|for)\b"  # all but AGM Group and Luckin
    r"|\bas (?:the )?representatives?\b"  # ATA, Xiao-I, DDC, Luckin and four more
    r"|\bunderwriting agreement with\b"  # AGM Group, CNFinance, Lafayette and three more
    r"|\bunderwriter for\b"  # Xiao-I and Fitness Fanatics
    r"|\bco-managers?\b"  # Xiao-I
    r"|\bbook-?runn(?:er|ing)\b",  # ATA, Xiao-I and four more
    ANY_CASE,
)
_SHORT: Final = r"(?: \([^()]{1,20}\))?"  # a short name in brackets
_ENTITY: Final = r"\bvariable interest entit(?:y|ies)\b"
_CONTRACTS: Final = r"\bcontractual arrangements?\b|\bVIE Agreements?\b"
_CONTRACT: Final = re.compile(_CONTRACTS, ANY_CASE)
_CONTROL: Final = re.compile(
    rf"{_CONTRACTS}"  # ATA, Xiao-I, DDC, Jingrui, Luckin, and VIE Agreement in Xiao-I and Jingrui
    # Xiao-I, DDC, Jingrui, but not the name of the structure, with or without a short name in it
    rf"|{_ENTITY}(?!{_SHORT} structures?\b)"
    r"|\bprimary beneficiary\b"  # ATA, Xiao-I, DDC, Jingrui, Luckin
    # DDC, Jingrui and Luckin: control the VIEs, control over our VIE, control and receive the ...
    r"|\bcontrol(?:s|led)? (?:over )?(?:and [\w ]{0,40})?(?:the |our )?VIEs?\b",
    ANY_CASE,
)
_ENDED: Final = re.compile(r"\b(?:was|were|been) terminated\b", ANY_CASE)  # DDC
# Fitness Fanatics, Guitar Group, Hacker Interstellar. The first group holds the words that make it
# one the company has, with one word between as well, as in Luckin's "our consolidated VIE"
_STRUCTURE: Final = re.compile(
    r"(\b(?:the|our|its|each|such|these) (?:[\w-]+ )?)?"
    rf"(?:\bVIEs?\b|{_ENTITY}|\bcontractual arrangements?\b)",
    ANY_CASE,
)
# A VIE itself and not the structure in general, as in Luckin's "through our PRC subsidiaries and
# consolidated VIE". A structure named behind it, with up to three marks before the space, makes it
# general, unless it is ours. These words confirm nothing. They only make a sentence a warning.
_ITSELF: Final = re.compile(
    r"\bVIEs?\b(?![^\w\s]{0,3} structures?\b)"
    rf"|\bour (?:[\w-]+ )?(?:\bVIEs?\b|{_ENTITY})",
    ANY_CASE,
)


class Rule(NamedTuple):
    """One thing a sentence can say: the places where it does, in order, and whether a sentence
    about other companies can say it."""

    places: Callable[[str], Iterator[int]]
    of_others: bool = True


def _each(pattern: re.Pattern[str]) -> Callable[[str], Iterator[int]]:
    return lambda sentence: (found.start() for found in pattern.finditer(sentence))


def _last(pattern: re.Pattern[str], sentence: str, before: int) -> int:
    """Where the pattern last starts before a place, or 0, before which nothing can stand."""
    return max((m.start() for m in pattern.finditer(sentence) if m.start() < before), default=0)


def _firm(sentence: str) -> Iterator[int]:
    """The name of a firm commitment, or to buy, then all, then if any, in that order. The last
    "if any" and the last "all" before it leave the most room for the word that comes first."""
    if_any = _last(_IF_ANY, sentence, len(sentence))
    every = _last(_ALL, sentence, if_any)
    buys = (m.start() for m in _BUY.finditer(sentence) if m.start() < every)
    return iter(sorted([*_each(_FIRM)(sentence), *buys]))


def _terminated(sentence: str) -> Iterator[int]:
    """Such contracts were terminated, both said in one sentence."""
    return _each(_ENDED)(sentence) if _CONTRACT.search(sentence) else iter(())


def audited_by(name: str) -> Rule:
    """The name of a firm tied to the words that make it the auditor: directly after "audited by" or
    "report of", or directly before "independent registered public accounting firm"."""
    firm = re.escape(name)
    before = r"(?i:\baudited by|\breports? of)"
    after = r"(?i:(?: an| as)? independent registered public accounting firm)\b"
    return Rule(_each(re.compile(rf"{before} {firm}(?![^\W_])|(?<![^\W_]){firm}{_SHORT},?{after}")))


FIRM: Final = Rule(_firm)
BEST: Final = Rule(_each(_BEST))
AUDITED: Final = Rule(_each(_AUDITED))
ADDRESS: Final = Rule(_each(_ADDRESS))
ROLE: Final = Rule(_each(_ROLE))
CONTROL: Final = Rule(_each(_CONTROL), of_others=False)
ENDED: Final = Rule(_terminated, of_others=False)


def sentences_of(text: str) -> tuple[str, ...]:
    """Each sentence of the text, with one space between its words."""
    return tuple(one_space(text[start:end]) for start, end in sentence_spans(text))


def _reached(
    sentence: str, places: Iterable[int], turns: re.Pattern[str] = _TURN
) -> Iterator[bool]:
    """For each place, in order, whether a negator reaches it: whether the last negator or end of a
    reach before it is a negator."""
    held = tuple(places)
    if not held:
        return  # so a sentence that says nothing of the rule costs no search for negators
    found = turns.finditer(sentence)
    turn = next(found, None)
    negated = False
    for place in held:
        while turn is not None and turn.start() < place:
            negated = turn.group(1) is None
            turn = next(found, None)
        yield negated


def about_others(sentence: str) -> bool:
    """Whether the sentence speaks of companies in general and not of this one."""
    return _OTHERS.search(sentence) is not None


def says(sentences: Sequence[str], rule: Rule) -> bool:
    """Whether any one sentence says the rule plainly, where no negator reaches it."""
    return any(
        False in _reached(sentence, rule.places(sentence))
        for sentence in sentences
        if rule.of_others or not about_others(sentence)
    )


def clean_denial(sentence: str) -> bool:
    """Whether the sentence denies the structure and nothing else. It names it, never as the
    company's own, and a negator reaches every name and every word of control in it, with no word of
    owning or permitting and no other clause between."""
    names = tuple(_STRUCTURE.finditer(sentence))
    if not names or any(name.group(1) is not None for name in names):
        return False
    places = sorted([*(name.start() for name in names), *CONTROL.places(sentence)])
    return all(_reached(sentence, places, _DENIAL))


def speaks(sentences: Sequence[str]) -> bool:
    """Whether any one sentence may say that the company has the structure: it holds words of
    control or names a VIE itself, is not about other companies and is no clean denial. So a
    sentence that these rules cannot read is a warning and not a silence."""
    return any(
        not clean_denial(sentence)
        for sentence in sentences
        if (holds((sentence,), CONTROL) or _ITSELF.search(sentence)) and not about_others(sentence)
    )


def holds(sentences: Sequence[str], rule: Rule) -> bool:
    """Whether the rule's words stand in any sentence at all, negated or not."""
    return any(True for sentence in sentences for _ in rule.places(sentence))


# What a name may hold when it stands nowhere in the section, so that its text is the model's own:
# letters, digits, spaces and a few marks, and never a line end, a colon, a bracket of markup or a
# quotation mark, so no link and no markup can pass.
OWN_NAME: Final = re.compile("[^\\W_][\\w .,&'\u2019()/+-]*")
