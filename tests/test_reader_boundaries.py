"""The boundary of reader/ (D53, D81). It is pure: it imports the standard library, pydantic,
listinglens.core, listinglens.domain and itself, never an XML parser or a network module (its one
parser is html.parser), reads no clock, randomness or environment, and prints nothing. It holds
none of the route layer's form literals, and none of the flags layer's forms or the 6-K notice
search's phrases (D84), which reach the notice reader as an argument. The notice reading's words
sit in reader/notice_words.py alone: its two other modules hold no word literal. The settling
reading's words (D86) sit in reader/settling_words.py alone, and no module holds a settling phrase,
which reaches the settling reader as an argument too. The passage anchors and margins (D87) sit in
reader/passage_words.py alone, with the bytes of the alternate-page mark (D97), and reader/ holds
none of the D87 searches' phrases. The titles a prospectus's contents are read by (D97) sit in
reader/section_words.py alone, and only the read step and the reading step call its sections.
Outside reader/ only the route steps (D81, moved out of the tool service by D96), the 6-K notice
step (D84), the settle step (D86), the warnings step (D87), the read step (D97) and the reading step
(D98) import it, each matched on its exact path parts with sibling self-tests."""

from __future__ import annotations

import ast
import re
import sys
from pathlib import PurePosixPath

from listinglens.flags.forms import AUDITOR_PHRASES, GOING_CONCERN_PHRASES, NOTICE_PHRASES
from listinglens.routes.phrases import PHRASES
from tests.settling_oracles import DROPPED, TABLE
from tests.test_issuer_boundaries import _imported, _sources
from tests.test_memo_boundaries import find_clock_use
from tests.test_routes_boundaries import route_literals
from tests.test_server_boundaries import find_environment_reads
from tests.test_tools_boundaries import find_print_calls

ALLOWED = ("pydantic", "listinglens.core", "listinglens.domain", "listinglens.reader")
BANNED_STDLIB = ("xml", "socket", "urllib", "http", "ssl")  # html.parser alone reads markup
PACKAGE = ("src", "listinglens", "reader")
IMPORTERS = (
    ("src", "listinglens", "tools", "route_steps.py"),
    ("src", "listinglens", "tools", "notices_step.py"),
    ("src", "listinglens", "tools", "settle_step.py"),
    ("src", "listinglens", "tools", "warnings_step.py"),  # D87
    ("src", "listinglens", "tools", "statement_step.py"),  # D97
    ("src", "listinglens", "tools", "reading_step.py"),  # D98
)
READ_STEP, READING_STEP = ("/".join(parts) for parts in IMPORTERS[-2:])
WORDS_FILE = (*PACKAGE, "notice_words.py")
NOTICE_MODULES = ((*PACKAGE, "notices.py"), (*PACKAGE, "sentences.py"))
SETTLING_WORDS = (*PACKAGE, "settling_words.py")
SETTLING_MODULE = (*PACKAGE, "settling.py")
SETTLING = {phrase.phrase for phrase in (*TABLE, *DROPPED)} | {  # tried for D86, and D78's
    phrase.phrase for phrases in PHRASES.values() for phrase in phrases
}
NAME = re.compile(r"[a-z0-9_-]+")  # an outcome, a reason or a codec: never a word of the reading
SEARCH = frozenset(  # the searches' phrases and forms (D84, D87), never the reader's
    {*NOTICE_PHRASES, *AUDITOR_PHRASES, *GOING_CONCERN_PHRASES, "6-K", "EX-99", "EX-16"}
)
PASSAGE_WORDS = (*PACKAGE, "passage_words.py")
PASSAGE_MODULES = ((*PACKAGE, "passages.py"), (*PACKAGE, "passage_text.py"))
SECTION_WORDS = (*PACKAGE, "section_words.py")
SECTION_MODULES = ((*PACKAGE, "contents.py"), (*PACKAGE, "sections.py"))
STATEMENT = "listinglens.domain.statement"
SECTIONS = {f"listinglens.reader.{name}" for name in ("contents", "section_words", "sections")}


def find_unapproved_imports(text: str) -> set[str]:
    def allowed(name: str) -> bool:
        if any(name == ok or name.startswith(f"{ok}.") for ok in ALLOWED):
            return True
        top = name.split(".")[0]
        return (
            not name.startswith("listinglens")
            and top in sys.stdlib_module_names
            and (top not in BANNED_STDLIB)
        )

    return {name for name in _imported(text) if not allowed(name)}


def may_import_reader(rel: str) -> bool:
    return PurePosixPath(rel).parts in IMPORTERS


def imports_reader(text: str) -> bool:
    return any(
        n == "listinglens.reader" or n.startswith("listinglens.reader.") for n in _imported(text)
    )


def test_reader_imports_only_what_the_boundary_allows() -> None:
    offenders = {rel: find_unapproved_imports(text) for rel, text in _sources(*PACKAGE)}
    assert {rel: names for rel, names in offenders.items() if names} == {}
    assert find_unapproved_imports(
        "import xml.etree.ElementTree\nfrom urllib import request\nimport socket\n"
        "from listinglens.ingestion import endpoints\nimport httpx\nfrom http import client\n"
    ) == {"xml.etree.ElementTree", "urllib", "socket", "listinglens.ingestion", "httpx", "http"}
    allowed = "from html.parser import HTMLParser\nimport re\nfrom listinglens.domain import x\n"
    assert find_unapproved_imports(allowed) == set()


def test_reader_reads_no_clock_no_randomness_no_environment_and_prints_nothing() -> None:
    files = _sources(*PACKAGE)
    assert {rel: find_clock_use(text) for rel, text in files if find_clock_use(text)} == {}
    assert {
        rel: find_environment_reads(text) for rel, text in files if find_environment_reads(text)
    } == {}
    assert {rel: find_print_calls(text) for rel, text in files if find_print_calls(text)} == {}


def test_reader_holds_none_of_the_route_layer_s_form_literals() -> None:
    held = {rel: route_literals(text) for rel, text in _sources(*PACKAGE)}
    assert {rel: forms for rel, forms in held.items() if forms} == {}


def word_literals(text: str) -> set[str]:
    """Every string constant with a letter in it that is neither a docstring nor a lower-case
    name: a word, a phrase or a pattern the notice reading would read by."""
    tree = ast.parse(text)
    bodies = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
    docs = {
        id(node.body[0].value)
        for node in ast.walk(tree)
        if isinstance(node, bodies) and node.body and isinstance(node.body[0], ast.Expr)
    }
    return {
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and id(node) not in docs
        and any(ch.isalpha() for ch in node.value)
        and not NAME.fullmatch(node.value)
    }


def search_literals(text: str) -> set[str]:
    found = {n.value for n in ast.walk(ast.parse(text)) if isinstance(n, ast.Constant)}
    return {value for value in found if isinstance(value, str) and value in SEARCH}


def is_notice_module(rel: str) -> bool:
    return PurePosixPath(rel).parts in NOTICE_MODULES


def test_the_notice_reading_s_words_sit_only_in_notice_words() -> None:
    files = dict(_sources(*PACKAGE))
    named = {rel for rel in files if PurePosixPath(rel).name.startswith(("notice", "sentence"))}
    assert named == {"/".join(WORDS_FILE), *("/".join(parts) for parts in NOTICE_MODULES)}
    held = {rel: word_literals(text) for rel, text in files.items() if is_notice_module(rel)}
    assert len(held) == 2 and {rel: words for rel, words in held.items() if words} == {}
    assert len(word_literals(files["/".join(WORDS_FILE)])) > 10  # the home holds them
    sample = 'X = "not in compliance"\nY = re.compile(r"\\bmay\\b")\nZ = ("deficiency", "|")\n'
    assert word_literals(sample) == {"not in compliance", r"\bmay\b"}
    assert word_literals('"""A docstring."""\ndef f() -> None:\n    """Also one."""\n') == set()
    for sibling in (
        "src/listinglens/reader/notice_words.py",
        "src/listinglens/reader/notices2.py",
        "src/listinglens/reader/sub/notices.py",
        "src/listinglens/flags/notices.py",
    ):
        assert not is_notice_module(sibling), sibling


def test_reader_holds_no_search_phrase_and_neither_form_the_search_reads() -> None:
    found = {rel: search_literals(text) for rel, text in _sources(*PACKAGE)}
    assert {rel: literals for rel, literals in found.items() if literals} == {}
    sample = 'X = ("6-K", "minimum bid price", "EX-99", "deficiency", "Hearings Panel")\n'
    assert search_literals(sample) == {"6-K", "minimum bid price", "EX-99", "Hearings Panel"}
    assert search_literals('Y = ("going concern", "EX-16", "doubt")\n') == {
        "going concern",
        "EX-16",
    }
    assert len(SEARCH) == 36


def byte_words(text: str) -> set[bytes]:
    """Every bytes constant with a letter in it: an anchor the passage reading would search by."""
    found = {n.value for n in ast.walk(ast.parse(text)) if isinstance(n, ast.Constant)}
    return {v for v in found if isinstance(v, bytes) and any(chr(c).isalpha() for c in v)}


def test_the_passage_anchors_sit_only_in_passage_words() -> None:
    files = dict(_sources(*PACKAGE))
    named = {rel for rel in files if PurePosixPath(rel).name.startswith("passage")}
    assert named == {"/".join(PASSAGE_WORDS), *("/".join(m) for m in PASSAGE_MODULES)}
    for module in (files["/".join(m)] for m in PASSAGE_MODULES):
        assert word_literals(module) == set() and byte_words(module) == set()
    held = {rel: byte_words(text) for rel, text in files.items() if byte_words(text)}
    assert set(held) == {"/".join(PASSAGE_WORDS)}
    assert held["/".join(PASSAGE_WORDS)] >= {b"substantial", b"doubt", b"presents?", b"fairly"}
    assert held["/".join(PASSAGE_WORDS)] >= {rb"\[alternat(?:e|ive)", b"page"}  # D97
    assert byte_words('X = (b"auditor", b">", b" ")\n') == {b"auditor"}


def test_the_titles_of_the_sections_sit_only_in_section_words() -> None:
    files = dict(_sources(*PACKAGE))
    named = {rel for rel in files if PurePosixPath(rel).name.startswith(("section", "content"))}
    assert named == {"/".join(SECTION_WORDS), *("/".join(m) for m in SECTION_MODULES)}
    for module in (files["/".join(m)] for m in SECTION_MODULES):
        assert word_literals(module) == set() and byte_words(module) == set()
    home = word_literals(files["/".join(SECTION_WORDS)])
    assert home >= {"Cover", "table of contents", "risk factors", "the offering"}
    assert word_literals('X = "experts"\nY = "the offering"\n') == {"the offering"}


def imports_the_sections(text: str) -> bool:
    """Whether the source imports the sections or their models, by module or from a package."""
    names = _imported(text)
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.ImportFrom):
            names |= {f"{node.module}.{alias.name}" for alias in node.names}
    return bool(names & {STATEMENT, *SECTIONS})


def test_only_the_read_step_and_the_reading_step_call_the_sections() -> None:
    own = {"/".join(parts) for parts in (SECTION_WORDS, *SECTION_MODULES)}
    importers = {rel for rel, text in _sources("src") if imports_the_sections(text)}
    assert importers == {
        *own,
        READ_STEP,
        READING_STEP,
    }  # each of the three imports another, or the models
    for text in (
        "from listinglens.reader.sections import read_sections\n",
        "from listinglens.reader import contents\n",
        "from listinglens.domain import filing, statement\n",
        "import listinglens.reader.section_words as w\n",
    ):
        assert imports_the_sections(text), text
    assert not imports_the_sections("from listinglens.reader import sentences, passages\n")


def settling_phrases(text: str) -> set[str]:
    """The settling phrases the source holds, whole or inside a longer string constant."""
    found = {n.value for n in ast.walk(ast.parse(text)) if isinstance(n, ast.Constant)}
    strings = [value.casefold() for value in found if isinstance(value, str)]
    return {phrase for phrase in SETTLING if any(phrase in value for value in strings)}


def test_the_settling_reading_s_words_sit_only_in_settling_words() -> None:
    files = dict(_sources(*PACKAGE))
    named = {rel for rel in files if PurePosixPath(rel).name.startswith("settling")}
    assert named == {"/".join(SETTLING_WORDS), "/".join(SETTLING_MODULE)}
    # What is left in the reader is the phrase's word edges, never a word it reads by.
    assert word_literals(files["/".join(SETTLING_MODULE)]) == {r"(?<!\w)", r"(?!\w)"}
    assert word_literals(files["/".join(SETTLING_WORDS)]) >= {"other than", "Settling phrase"}


def test_reader_holds_no_settling_phrase() -> None:
    # reader/fact_words.py holds a pattern that also matches the settling phrase "best efforts"
    # (D98). It takes a hyphen too, since filings write best-efforts as well, and it checks what an
    # underwriter promised and settles no route, so this guard does not find it and need not.
    held = {rel: settling_phrases(text) for rel, text in _sources(*PACKAGE)}
    assert {rel: phrases for rel, phrases in held.items() if phrases} == {}
    assert len(SETTLING) == 15
    sample = 'X = re.compile("On a Firm Commitment Basis")\nY = ("trust account", "underwriter")\n'
    assert settling_phrases(sample) == {"firm commitment basis", "trust account"}


def test_only_the_route_steps_and_the_five_steps_import_the_reader() -> None:
    outside = [
        (rel, text)
        for rel, text in _sources("src")
        if PurePosixPath(rel).parts[: len(PACKAGE)] != PACKAGE
    ]
    importers = {rel for rel, text in outside if imports_reader(text)}
    assert importers == {  # D81's importer (moved by D96), D84's, D86's, D87's, D97's and D98's
        "src/listinglens/tools/route_steps.py",
        "src/listinglens/tools/notices_step.py",
        "src/listinglens/tools/settle_step.py",
        "src/listinglens/tools/warnings_step.py",
        READ_STEP,
        READING_STEP,
    }
    assert all(may_import_reader(rel) for rel in importers)
    assert all(may_import_reader("/".join(parts)) for parts in IMPORTERS)
    for sibling in (
        "src/listinglens/tools/service2.py",
        "src/listinglens/tools/notices_step2.py",
        "src/listinglens/tools/settle_step2.py",
        "src/listinglens/tools/statement_step2.py",
        "src/listinglens/tools/sub/statement_step.py",
        "src/listinglens/tools/reading_step2.py",
        "src/listinglens/tools/reading_prompt.py",
        "src/listinglens/tools/project_settle.py",
        "src/listinglens/tools/project_notices.py",
        "src/listinglens/tools/sub/notices_step.py",
        "src/listinglens/tools/warnings_step2.py",
        "src/listinglens/tools/sub/warnings_step.py",
        "src/listinglens/tools/project_warnings.py",
        "src/listinglens/tools/project_route.py",
        "src/listinglens/routes/classify.py",
        "src/listinglens/tools/sub/service.py",
        "src/listinglens/memo/service.py",
    ):
        assert not may_import_reader(sibling), sibling
    assert imports_reader("from listinglens.reader.form25 import read_form25\n")
    assert imports_reader("import listinglens.reader\n")
    assert not imports_reader("from listinglens.readers import x\nimport listinglens.read\n")
