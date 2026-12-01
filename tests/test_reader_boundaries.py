"""The boundary of reader/ (D53, D81). It is pure: it imports the standard library, pydantic,
listinglens.core, listinglens.domain and itself, never an XML parser or a network module (its one
parser is html.parser), reads no clock, randomness or environment, and prints nothing. It holds
none of the route layer's form literals. Outside reader/ only the tool service imports it (D81),
matched on its exact path parts with sibling self-tests."""

from __future__ import annotations

import sys
from pathlib import PurePosixPath

from tests.test_issuer_boundaries import _imported, _sources
from tests.test_memo_boundaries import find_clock_use
from tests.test_routes_boundaries import route_literals
from tests.test_server_boundaries import find_environment_reads
from tests.test_tools_boundaries import find_print_calls

ALLOWED = ("pydantic", "listinglens.core", "listinglens.domain", "listinglens.reader")
BANNED_STDLIB = ("xml", "socket", "urllib", "http", "ssl")  # html.parser alone reads markup
PACKAGE = ("src", "listinglens", "reader")
IMPORTERS = (("src", "listinglens", "tools", "service.py"),)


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


def test_only_the_tool_service_imports_the_reader() -> None:
    outside = [
        (rel, text)
        for rel, text in _sources("src")
        if PurePosixPath(rel).parts[: len(PACKAGE)] != PACKAGE
    ]
    importers = {rel for rel, text in outside if imports_reader(text)}
    assert importers == {"src/listinglens/tools/service.py"}  # exactly D81's one importer
    assert all(may_import_reader(rel) for rel in importers)
    assert all(may_import_reader("/".join(parts)) for parts in IMPORTERS)
    for sibling in (
        "src/listinglens/tools/service2.py",
        "src/listinglens/tools/project_route.py",
        "src/listinglens/routes/classify.py",
        "src/listinglens/tools/sub/service.py",
        "src/listinglens/memo/service.py",
    ):
        assert not may_import_reader(sibling), sibling
    assert imports_reader("from listinglens.reader.form25 import read_form25\n")
    assert imports_reader("import listinglens.reader\n")
    assert not imports_reader("from listinglens.readers import x\nimport listinglens.read\n")
