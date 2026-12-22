"""Every field of list_red_flags' result and its views, and what the memo does with it (D65, D88):
one line per field, `Model.field | disposition`, in the words of memo_inventory_table.py. A model
it shares with another tool has its lines in that tool's table. _Counts, the base of the two
warning searches, has its own lines, as ResultBase has in v1's table."""

from __future__ import annotations

LINES = """
ListRedFlagsResult.company | nested
ListRedFlagsResult.evaluated_on | check equal to the day of the other six results
ListRedFlagsResult.scope_note | check against the tool's own scope note
ListRedFlagsResult.cutoff | check equal to evaluated_on and the window's end, by the model
ListRedFlagsResult.window | nested
ListRedFlagsResult.flags | nested: one flag fact each, marked in
ListRedFlagsResult.flag_counts | nested
ListRedFlagsResult.history | nested: one flag fact each, marked before
ListRedFlagsResult.history_omitted | fact count flags.before.omitted
ListRedFlagsResult.context | nested
ListRedFlagsResult.deadlines | nested
ListRedFlagsResult.ipo_header_lookup | nested: and a lookup fact when it failed
ListRedFlagsResult.form25_lookups | nested: and a lookup fact for each that failed
ListRedFlagsResult.abandonment_lookups | nested: and a lookup fact for each not read
ListRedFlagsResult.mentions | fact search mentions of the notice search, their number
ListRedFlagsResult.notice_search | nested
ListRedFlagsResult.auditor_search | nested
ListRedFlagsResult.going_concern_search | nested
ListRedFlagsResult.auditor_note | nested: and an auditor_note fact exactly when it is set
FlagWindowView.first_day | fact flag_window first_day
FlagWindowView.last_day | fact flag_window last_day
FlagView.kind | fact flag flag, and its id
FlagView.severity | fact flag severity
FlagView.on | fact flag on, and its id
FlagView.filing | fact flag form_type and filed, and citation of its row
FlagView.item | fact flag item
FlagView.period | fact flag period
FlagView.report | fact flag report_filed, and citation of the late report's row
FlagView.detail | fact flag detail
FlagView.auditor_letter | fact flag letter, whether a letter is attached, never its name
FlagView.quote | nested: the flag's entry in the quote table
FlagView.file_numbers | dropped: the registrations the order was found for, the order is cited
FlagCountView.kind | fact count flags.window.kind, its name and flag, in the tool's kind order
FlagCountView.severity | fact count flags.before.high and flags.before.medium
FlagCountView.in_window | check the window counted whole, by the tool's model
FlagCountView.before_window | fact count flags.before.all, .high and .medium
FlagCountView.looked_for | fact search kinds_not_looked_for
ContextKindView.kind | fact count context.window and context.before, the kind in its name
ContextKindView.in_window | fact count context.window of the kind
ContextKindView.before_window | fact count context.before of the kind
ContextKindView.cited | dropped: the context entries are counted only, never facts
ContextKindView.omitted | dropped: the entries past the cap, already counted in in_window
ContextEntryView.filing | dropped: a context entry is counted only, never a fact
ContextEntryView.matched | dropped: a context entry is counted only, never a fact
ContextEntryView.matched_by | dropped: a context entry is counted only, never a fact
ContextEntryView.quote | dropped: a context entry is counted only, never a fact
DeadlinesView.status | fact deadlines status
DeadlinesView.side | fact deadlines side
DeadlinesView.fiscal_year_end | dropped: the year end the deadlines were counted from
DeadlinesView.first_annual_report | dropped: the first annual report counted, detail of the check
DeadlinesView.latest_annual_report | dropped: the latest annual report counted, detail of the check
DeadlinesView.cycle_changes | dropped: the filings that changed the fiscal year, detail of the check
DeadlinesView.years_checked | fact deadlines years_checked
DeadlinesView.next_deadline | dropped: the next deadline, a date to come the memo does not state
DeadlinesView.stopped_by | nested
StopView.kind | fact deadlines stopped_by
StopView.filing | citation of the deadlines fact, the stop row
NoticeSearchView.status | fact search status
NoticeSearchView.error | dropped: the failure's kind, the status unavailable says it failed
NoticeSearchView.truncated | fact search truncated
NoticeSearchView.matched | fact search matched
NoticeSearchView.read | fact search read
NoticeSearchView.limit_reached | fact search limit_reached
NoticeSearchView.not_in_record | fact search not_in_record
NoticeSearchView.text_rules | dropped: the text rules' version, detail of the search
NoticeSearchView.reading_rules | dropped: the reading rules' version, detail of the search
NoticeSearchView.notice_lookups | nested: its unavailable documents counted
NoticeLookupView.status | fact search unavailable, the lookups listed unavailable
NoticeLookupView.filing | dropped: a document the search looked up, counted only
NoticeLookupView.accession_no | dropped: a document the search looked up, counted only
NoticeLookupView.document | dropped: a document the search looked up, counted only
NoticeLookupView.error | dropped: a document the search looked up, counted only
NoticeLookupView.not_read | dropped: a document the search looked up, counted only
MentionView.filing | dropped: a mention is counted only, never a fact
MentionView.quote | dropped: a mention is counted only, never a fact
_Counts.error | dropped: the failure's kind, the status unavailable says it failed
_Counts.truncated | fact search truncated
_Counts.matched | fact search matched
_Counts.read | fact search read
_Counts.after_decision | fact search after_decision
_Counts.limit_reached | fact search limit_reached
_Counts.not_in_record | fact search not_in_record
_Counts.readings | dropped: the filings behind the documents, which are counted
_Counts.text_rules | dropped: the text rules' version, detail of the search
_Counts.reading_rules | dropped: the reading rules' version, detail of the search
_Counts.mentions | fact search mentions, with mentions_omitted
_Counts.mentions_omitted | fact search mentions, with the mentions listed
_Counts.lookups | nested: its unavailable documents counted
AuditorSearchView.error | dropped: the failure's kind, the status unavailable says it failed
AuditorSearchView.truncated | fact search truncated
AuditorSearchView.matched | fact search matched
AuditorSearchView.read | fact search read
AuditorSearchView.after_decision | fact search after_decision
AuditorSearchView.limit_reached | fact search limit_reached
AuditorSearchView.not_in_record | fact search not_in_record
AuditorSearchView.readings | dropped: the filings behind the documents, which are counted
AuditorSearchView.text_rules | dropped: the text rules' version, detail of the search
AuditorSearchView.reading_rules | dropped: the reading rules' version, detail of the search
AuditorSearchView.mentions | fact search mentions, with mentions_omitted
AuditorSearchView.mentions_omitted | fact search mentions, with the mentions listed
AuditorSearchView.lookups | nested: its unavailable documents counted
AuditorSearchView.status | fact search status
GoingConcernSearchView.error | dropped: the failure's kind, the status unavailable says it failed
GoingConcernSearchView.truncated | fact search truncated
GoingConcernSearchView.matched | fact search matched
GoingConcernSearchView.read | fact search read
GoingConcernSearchView.after_decision | fact search after_decision
GoingConcernSearchView.limit_reached | fact search limit_reached
GoingConcernSearchView.not_in_record | fact search not_in_record
GoingConcernSearchView.readings | dropped: the filings behind the documents, which are counted
GoingConcernSearchView.text_rules | dropped: the text rules' version, detail of the search
GoingConcernSearchView.reading_rules | dropped: the reading rules' version, detail of the search
GoingConcernSearchView.mentions | fact search mentions, with mentions_omitted
GoingConcernSearchView.mentions_omitted | fact search mentions, with the mentions listed
GoingConcernSearchView.lookups | nested: its unavailable documents counted
GoingConcernSearchView.status | fact search status
GoingConcernSearchView.alleviations_beside | dropped: alleviations beside a doubt, search detail
WarningLookupView.status | fact search unavailable, the lookups listed unavailable
WarningLookupView.filing | dropped: a document the search looked up, counted only
WarningLookupView.accession_no | dropped: a document the search looked up, counted only
WarningLookupView.document | dropped: a document the search looked up, counted only
WarningLookupView.error | dropped: a document the search looked up, counted only
WarningLookupView.not_read | dropped: a document the search looked up, counted only
WarningMentionView.filing | dropped: a mention is counted only, never a fact
WarningMentionView.reason | dropped: a mention is counted only, never a fact
WarningMentionView.quote | dropped: a mention is counted only, never a fact
WarningMentionView.auditor_letter | dropped: a mention is counted only, never a fact
PassageQuoteView.kind | fact quote table, a flag's quote copied whole, others dropped
PassageQuoteView.cik | fact quote table, a flag's quote copied whole, others dropped
PassageQuoteView.accession_no | fact quote table, a flag's quote copied whole, others dropped
PassageQuoteView.document_name | fact quote table, a flag's quote copied whole, others dropped
PassageQuoteView.section_label | fact quote table, a flag's quote copied whole, others dropped
PassageQuoteView.anchor_text | fact quote table, a flag's quote copied whole, others dropped
PassageQuoteView.byte_start | fact quote table, a flag's quote copied whole, others dropped
PassageQuoteView.byte_end | fact quote table, a flag's quote copied whole, others dropped
PassageQuoteView.char_start | fact quote table, a flag's quote copied whole, others dropped
PassageQuoteView.char_end | fact quote table, a flag's quote copied whole, others dropped
AuditorNoteView.text | check against the memo's pinned copy of the note
AuditorNoteView.covers | fact auditor_note covers
AuditorNoteView.facts | nested
NoteFactView.fact | fact auditor_note, the field its value goes to
NoteFactView.value | fact auditor_note business_address, filer_category or filer_forms
NoteFactView.cite | citation of the auditor_note fact
"""
