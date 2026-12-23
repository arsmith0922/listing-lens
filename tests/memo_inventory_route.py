"""Every field of classify_pathway's result and its views, and what the memo does with it (D65,
D88): one line per field, `Model.field | disposition`, in the words of memo_inventory_table.py. A
model list_red_flags shares with this tool has its lines here, once, and one it shares with
get_issuer_structure has them in that tool's table."""

from __future__ import annotations

LINES = """
ClassifyPathwayResult.company | nested
ClassifyPathwayResult.evaluated_on | check equal to the day of the other six results
ClassifyPathwayResult.scope_note | check against the tool's own scope note
ClassifyPathwayResult.cutoff | check equal to evaluated_on, by the tool's own model
ClassifyPathwayResult.outcome | fact route outcome, and the route_question relation
ClassifyPathwayResult.route | fact route route, and the route_question relation
ClassifyPathwayResult.candidates | nested
ClassifyPathwayResult.looked_for | dropped: what the route layer looked for, the outcome states it
ClassifyPathwayResult.stage | fact route stage
ClassifyPathwayResult.stages | nested: the current stage's view found by its name
ClassifyPathwayResult.registration | dropped: file number and counts, detail beside the stage
ClassifyPathwayResult.other_registrations | dropped: registrations beside the entry, not its route
ClassifyPathwayResult.other_registrations_omitted | dropped: how many of those are not listed
ClassifyPathwayResult.listing | dropped: the listing's filings, cited through the current stage
ClassifyPathwayResult.events | dropped: the route's events, which the route and its stage sum up
ClassifyPathwayResult.counterparty | nested
ClassifyPathwayResult.spac_evidence | dropped: the SPAC evidence, which the route's outcome states
ClassifyPathwayResult.shell | dropped: a shell merger's detail, the route states it
ClassifyPathwayResult.abandonment_lookups | nested: and a lookup fact for each not read
ClassifyPathwayResult.ipo_header_lookup | nested: and a lookup fact when it failed
ClassifyPathwayResult.counterparty_lookup | nested: and a lookup fact when it failed
ClassifyPathwayResult.form25_lookups | nested: and a lookup fact for each that failed
ClassifyPathwayResult.settlement | nested
RouteStageView.stage | check the current stage's view is found by its name, and only once
RouteStageView.on | fact route stage_on, of the current stage
RouteStageView.filings | citation of the route, the current stage's filings
RouteEventView.kind | dropped: the route's events, which the route and its stage sum up
RouteEventView.filing | dropped: the route's events, which the route and its stage sum up
RouteRegistrationView.file_number | dropped: registration detail, beside the stage
RouteRegistrationView.began | dropped: registration detail, beside the stage
RouteRegistrationView.drafts | dropped: registration detail, beside the stage
RouteRegistrationView.first_draft | dropped: registration detail, beside the stage
RouteRegistrationView.amendments | dropped: registration detail, beside the stage
RouteRegistrationView.post_effective_amendments | dropped: registration detail, beside the stage
RouteRegistrationView.abandonment | dropped: the route's stage states it, and its lookup when unread
RouteRegistrationView.abandoned_by | dropped: the SEC order, cited through the current stage
OtherRegistrationView.file_number | dropped: a registration beside the entry, not its route
OtherRegistrationView.kind | dropped: a registration beside the entry, not its route
OtherRegistrationView.began_on | dropped: a registration beside the entry, not its route
OtherRegistrationView.latest_on | dropped: a registration beside the entry, not its route
OtherRegistrationView.statements | dropped: a registration beside the entry, not its route
OtherRegistrationView.drafts | dropped: a registration beside the entry, not its route
OtherRegistrationView.first_draft | dropped: a registration beside the entry, not its route
OtherRegistrationView.effective | dropped: a registration beside the entry, not its route
OtherRegistrationView.withdrawn | dropped: a registration beside the entry, not its route
OtherRegistrationView.abandonment | dropped: a registration beside the entry, not its route
OtherRegistrationView.abandoned_by | dropped: a registration beside the entry, not its route
AbandonmentLookupView.file_number | dropped: the file number searched for, beside the lookup fact
AbandonmentLookupView.status | fact lookup error limit_reached, when the search was past the limit
AbandonmentLookupView.staff_actions | citation of the lookup fact, the first that made it needed
AbandonmentLookupView.order | dropped: the SEC order, cited through the current stage
AbandonmentLookupView.document | dropped: the matched document's file name, never fetched
AbandonmentLookupView.error | fact lookup error, a fact exactly when set, n its place in the list
RouteListingView.registered | dropped: the listing's filings, cited through the current stage
RouteListingView.certified | dropped: the listing's filings, cited through the current stage
RouteListingView.effective_on | dropped: the listing's filings, cited through the current stage
SpacEvidenceView.cik | dropped: the SPAC evidence, which the route's outcome states
SpacEvidenceView.sic | dropped: the SPAC evidence, which the route's outcome states
SpacEvidenceView.as_of | dropped: the SPAC evidence, which the route's outcome states
SpacEvidenceView.source | dropped: the SPAC evidence, which the route's outcome states
SpacEvidenceView.filing | dropped: the SPAC evidence, which the route's outcome states
CounterpartyView.cik | fact route counterparty_cik
CounterpartyView.link | citation of the route, the counterparty's link
CounterpartyView.header_sic | dropped: detail of how the route was found
CounterpartyView.spac_evidence | dropped: detail of how the route was found
CounterpartyView.completed | dropped: the filing that completed the merger, cited through the stage
ShellMergerView.merger | dropped: a shell merger's detail, the route states it
ShellMergerView.items | dropped: a shell merger's detail, the route states it
ShellMergerView.reported_before | dropped: a shell merger's detail, the route states it
ShellMergerView.reported_after | dropped: a shell merger's detail, the route states it
ShellMergerView.shell_registration | dropped: a shell merger's detail, the route states it
ShellMergerView.successors | dropped: a shell merger's detail, the route states it
ShellMergerView.former_names | dropped: a shell merger's detail, the route states it
RouteCandidatesView.routes | fact route candidates, and the route_question relation
RouteCandidatesView.why | fact route reason
RouteCandidatesView.because | dropped: the reason in words, which the route's reason names
RouteCandidatesView.evidence | dropped: the filings the candidates rest on, detail beside the reason
RouteCandidatesView.settle_by | dropped: phrases that could settle the route, rule detail
RouteCandidatesView.documents | dropped: cited from the settlement's own documents
SettlingDocumentView.role | dropped: cited from the settlement's own documents
SettlingDocumentView.filing | dropped: cited from the settlement's own documents
SettlingDocumentView.primary_document | dropped: cited from the settlement's own documents
SettlingPhraseView.route | dropped: phrases that could settle the route, rule detail
SettlingPhraseView.phrase | dropped: phrases that could settle the route, rule detail
SettlingPhraseView.roles | dropped: phrases that could settle the route, rule detail
SettlingPhraseView.status | dropped: phrases that could settle the route, rule detail
IpoHeaderLookupView.status | check unavailable exactly when the error is set, by the tool's model
IpoHeaderLookupView.filing | citation of the lookup fact, the filing it could not read
IpoHeaderLookupView.error | fact lookup error, a lookup fact exactly when it is set
CounterpartyLookupView.status | check unavailable exactly when the error is set, by the tool's model
CounterpartyLookupView.filing | citation of the lookup fact, the filing it could not read
CounterpartyLookupView.error | fact lookup error, a lookup fact exactly when it is set
CounterpartyLookupView.named_cik | dropped: the CIK the 425 header named, as counterparty_cik
Form25LookupView.status | check unavailable exactly when the error is set, by the tool's model
Form25LookupView.filing | citation of the lookup fact, the filing it could not read
Form25LookupView.document | dropped: a Form 25's file name, filer-supplied
Form25LookupView.text_rules | dropped: the version of the reading rules, detail of a read Form 25
Form25LookupView.effect | dropped: what a read Form 25 removed, which the route's stage states
Form25LookupView.classes | dropped: the classes a Form 25 removed, detail beside the stage
Form25LookupView.unread | dropped: classes a Form 25 left unread, detail beside the stage
Form25LookupView.not_read | dropped: why a Form 25 was not read, detail beside the stage
Form25LookupView.provision | dropped: the rule box a Form 25 ticked, detail beside the stage
Form25LookupView.error | fact lookup error, a fact exactly when set, n its place in the list
ClassView.kind | dropped: a Form 25's classes and their quotes, detail beside the stage
ClassView.quote | dropped: a Form 25's classes and their quotes, detail beside the stage
UnreadClassView.reason | dropped: unread classes and their quotes, beside the stage
UnreadClassView.quote | dropped: unread classes and their quotes, beside the stage
ProvisionView.provision | dropped: a Form 25's rule box and its quote, detail beside the stage
ProvisionView.quote | dropped: a Form 25's rule box and its quote, detail beside the stage
QuoteView.kind | fact quote table, a flag's quote copied whole, others dropped
QuoteView.cik | fact quote table, a flag's quote copied whole, others dropped
QuoteView.accession_no | fact quote table, a flag's quote copied whole, others dropped
QuoteView.document_name | fact quote table, a flag's quote copied whole, others dropped
QuoteView.section_label | fact quote table, a flag's quote copied whole, others dropped
QuoteView.anchor_text | fact quote table, a flag's quote copied whole, others dropped
QuoteView.char_start | fact quote table, a flag's quote copied whole, others dropped
QuoteView.char_end | fact quote table, a flag's quote copied whole, others dropped
SettlementView.status | fact route settlement
SettlementView.text_rules | dropped: the settling rules' version, detail of the settling
SettlementView.reading_rules | dropped: the reading rules' version, detail of the settling
SettlementView.documents | nested
SettlementView.settled | fact route settled_by, phrase exactly when it is set
SettlementDocumentView.role | dropped: the document's role, detail beside its cited filing
SettlementDocumentView.filing | citation of the route, and of a failed settlement_document lookup
SettlementDocumentView.document | dropped: a document's file name, filer-supplied
SettlementDocumentView.status | check unavailable exactly when the error is set, by the tool's model
SettlementDocumentView.error | fact lookup error, a fact exactly when set, n its place in the list
SettlementDocumentView.not_read | dropped: why a document was not read, detail beside the settlement
SettlementDocumentView.found | nested
SettlementDocumentView.passed_over | nested
PassedOverView.filing | dropped: a statement stepped over, only the one read is cited
PassedOverView.note | dropped: the filer's note, filing text the memo never shows
FoundPhraseView.route | fact route phrase, found for the settled route
FoundPhraseView.phrase | fact route phrase, the first calibrated one found for the settled route
FoundPhraseView.status | fact route phrase, a calibrated one only
FoundPhraseView.uses | dropped: how often the phrase is used, detail of the settling rules
FoundPhraseView.quote | dropped: the settling phrase's quote, filing text the memo never shows
"""
