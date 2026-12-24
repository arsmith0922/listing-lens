"""The reading step's choice on what the settle step read (D97). The filing chosen is the one read
for its role, the set's own or an earlier statement of the entry, and each later statement is
cited beside it, newest first. A read that is neither is refused. The entry's own abandonment state
goes with the choice as the doubt it leaves, and an order that was found is never read past. The
entry is hand-built, a statement a month, and every expected value is written by hand."""

from __future__ import annotations

from collections.abc import Callable
from typing import Final, NamedTuple

import pytest

from listinglens.core.errors import InputValidationError
from listinglens.domain.identifiers import Cik
from listinglens.routes.document import DocumentChoice, NotRead, document_to_read
from listinglens.routes.models import (
    AbandonmentState,
    CitedFiling,
    ReadDocument,
    Registration,
    Role,
    RouteResult,
    SettlingDocument,
)
from listinglens.routes.statements import earlier_statements
from tests.routes_records import D, classify, hand, row
from tests.routes_support import cited
from tests.test_routes_document import by_hand

RS: Final[Role] = "registration_statement"
FP: Final[Role] = "final_prospectus"
STATEMENTS = (
    row(1, "S-1", "2026-01-05", "333-1", doc="s1.htm"),
    row(2, "S-1/A", "2026-02-05", "333-1", doc="s2.htm"),
    row(3, "S-1/A", "2026-03-05", "333-1", doc="s3.htm"),
    row(4, "S-1/A", "2026-04-06", "333-1", doc="s4.htm"),
)
ONE, TWO, THREE, FOUR = (
    cited(n, r.form_type, str(r.filed_date)) for n, r in enumerate(STATEMENTS, 1)
)
FINAL = cited(6, "424B4", "2026-05-06")
PRICED = (
    *STATEMENTS,
    row(5, "EFFECT", "2026-05-05", "333-1", items="S-1,,2026-05-05 16:00:00"),
    row(6, "424B4", "2026-05-06", "333-1", doc="f6.htm"),
)
OTHER = Cik.parse(7654321)


class Settled(NamedTuple):
    result: RouteResult
    earlier: tuple[SettlingDocument, ...]


def offering(priced: bool = False) -> Settled:
    """The four statements at a day when all are filed, settled by hand, and the three before the
    latest. Priced, the entry took effect and has its final prospectus too."""
    record = hand(*(PRICED if priced else STATEMENTS))
    before = classify(record, "2026-06-01")
    return Settled(by_hand(before), earlier_statements(record, before))


def read(role: Role, filing: CitedFiling) -> ReadDocument:
    return ReadDocument(role=role, filing=filing, document="main.htm")


def choice_of(found: Settled, *reads: ReadDocument) -> DocumentChoice:
    choice = document_to_read(found.result, reads, found.earlier)
    assert isinstance(choice, DocumentChoice), choice
    return choice


@pytest.mark.parametrize(
    ("filing", "named", "past"),
    [
        (FOUR, "s4.htm", ()),
        (THREE, "s3.htm", (FOUR,)),
        (ONE, "s1.htm", (FOUR, THREE, TWO)),
    ],
    ids=["the_latest", "the_one_before", "three_back"],
)
def test_the_statement_read_is_the_filing_and_each_later_one_is_cited(
    filing: CitedFiling, named: str, past: tuple[CitedFiling, ...]
) -> None:
    choice = choice_of(offering(), read(RS, filing))
    assert (choice.role, choice.filing, choice.named_document) == (RS, filing, named)
    assert choice.passed_over == past
    assert (choice.file_number, choice.effective_on) == ("333-1", None)


def test_a_final_prospectus_never_cites_a_statement_that_was_stepped_over() -> None:
    choice = choice_of(offering(priced=True), read(RS, TWO), read(FP, FINAL))
    assert (choice.role, choice.filing, choice.named_document) == (FP, FINAL, "f6.htm")
    assert choice.passed_over == () and choice.effective_on == D("2026-05-05")


UNFIT: dict[str, tuple[bool, tuple[ReadDocument, ...]]] = {
    "none": (False, ()),
    "another company's": (False, (read(RS, cited(4, "S-1/A", "2026-04-06", OTHER)),)),
    "a statement not given": (False, (read(RS, cited(9, "S-1/A", "2026-03-20")),)),
    "a statement as the final prospectus": (True, (read(RS, FOUR), read(FP, THREE))),
    "one of two missing": (True, (read(FP, FINAL),)),
    "two in the wrong order": (True, (read(FP, FINAL), read(RS, FOUR))),
}


@pytest.mark.parametrize("why", list(UNFIT))
def test_a_read_that_does_not_fit_the_set_is_refused(why: str) -> None:
    priced, reads = UNFIT[why]
    found = offering(priced)
    with pytest.raises(InputValidationError) as refused:
        document_to_read(found.result, reads, found.earlier)
    own = FINAL if priced else FOUR
    assert (refused.value.field, refused.value.value) == (
        "read_documents",
        own.accession_no.dashed,
    )


PAST: dict[str, dict[str, object]] = {
    "a final prospectus": {"role": FP, "effective_on": D("2026-01-05")},
    "one older than the one read": {"passed_over": (ONE,)},
    "oldest first": {"passed_over": (THREE, FOUR)},
    "one twice": {"passed_over": (FOUR, FOUR)},
    "the one read": {"passed_over": (FOUR, TWO)},
    "another company's": {"passed_over": (cited(4, "S-1/A", "2026-04-06", OTHER),)},
    "one after the cutoff": {"passed_over": (cited(7, "S-1/A", "2026-06-02"),)},
}


def two_back() -> DocumentChoice:
    """The second statement read, with the fourth and the third stepped over."""
    return choice_of(offering(), read(RS, TWO))


@pytest.mark.parametrize("why", list(PAST))
def test_a_choice_refuses_what_was_never_stepped_over(why: str) -> None:
    good = two_back()
    assert good.passed_over == (FOUR, THREE)
    with pytest.raises(InputValidationError) as refused:
        DocumentChoice.model_validate({**dict(good), **PAST[why]})
    assert (refused.value.field, refused.value.value) == ("passed_over", TWO.accession_no.dashed)


def test_two_statements_of_one_day_are_accepted_in_either_place() -> None:
    same = cited(8, "S-1/A", str(TWO.filed_date))
    choice = DocumentChoice.model_validate({**dict(two_back()), "passed_over": (THREE, same)})
    assert choice.passed_over == (THREE, same)


def with_state(state: AbandonmentState) -> Settled:
    """The offering as the abandonment search left it. The stage is withheld when it did not read,
    and no stage says abandoned."""
    result, earlier = offering()
    assert result.registration is not None
    order = cited(9, "SEC STAFF ACTION", "2026-05-20") if state == "abandoned" else None
    entry = {**dict(result.registration), "abandonment": state, "abandoned_by": order}
    stage = None if state in ("unavailable", "limit_reached") else result.stage
    parts = {"registration": Registration.model_validate(entry), "stage": stage}
    return Settled(RouteResult.model_validate({**dict(result), **parts}), earlier)


@pytest.mark.parametrize("state", ["not_needed", "not_found", "unavailable", "limit_reached"])
def test_the_entry_s_abandonment_state_goes_with_the_choice(state: AbandonmentState) -> None:
    assert choice_of(with_state(state), read(RS, FOUR)).abandonment == state


def test_an_order_that_no_stage_shows_is_refused() -> None:
    found = with_state("abandoned")
    assert [fact.stage for fact in found.result.stages] == ["in_registration"]
    with pytest.raises(InputValidationError) as refused:
        choice_of(found, read(RS, FOUR))
    assert (refused.value.field, refused.value.value) == ("abandonment", "333-1")


def test_a_company_that_is_not_read_keeps_its_reason_whatever_reads_are_given() -> None:
    withdrawn = hand(*STATEMENTS, row(5, "RW", "2026-05-05", "333-1"))
    unfit = [reads for _, reads in UNFIT.values()]
    results: dict[str, Callable[[], RouteResult]] = {
        "not_settled": lambda: classify(hand(*STATEMENTS), "2026-06-01"),
        "entry_withdrawn": lambda: by_hand(classify(withdrawn, "2026-06-01")),
        "no_entry": lambda: classify(hand(row(1, "10-K", "2016-03-30")), "2026-06-01"),
    }
    for reason, made in results.items():
        for reads in unfit:
            answer = document_to_read(made(), reads, ())
            assert isinstance(answer, NotRead) and answer.reason == reason
