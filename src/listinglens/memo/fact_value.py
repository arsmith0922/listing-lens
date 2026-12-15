from __future__ import annotations

from typing import Annotated

from pydantic import Field

from listinglens.memo.values import (
    CompanyValue,
    ConditionValue,
    CountValue,
    DataStatusValue,
    DirectoryStatusValue,
    FigureValue,
    FilingValue,
    FinancialCaveatValue,
    FindingValue,
    FiscalYearValue,
    GapValue,
    NotMeasuredValue,
    SignalValue,
    VerdictCaveatValue,
    VerdictValue,
)

# The value of a fact, one of the typed values of values.py told apart by its type tag (D64), moved
# here from values.py (D88) so that module stays under the line cap.
FactValue = Annotated[
    CompanyValue
    | FilingValue
    | DataStatusValue
    | FiscalYearValue
    | FigureValue
    | GapValue
    | DirectoryStatusValue
    | FindingValue
    | NotMeasuredValue
    | ConditionValue
    | SignalValue
    | FinancialCaveatValue
    | VerdictValue
    | VerdictCaveatValue
    | CountValue,
    Field(discriminator="type"),
]
