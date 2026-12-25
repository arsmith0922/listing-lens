"""Two rules of the read step (D97) that no test held: a result of another company is refused before
its reason is given, and the document asked for again is compared by its whole settling reading and
not by its matches alone."""

from __future__ import annotations

import pytest

from listinglens.core.errors import InputValidationError
from listinglens.routes.document import NotRead
from listinglens.tools.settle_step import SettleStep
from listinglens.tools.statement_step import DocumentNotRead, StatementRead
from tests.statement_stack import case, stepped
from tests.test_tools_statement_step import BACK, HTML, OTHER


def test_another_company_s_result_is_refused_before_its_reason_is_given() -> None:
    """The result has not settled, so the right company is not read, with that reason."""
    own, asked = stepped(BACK, result=BACK.before)
    assert isinstance(own, NotRead) and (own.reason, asked) == ("not_settled", [])
    with pytest.raises(InputValidationError) as refused:
        stepped(BACK, company=OTHER, result=BACK.before)
    assert (refused.value.field, refused.value.value) == ("company", OTHER.cik.padded)


@pytest.mark.parametrize("field", ["text_rules", "reading_rules"])
def test_a_document_is_compared_by_its_whole_reading_and_not_by_its_matches_alone(
    field: str,
) -> None:
    """The bytes are the same and so is every match, but the settle step read under other rules, so
    nothing says that the two readings mean the same."""
    made = case(HTML)
    (document,) = made.step.documents
    assert document.reading is not None and document.reading.matches
    assert isinstance(stepped(made)[0], StatementRead)
    other = document.reading.model_copy(update={field: "0"})
    step: SettleStep = made.step._replace(documents=(document._replace(reading=other),))
    answer, _ = stepped(made, step=step)
    assert isinstance(answer, DocumentNotRead) and answer.main is not None
    assert (answer.reason, answer.error) == ("document_changed", None)
