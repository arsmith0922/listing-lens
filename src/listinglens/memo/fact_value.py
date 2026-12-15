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
from listinglens.memo.values_v2 import (
    AuditorNoteValue,
    BusinessAddressValue,
    DeadlinesValue,
    FilerCategoryValue,
    FilerFormsValue,
    FlagValue,
    FlagWindowValue,
    IncorporationValue,
    LookupValue,
    RouteQuestionValue,
    RouteValue,
    SearchValue,
)

# The value of a fact, one of the typed values of values.py told apart by its type tag (D64), moved
# here from values.py (D88) so that module stays under the line cap. The last twelve are the v2
# kinds of values_v2.py (D88).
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
    | CountValue
    | IncorporationValue
    | BusinessAddressValue
    | FilerFormsValue
    | FilerCategoryValue
    | RouteValue
    | RouteQuestionValue
    | LookupValue
    | FlagWindowValue
    | FlagValue
    | DeadlinesValue
    | SearchValue
    | AuditorNoteValue,
    Field(discriminator="type"),
]
