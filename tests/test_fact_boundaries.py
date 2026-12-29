"""The boundary of the fact checks, how far a negator reaches, and the time they take (D98). The
words an answer rests on sit in reader/fact_words.py alone. A negator reaches to the end of its
sentence, to a "but" or to the next clause with something of its own to say, and never stops at a
list. Where a denial is weighed, it also ends at a word of owning or permitting and where any other
clause opens, so a sentence that cannot be read is a warning.

The checks take time that grows with the section: a filer chooses every character of it, and a small
model's answer is no friend either. Each hostile text here has 120,000 characters, the most the
reading step sends, and is checked with the longest answers the forms allow. A check that looks at a
text again from each of its places takes many seconds on at least one of them."""

from __future__ import annotations

import time
from collections.abc import Callable
from functools import partial
from pathlib import PurePosixPath

import pytest

from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.reader import fact_words as w
from listinglens.reader.fact_checks import check_auditor, check_underwriting
from listinglens.reader.fact_forms import AuditorForm, NamedUnderwriter, UnderwritingForm, VieForm
from listinglens.reader.quote_search import Source, searchable
from listinglens.reader.quotes import Where
from listinglens.reader.vie_checks import check_vie
from tests.test_issuer_boundaries import _sources
from tests.test_reader_boundaries import settling_phrases, word_literals

SECONDS = 1.0
SIZE = 120_000
WHERE = Where(Cik.parse(1), AccessionNumber.parse("0001234567-26-000002"), "f1.htm")
PACKAGE = ("src", "listinglens", "reader")
WORDS = "fact_words.py"
SEARCH = {r"\S+", r"[^\W\d_]", r"(?![^\W_])", r"(?<![^\W_](?s:.{"}  # word, letter, edges
MODULES = ("fact_checks.py", "fact_forms.py", "quote_search.py", "vie_checks.py")


def test_the_words_an_answer_rests_on_sit_only_in_fact_words() -> None:
    files = {PurePosixPath(rel).name: text for rel, text in _sources(*PACKAGE)}
    named = {name for name in files if name.startswith(("fact", "vie", "quote_"))}
    assert named == {WORDS, *MODULES}
    held = {name: word_literals(files[name]) for name in MODULES}
    assert held == {
        "fact_checks.py": set(),
        "fact_forms.py": set(),
        "quote_search.py": SEARCH,
        "vie_checks.py": set(),
    }
    assert len(word_literals(files[WORDS])) > 10  # the home holds them


def test_the_check_word_for_best_efforts_is_a_pattern_and_no_settling_phrase() -> None:
    files = {PurePosixPath(rel).name: text for rel, text in _sources(*PACKAGE)}
    assert r"\bbest[ -]efforts\b" in word_literals(files[WORDS])  # filings write best-efforts too
    assert settling_phrases(files[WORDS]) == set()


HELD = "contractual arrangements"
ACTS = ["controls", "conducts", "operates", "relies", "receives", "exercises", "consolidates"]
BARE = ["control", "conduct", "operate", "rely", "receive", "exercise", "consolidate"]
VERBS = ["is", "are", "was", "were", "has", "have", "had", "do", "does", "did", "entered"]
PRONOUNS = ["we", "it", "they"]
SUBJECTS = ["the", "our", "its", "this", "these", "such", "Alder"]
CLAUSES = [
    *(f"We do not own it, {who} hold it by {HELD}." for who in PRONOUNS),
    *(f"We do not own it and {who} hold it by {HELD}." for who in PRONOUNS),
    *(f"We do not own it, {word} we hold {HELD}." for word in ["and", "so", "while", "instead"]),
    f"We do not own it, and therefore we hold {HELD}.",
    f"We do not own it; we hold {HELD}.",
    f"We do not own it; instead, we hold {HELD}.",
    *(f"We do not own it, {who} firm has {HELD}." for who in SUBJECTS),
    *(f"We do not own it, the firm {verb} under {HELD}." for verb in (*ACTS, *BARE, *VERBS)),
    f"We do not own it, the firm that runs all its plants has {HELD}.",  # six words apart
    *(f"We do not own it, {some} of our work is under {HELD}." for some in ("all", "most")),
    f"We do not own it, substantially all of our work is under {HELD}.",
    f"We do not own it, Alder Technology Co., Ltd. has {HELD}.",
    f"We do not own it, which we hold by {HELD}.",
    f"We do not own it because we hold it by {HELD}.",
    f"We do not own it because the firm has {HELD}.",
    f"We do not own it and our firm has {HELD}.",
    *(f"Birch, with no plants, {act} by {HELD}." for act in ACTS),
    f"Birch, with no plants, controls it, runs it and holds it by {HELD} or by law.",
    *(f"We do not own it and {act} it by {HELD}." for act in (*ACTS, *BARE)),
    *(f"We do not own it and {word} rely on {HELD}." for word in ("instead", "therefore")),
    *(f"A firm with no operations of {whose} own has {HELD}." for whose in ("its", "our", "their")),
    f"A firm with no operation of its own has {HELD}.",
    f"A firm with no material business operations of its own has {HELD}.",
]
LISTS = [
    f"We have no subsidiary in Beijing, China or any {HELD}.",
    f"We do not, in the PRC, the Cayman Islands or elsewhere, have {HELD}.",
    f"Neither the Company, its subsidiaries or its officers has {HELD}.",
    f"Neither the Company, its subsidiaries nor its officers has {HELD}.",
    f"None of the Company, its subsidiaries and its officers has {HELD}.",
    f"We do not have, in the PRC, Hong Kong, a firm that has {HELD}.",
    f"We do not control, run, hold, lead, staff or manage a firm by {HELD}.",
    *(f"No owner of Alder, {end} has {HELD}." for end in ("Ltd.", "Inc.", "LLC", "LLP", "Limited")),
    *(f"No owner of Alder, {end} has {HELD}." for end in ("Co.", "Corp.")),
    f"We do not use one, and we own it all rather than hold {HELD}.",
    f"We do not use one, and we own it all instead of holding {HELD}.",
    f"We do not say that we and our owners have {HELD}.",
    f"We have no operations, subsidiaries or {HELD}.",
    f"We have no operations run through {HELD}.",
    f"We do not run it because of any {HELD}.",
    f"We have not entered into, and do not intend to enter into, {HELD}.",
]
ITS_OWN = ("the", "our", "its", "each", "such", "these", "our only")
OWNED = [  # neither one nor the other, since the owning may be all that is denied
    f"We do not own, control, run, hold, lead, staff or manage a firm by {HELD}.",
    f"We do not own it, the firm that runs all of its plants has {HELD}.",  # seven words apart
    f"None of our officers owns, controls or operates a firm by {HELD}.",
    f"None of our officers owns, controls, or operates a firm by {HELD}.",
    f"None of our officers owns, controls, runs, holds, leads or manages a firm by {HELD}.",
    f"We do not own and control firms through {HELD}.",
    f"We do not own shares in and control any firm through {HELD}.",
    *(f"No firm {word} it in a group under {HELD}." for word in ("own", "owns", "owned", "owning")),
    *(f"No {word} of it is held under {HELD}." for word in ("ownership", "equity")),
    *(f"No {word} of it is held under {HELD}." for word in ("share", "shares")),
    *(f"No {word} in it is held under {HELD}." for word in ("interest", "interests")),
    *(f"It is not {word} to run under {HELD}." for word in ("allowed", "permitted")),
    *(f"No law {word} a firm to run under {HELD}." for word in ("permit", "permits", "permitting")),
    f"It is not directly run under {HELD}.",
    f"The transfer is not complete; as a result it depends on {HELD}.",
    *(f"No firm {word} runs it is under {HELD}." for word in ("which", "who", "whose staff")),
    f"No firm is there, where all is run by {HELD}.",
    f"We cannot tell whether {HELD} would hold.",
    f"They run a VIE and have no {HELD}.",  # one name reached and one not
    *(f"They have no deal with {word} variable interest entity." for word in ITS_OWN),
]


@pytest.mark.parametrize("words", CLAUSES)
def test_a_negator_ends_where_the_next_clause_starts(words: str) -> None:
    assert w.says((words,), w.CONTROL) and not w.clean_denial(words)


@pytest.mark.parametrize("words", LISTS)
def test_a_negator_reaches_over_a_list_and_over_an_act_denied_with_it(words: str) -> None:
    assert w.clean_denial(words) and not w.says((words,), w.CONTROL)


@pytest.mark.parametrize("words", OWNED)
def test_a_denial_of_owning_or_in_another_clause_is_a_warning(words: str) -> None:
    assert not w.clean_denial(words) and not w.says((words,), w.CONTROL) and w.speaks((words,))


def _filled(piece: str) -> str:
    return (piece * (SIZE // len(piece) + 1))[:SIZE]


NEAR = "a " * 58 + "b"  # a name of 117 characters, which the next texts almost hold at every place


def _ending(piece: str, end: str) -> str:
    return _filled(piece)[: SIZE - len(end)] + end


HOSTILE = {
    "a name almost there at every word": _ending("a ", f" {NEAR}"),
    "a name almost there on every line": _ending("a\n", f"\n{NEAR}"),
    "a contract in every word": _filled("contractual arrangements "),
    "a control word that never ends": _filled("control and a b c d e f "),
    "a negator before every match": _filled("no contractual arrangements "),
    "a negator before every promise": _filled("no firm commitment "),
    "a purchase of all, never of any": _filled("purchase all if a b "),
    "an if any before every purchase": _filled("if any all purchase "),
    "a table of the same name": _filled("Alder A\n"),
    "a name that starts everywhere": _filled("Alder "),
    "a sentence at every word": _filled("Alder acts. As representative. "),
    "a bracket that never closes": _filled("variable interest entity (a "),
    "one word": "a" * SIZE,
    "commas and capitals": _filled(", Alder Birch Cedar"),
    "a clause that never gets its verb": _filled("no, and, so, Alder a b c d e f g "),
    "one conjunction after another": ", " + _filled("and so ")[2:],
    "no over and over": _filled("no "),
    "a clause at every word": _filled("no, because the A, Co. a, Co. a, Co. "),
    "a denial that never stops": _filled("no VIE or "),
    "an owner at every word": _filled("no own VIE; which "),
    "a structure and no VIE itself": _filled('VIE") structure our own old '),
    "an end at every word": _filled("we terminated VIE Agreements "),
    "a supposed end at every word": _filled("if we terminated VIE Agreements "),
    "a former firm that is no VIE": _filled("former prior a previous "),
    "control over a management without end": _filled("control over the management and a b c d "),
    "a share of a promise at every word": _filled("severally and not jointly and not "),
    "control by shares over and over": _filled("we control all through equity ownership "),
}


@pytest.mark.parametrize("page", HOSTILE)
def test_each_check_takes_time_in_proportion_to_the_section(page: str) -> None:
    text = HOSTILE[page]
    assert len(text) == SIZE
    quote = text[:300].rsplit(" ", 1)[0].strip()  # the longest quote that stands there
    names = ("Alder " * 19 + "A", "Alder " * 20, "a" * 119, text[:110].strip())
    if text.endswith(NEAR):
        names = (NEAR,) * 4
    entries = tuple(NamedUnderwriter(quote=quote, name=names[n % 4].strip()) for n in range(40))
    source = Source(WHERE, "Section", (0, SIZE))
    parts = {"uses_one": "control_quote", "ended": "ended_quote", "has_none": "none_quote"}
    auditor = AuditorForm(
        auditor_quote=quote, auditor=names[3], location_quote=quote, location=names[3]
    )
    unnamed = AuditorForm(auditor_quote=None, auditor=None, location_quote=None, location=None)
    nobody = UnderwritingForm(underwriters=(), commitment_quote=None, commitment="not_stated")
    checks: list[Callable[[], object]] = [  # the two silences read the section as one line
        partial(check_auditor, auditor, searchable(text), source),
        partial(check_auditor, unnamed, searchable(text), source),
        partial(check_underwriting, nobody, searchable(text), source),
    ]
    for commitment in ("firm_commitment", "best_efforts"):
        form = UnderwritingForm.model_validate(
            {"underwriters": entries, "commitment_quote": quote, "commitment": commitment}
        )
        checks.append(partial(check_underwriting, form, searchable(text), source))
    for answer in parts:
        quotes = {part: quote if parts[answer] == part else None for part in parts.values()}
        vie = VieForm.model_validate({**quotes, "answer": answer})
        checks.append(partial(check_vie, vie, searchable(text), source))
    both = {**dict.fromkeys(parts.values()), "control_quote": quote, "none_quote": quote}
    vie = VieForm.model_validate({**both, "answer": "has_none"})  # weighs the control box as well
    checks.append(partial(check_vie, vie, searchable(text), source))
    silence = {**dict.fromkeys(parts.values()), "answer": "not_stated"}  # weighs every sentence
    vie = VieForm.model_validate(silence)
    checks.append(partial(check_vie, vie, searchable(text), source))
    for check in checks:
        start = time.perf_counter()
        check()
        assert time.perf_counter() - start < SECONDS
