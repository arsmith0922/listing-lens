"""The auditor note (D87 commit 3, plan ruling 7): set only when an auditor change is flagged, an
8-K item 4.01 or a 6-K's report, in the window or before it, and the record shows a business
address coded F4 or K3 in either place field, or foreign-issuer forms with the filer category part
Non-accelerated filer. Its facts are named once each, in order, the forms cited by their deciding
filing, and it covers exactly the auditor-change flags. It changes no flag, count or severity."""

from __future__ import annotations

from datetime import date

import pytest

from listinglens.core.errors import InputValidationError
from listinglens.domain.filing import FilingRef
from listinglens.domain.issuer import IssuerRecord
from listinglens.flags.build import red_flags
from listinglens.flags.items import flag
from listinglens.flags.models import AuditorNote, Flag, NoteFact, RedFlags
from listinglens.flags.note import auditor_note
from listinglens.issuer.build import build_issuer_structure
from listinglens.issuer.models import IssuerStructure
from tests.conftest import RepositoryFactory
from tests.flags_rows import dated
from tests.issuer_support import place, record_with
from tests.notice_flags_support import record_for
from tests.test_flags_warnings import auditor

CUTOFF = date(2026, 11, 25)
FOREIGN = (("filer_category", "Non-accelerated filer"), ("filer_forms", "foreign_issuer_forms"))
RECORDED_FACTS: dict[str, tuple[tuple[str, str], ...]] = {
    "aacg": (("business_address", "F4"), *FOREIGN),
    "agmh": (("business_address", "K3"), *FOREIGN),  # in the country_code field
    "aixi": (("business_address", "F4"), *FOREIGN),  # beside Emerging growth company
    "credit_suisse": FOREIGN,  # V8 is not marked
    "lotus": (("business_address", "F4"), *FOREIGN),  # in the country_code field
    "luckin": (("business_address", "F4"),),  # a Large accelerated filer
    "cnfinance": (("business_address", "F4"), *FOREIGN),
    "ddc": FOREIGN,  # Charlotte, NC
    "trans_american": (),  # TX, Emerging growth company, domestic forms
    "lcaa": (),
    "puda": (),
    "coinbase": (),
    "lucid": (),
    "ge": (),
}


def facts_of(record: IssuerRecord) -> IssuerStructure:
    return build_issuer_structure(record, CUTOFF)


def changes(n: int) -> list[Flag]:
    return [
        flag("auditor_change", dated(k, "8-K", "2025-01-01", "4.01"), "4.01")[1] for k in range(n)
    ]


@pytest.mark.parametrize("stem", sorted(RECORDED_FACTS))
def test_each_recorded_company_s_facts(repository_factory: RepositoryFactory, stem: str) -> None:
    facts = facts_of(record_for(repository_factory, stem))
    note = auditor_note(facts, changes(2))
    wanted = RECORDED_FACTS[stem]
    if not wanted:
        assert note is None
        return
    assert note is not None and note.covers == 2
    assert tuple((fact.fact, fact.value) for fact in note.facts) == wanted
    assert all((f.filing is not None) == (f.fact == "filer_forms") for f in note.facts)
    cited = [f.filing for f in note.facts if f.filing is not None]
    assert cited == ([facts.filer_forms.deciding] if FOREIGN[1] in wanted else [])
    assert auditor_note(facts, []) is None  # no auditor change flagged: no note


def hand_record(
    *rows: FilingRef, code: str | None = None, country: str | None = None, category: str = ""
) -> IssuerRecord:
    found = record_with(*rows)
    address = place("City", code, None, None, country)
    parts = tuple(part for part in category.split("<br>") if part)
    return found.model_copy(update={"business_address": address, "filer_category": parts})


EIGHT_K = dated(1, "8-K", "2025-02-03", "4.01")
TWENTY_F = dated(2, "20-F", "2025-04-30", period="2024-12-31")
TEN_K = dated(3, "10-K", "2025-03-20", period="2024-12-31")


@pytest.mark.parametrize(
    ("rows", "code", "country", "category", "wanted"),
    [
        ((EIGHT_K,), "F4", None, "", (("business_address", "F4"),)),
        ((EIGHT_K,), None, "K3", "", (("business_address", "K3"),)),
        ((EIGHT_K,), "V8", None, "", ()),
        ((EIGHT_K,), "K3", "F4", "", (("business_address", "K3"),)),  # one address fact
        ((EIGHT_K, TEN_K), "NY", None, "Non-accelerated filer", ()),  # domestic: unmarked
        ((EIGHT_K, TWENTY_F), "NY", None, "Large accelerated filer", ()),  # foreign, no category
        ((EIGHT_K, TWENTY_F), "NY", None, "Non-accelerated filer<br>Emerging growth company",
         FOREIGN),
        ((EIGHT_K,), "NY", None, "Non-accelerated filer", ()),  # no deciding filing
    ],
)  # fmt: skip
def test_the_note_is_set_only_by_the_facts_ruling_7_names(
    rows: tuple[FilingRef, ...],
    code: str | None,
    country: str | None,
    category: str,
    wanted: tuple[tuple[str, str], ...],
) -> None:
    record = hand_record(*rows, code=code, country=country, category=category)
    note = red_flags(record, facts_of(record), CUTOFF).auditor_note
    assert (() if note is None else tuple((f.fact, f.value) for f in note.facts)) == wanted


def test_the_note_covers_both_auditor_kinds_in_the_window_and_before_it() -> None:
    six_k = dated(4, "6-K", "2025-05-05")
    old = dated(5, "8-K", "2019-02-03", "4.01")
    record = hand_record(EIGHT_K, old, six_k, TWENTY_F, code="F4")
    found = red_flags(record, facts_of(record), CUTOFF, auditor=[auditor(six_k)])
    assert found.auditor_note is not None and found.auditor_note.covers == 3
    assert [f.kind for f in found.flags if "auditor" in f.kind] == [
        "reported_auditor_change",
        "auditor_change",
        "auditor_change",
    ]


def test_the_note_changes_no_flag_count_or_severity() -> None:
    marked = hand_record(EIGHT_K, TWENTY_F, code="F4", category="Non-accelerated filer")
    plain = hand_record(EIGHT_K, TWENTY_F, code="NY")
    with_note, without = (red_flags(r, facts_of(r), CUTOFF) for r in (marked, plain))
    assert with_note.auditor_note is not None and without.auditor_note is None
    assert (with_note.flags, with_note.context) == (without.flags, without.context)


def test_the_note_is_held_to_its_facts_and_its_count() -> None:
    address = NoteFact(fact="business_address", value="F4", filing=None)
    category = NoteFact(fact="filer_category", value="Non-accelerated filer", filing=None)
    for bad in (
        lambda: AuditorNote(covers=0, facts=(address,)),
        lambda: AuditorNote(covers=1, facts=()),
        lambda: AuditorNote(covers=1, facts=(address, address)),
        lambda: AuditorNote(covers=1, facts=(category,)),  # the category without the forms
        lambda: NoteFact(fact="filer_forms", value="foreign_issuer_forms", filing=None),
        lambda: NoteFact(fact="business_address", value=" ", filing=None),
    ):
        with pytest.raises(InputValidationError):
            bad()
    record = hand_record(EIGHT_K, code="F4")
    found = red_flags(record, facts_of(record), CUTOFF)
    with pytest.raises(InputValidationError):
        RedFlags.model_validate(
            found.model_dump() | {"auditor_note": AuditorNote(covers=2, facts=(address,))}
        )
