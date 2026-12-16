from __future__ import annotations

from datetime import date

from listinglens.core.errors import FactInvalid
from listinglens.memo.citations import SecRecordCite
from listinglens.memo.cite_views import record_cite
from listinglens.memo.collect import Collector
from listinglens.memo.results_v2 import ToolResultsV2
from listinglens.memo.values_v2 import (
    BusinessAddressValue,
    FilerCategoryValue,
    FilerFormsValue,
    IncorporationValue,
)
from listinglens.tools.models_structure import AddressView, SecRecordCitationView

# The company as the SEC's record states it (D88, decision 1), from get_issuer_structure: where
# it is incorporated and based, the forms it files and its filer category, each with the tool's
# as_of. A view the tool gives as null builds no fact, and the forms always build one. The v2
# facts come before every v1 fact in the reading order: v1's ranks start at 0, so these are
# negative, company first, then the route, then the red flags.
COMPANY_V2, ROUTE_V2, FLAGS_V2 = (-3,), (-2,), (-1,)


def sec_cite(view: SecRecordCitationView) -> SecRecordCite:
    """The tool's citation as the memo's: the two share the flat shape of D64, field for field."""
    return SecRecordCite.model_validate(view.model_dump())


def filing_list(results: ToolResultsV2) -> SecRecordCite:
    """The submissions record's list of filings, the record the three tools read."""
    return record_cite(results.resolve.company.cik, "submissions", "filings")


def row_of(view: SecRecordCitationView) -> tuple[str, str, date]:
    """The accession, form and date of a filing row, which the tool's model always holds."""
    if view.accession_no is None or view.form_type is None or view.filed_date is None:
        raise FactInvalid(view.field, "a filing citation without its filing")
    return view.accession_no, view.form_type, view.filed_date


def _address(view: AddressView) -> BusinessAddressValue:
    """The code and place of whichever pair the record fills, the state_or_country pair when it
    fills both: the SEC's own code, the code system of the place of incorporation."""
    code, place = view.state_or_country, view.state_or_country_description
    if code is None:
        code, place = view.country_code, view.country
    return BusinessAddressValue(city=view.city, code=code, place=place, as_of=view.as_of)


def add_issuer_facts(c: Collector, results: ToolResultsV2) -> None:
    structure = results.structure
    incorporation = structure.incorporation
    if incorporation is not None:
        value = IncorporationValue(
            code=incorporation.code, place=incorporation.description, as_of=incorporation.as_of
        )
        c.add(value, COMPANY_V2, cites=[sec_cite(incorporation.cite)])
    address = structure.business_address
    if address is not None:
        c.add(_address(address), COMPANY_V2, cites=[sec_cite(address.cite)])
    forms = structure.filer_forms
    deciding = forms.deciding_filing
    cites = [sec_cite(forms.cite)]
    form_type: str | None = None
    filed: date | None = None
    if deciding is not None:
        _, form_type, filed = row_of(deciding)
        cites.append(sec_cite(deciding))
    value_forms = FilerFormsValue(
        files_as=forms.files_as, form_type=form_type, filed=filed, as_of=forms.as_of
    )
    c.add(value_forms, COMPANY_V2, cites=cites)
    category = structure.filer_category
    if category is not None:
        for part in category.parts:
            value_part = FilerCategoryValue(category=part, as_of=category.as_of)
            c.add(value_part, COMPANY_V2, cites=[sec_cite(category.cite)])
