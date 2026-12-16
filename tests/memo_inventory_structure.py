"""Every field of get_issuer_structure's result and its views, and what the memo does with it
(D65, D88): one line per field, `Model.field | disposition`, in the words of
memo_inventory_table.py. A model classify_pathway or list_red_flags shares with this tool has its
lines here, once."""

from __future__ import annotations

LINES = """
GetIssuerStructureResult.company | nested
GetIssuerStructureResult.evaluated_on | check equal to the day of the other six results
GetIssuerStructureResult.scope_note | check against the tool's own scope note
GetIssuerStructureResult.cutoff | check equal to the day of the run
GetIssuerStructureResult.incorporation | nested: and no fact when null
GetIssuerStructureResult.business_address | nested: and no fact when null
GetIssuerStructureResult.mailing_address | dropped: the mailing address, beside the business address
GetIssuerStructureResult.filer_forms | nested
GetIssuerStructureResult.filer_category | nested: and no fact when null
GetIssuerStructureResult.industry | dropped: the SIC code the route layer reads for itself
GetIssuerStructureResult.fiscal_year_end | dropped: the financials' fiscal year anchor is the memo's
GetIssuerStructureResult.former_names | dropped: earlier names, filer-supplied text
IncorporationView.code | fact incorporation code
IncorporationView.description | fact incorporation place
IncorporationView.as_of | fact incorporation as_of
IncorporationView.cite | citation of the incorporation fact, its field
AddressView.city | fact business_address city
AddressView.state_or_country | fact business_address code, the pair taken first
AddressView.state_or_country_description | fact business_address place, beside its code
AddressView.country | fact business_address place when state_or_country is null
AddressView.country_code | fact business_address code when state_or_country is null
AddressView.as_of | fact business_address as_of
AddressView.cite | citation of the business_address fact, its field
FilerFormsView.files_as | fact filer_forms files_as
FilerFormsView.deciding_filing | fact filer_forms form_type and filed, and citation of its row
FilerFormsView.other_side_filing | dropped: the other kind's earlier filing, decides nothing today
FilerFormsView.as_of | fact filer_forms as_of
FilerFormsView.cite | citation of the filer_forms fact, the list of filings
FilerCategoryView.parts | fact filer_category, one per part, its category and id
FilerCategoryView.as_of | fact filer_category as_of
FilerCategoryView.cite | citation of each filer_category fact, its field
IndustryView.sic | dropped: the SIC code the route layer reads for itself
IndustryView.description | dropped: the SIC code the route layer reads for itself
IndustryView.blank_check | dropped: the SIC code the route layer reads for itself
IndustryView.as_of | dropped: the SIC code the route layer reads for itself
IndustryView.cite | dropped: the SIC code the route layer reads for itself
FiscalYearEndView.month_day | dropped: the financials' fiscal year anchor is the memo's
FiscalYearEndView.as_of | dropped: the financials' fiscal year anchor is the memo's
FiscalYearEndView.cite | dropped: the financials' fiscal year anchor is the memo's
FormerNameView.name | dropped: former names are filer-supplied text the memo does not state
FormerNameView.from_date | dropped: former names are filer-supplied text the memo does not state
FormerNameView.to_date | dropped: former names are filer-supplied text the memo does not state
FormerNamesView.names | dropped: former names are filer-supplied text the memo does not state
FormerNamesView.as_of | dropped: former names are filer-supplied text the memo does not state
FormerNamesView.cite | dropped: former names are filer-supplied text the memo does not state
SecRecordCitationView.kind | citation kind, sec_record
SecRecordCitationView.cik | citation cik
SecRecordCitationView.record | citation record, submissions
SecRecordCitationView.field | citation field
SecRecordCitationView.accession_no | citation of a filing row, and the accession of a flag's id
SecRecordCitationView.form_type | citation of a filing row, and a flag's or filer_forms' form_type
SecRecordCitationView.filed_date | citation of a filing row, and a flag's or filer_forms' filed
SecRecordCitationView.index_url | citation of a filing row
"""
