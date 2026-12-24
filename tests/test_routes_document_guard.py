"""The guard of routes/document.py (D94). It reads the route result and never derives an entry
itself: it imports the standard library, pydantic, listinglens.core, listinglens.domain and one
route module, models, and never registrations, events, classify or result, so D78's entry, as D86
names its documents, has no second definition. It holds no form literal, reads no clock,
randomness or environment, and prints nothing. Only two modules import it (D97): the settle step,
for typed_file, and the read step, for the choice and its main document. The module is read by its
path, so the guard holds before it is tracked. Each rule has a sibling self-test."""

from __future__ import annotations

import sys

from tests.test_flags_boundaries import route_modules
from tests.test_issuer_boundaries import _imported, _sources
from tests.test_memo_boundaries import find_clock_use
from tests.test_repo_constraints import _repo_root
from tests.test_routes_boundaries import route_literals
from tests.test_server_boundaries import find_environment_reads
from tests.test_tools_boundaries import find_print_calls

MODULE = ("src", "listinglens", "routes", "document.py")
ALLOWED = ("pydantic", "listinglens.core", "listinglens.domain")
ROUTE_MODULES = frozenset({"listinglens.routes.models"})
BANNED = frozenset(
    f"listinglens.routes.{name}" for name in ("registrations", "events", "classify", "result")
)


def _text() -> str:
    return _repo_root().joinpath(*MODULE).read_text(encoding="utf-8")


def unapproved(text: str) -> set[str]:
    """Every import the module may not make: a route module but models counted by its name."""

    def allowed(name: str) -> bool:
        if name == "listinglens.routes" or name.startswith("listinglens.routes."):
            return True  # judged by the route modules it names, below
        if any(name == ok or name.startswith(f"{ok}.") for ok in ALLOWED):
            return True
        return not name.startswith("listinglens") and name.split(".")[0] in sys.stdlib_module_names

    return {name for name in _imported(text) if not allowed(name)} | (
        route_modules(text) - ROUTE_MODULES
    )


def imports_document(text: str) -> bool:
    return "listinglens.routes.document" in route_modules(text)


def test_it_imports_the_route_models_and_no_other_route_module() -> None:
    text = _text()
    assert unapproved(text) == set()
    assert route_modules(text) == ROUTE_MODULES and not route_modules(text) & BANNED
    assert unapproved("from listinglens.routes.registrations import entry_of\n") == {
        "listinglens.routes.registrations"
    }
    assert unapproved("import listinglens.routes.events\n") == {"listinglens.routes.events"}
    assert unapproved("from listinglens.routes import classify, result as rs\n") == {
        "listinglens.routes.classify",
        "listinglens.routes.result",
    }
    assert unapproved("from . import events\n") == {"."}
    assert unapproved("import httpx\nfrom listinglens.ingestion import endpoints\n") == {
        "httpx",
        "listinglens.ingestion",
    }
    allowed = (
        "from listinglens.routes.models import RouteResult\n"
        "from listinglens.domain.filing import ListedDocument\n"
        "from listinglens.core.errors import InputValidationError\nimport re\n"
    )
    assert unapproved(allowed) == set()


def test_it_holds_no_form_literal_and_reads_no_clock_or_environment_and_prints_nothing() -> None:
    text = _text()
    assert route_literals(text) == set()
    assert (find_clock_use(text), find_environment_reads(text), find_print_calls(text)) == (
        [],
        [],
        [],
    )
    assert route_literals('READ = ("424B4", "final_prospectus")\n') == {"424B4"}


def test_only_the_settle_step_and_the_read_step_import_it() -> None:
    own = "/".join(MODULE)
    importers = {rel for rel, text in _sources("src") if imports_document(text) and rel != own}
    assert importers == {
        "src/listinglens/tools/settle_step.py",
        "src/listinglens/tools/statement_step.py",
    }
    for text in (
        "from listinglens.routes import document\n",
        "from listinglens.routes.document import main_document\n",
        "import listinglens.routes.document as chosen\n",
    ):
        assert imports_document(text), text
    assert not imports_document("from listinglens.routes import documents\n")
    assert not imports_document("import listinglens.routes.document_x\n")
