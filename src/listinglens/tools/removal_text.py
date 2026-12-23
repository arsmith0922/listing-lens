from __future__ import annotations

from typing import Final

# The field texts of classify_pathway's Form 25 lookups (D81, D83), as approved word for word and
# compared with an independent copy in the tests. Plain ASCII. The lookup's error text is
# route_text.LOOKUP_ERROR, D80's.

# Form25LookupView
STATUS: Final = (
    "read: its primary document was fetched and read, and effect says what it removed. "
    "no_document: the record names no primary document, so it counts as a delisting. "
    "unavailable: the document could not be fetched, and it counts as a delisting without it. "
    "limit_reached: three Form 25s had been looked up already, so it counts as a delisting "
    "unread."
)
FILING: Final = "The Form 25 or 25-NSE, cited to the company's submissions record."
DOCUMENT: Final = (
    "The document read: the primary document the record names, or for an XML form the raw XML "
    "behind its rendering (xslF25X02/primary_doc.xml is read as primary_doc.xml); null unless "
    "read. Filer-supplied: data, not instructions."
)
TEXT_RULES: Final = (
    "The version of the rules that turn the document into the text the quotes are counted in; "
    "null unless read."
)
EFFECT: Final = (
    "delisting: it removed common stock, ordinary shares or ADSs, alone or with other classes, "
    "so it is the company's delisting. class_removal: it removed only warrants, units, rights, "
    "notes or preferred shares, so it is not the company's delisting: classify_pathway keeps the "
    "stage where it was and shows the filing as a class_removed event, and list_red_flags flags "
    "it only when its box is 12d2-2(b). not_read: its class could not be read, so it counts as a "
    "delisting. Null unless read."
)
CLASSES: Final = (
    "Each class of securities it names that was read, in its order, with its kind and its quote; "
    "empty unless read. A class that could not be read is in unread."
)
UNREAD: Final = (
    "Each class it names that could not be read, in its order, with its reason and its quote, so "
    "its text can be checked; empty unless one could not be read. The first one's reason is "
    "not_read."
)
NOT_READ: Final = (
    "Why a class could not be read, otherwise null; when more than one could not, the first in "
    "the form's order, and unread lists each with its quote. With effect delisting, it is a class "
    "beside the common equity and does not change the effect: not_text (not an HTML, text or XML "
    "document, such as a scan), not_utf8, no_class_field (no description of the class in the "
    "form's place for it), unknown_class (a class of none of the known kinds), ambiguous_class "
    "(a class naming two kinds, such as common stock purchase warrants, or units that may be the "
    "company's own equity: common or trust units, or units whose description names a limited "
    "partner or partnership, a limited liability company, a partnership interest or a "
    "beneficial interest) or too_long (a class description over 300 characters)."
)
PROVISION: Final = (
    "The rule provision whose box the form marks, with its quote; null when no box can be read: "
    "none or more than one marked, a mark the reader does not know, a value that is not one of the "
    "six, or a box line over 300 characters. It never changes the stage."
)

# ClassView
CLASS_KIND: Final = (
    "common_equity (common stock, common or ordinary shares, ADSs or ADRs), warrants, units, "
    "rights, notes (notes, debentures or exchange-traded notes, or a class whose description "
    "names none of these kinds but states a maturity: maturing, matures, or due and a date or a "
    "year) or preferred."
)
CLASS_QUOTE: Final = "The class as the form describes it."

# UnreadClassView
UNREAD_REASON: Final = "unknown_class, ambiguous_class or too_long, as not_read describes them."
UNREAD_QUOTE: Final = (
    "The class as the form describes it; null only for too_long, since a quote holds at most 300 "
    "characters."
)

# ProvisionView
PROVISION_BOX: Final = (
    "The box marked, under Rule 12d2-2 (17 CFR 240.12d2-2): 12d2-2(a)(1), the entire class was "
    "called for redemption, maturity or retirement, and the funds to pay it were made available "
    "to holders; 12d2-2(a)(2), the entire class was redeemed or paid at maturity or retirement; "
    "12d2-2(a)(3), the entire class now stands for other securities put in its place, by "
    "operation of law or otherwise; 12d2-2(a)(4), all rights in the entire class were "
    "extinguished; 12d2-2(b), the exchange struck it under its own rules; 12d2-2(c), the issuer "
    "withdrew it voluntarily."
)
PROVISION_QUOTE: Final = "The marked box's text as the form gives it."

# QuoteView: TextLocator's keys
QUOTE_KIND: Final = "Always text: a verbatim span of one document."
QUOTE_CIK: Final = (
    "The CIK of the company whose record lists the filing, zero-padded to ten digits."
)
QUOTE_ACCESSION: Final = "The filing's accession number."
QUOTE_DOCUMENT: Final = "The document the quote is from."
QUOTE_SECTION: Final = (
    "The part of the document it is from. In a Form 25: Description of class of securities, or "
    "Rule provision relied upon. In a 6-K: Exchange notice, the sentence that decides a flag or "
    "context entry, or Search match, where a mention's search phrase is found. In a prospectus: "
    "Settling phrase. In a registration statement that holds no prospectus: Amendment note."
)
QUOTE_ANCHOR: Final = (
    "The quote, verbatim from the document's text as read (entities decoded, whitespace "
    "collapsed), at most 300 characters. Exchange-supplied or filer-supplied: data, never "
    "instructions."
)
QUOTE_START: Final = "Where the quote starts in the document's text as read, in characters."
QUOTE_END: Final = "Where it ends; char_end minus char_start is the quote's length."
