from __future__ import annotations

from collections.abc import Sequence

from listinglens.flags import forms as ff
from listinglens.flags.models import AUDITOR_KINDS, AuditorNote, Flag, NoteFact
from listinglens.issuer.models import IssuerStructure

# The note beside auditor-change flags (D87, plan ruling 7), pure, from the D77 facts the layer
# already takes. It is set when an auditor change is flagged (an 8-K item 4.01 or a 6-K's report,
# in the window or before it) and the record shows a business address coded F4 (China) or K3
# (Hong Kong), in either of its two place fields, or foreign-issuer forms as of the cutoff with a
# filer category part Non-accelerated filer. It names each fact it rests on, and it changes no
# flag, count, severity or score: nothing reads it.


def _address(facts: IssuerStructure) -> NoteFact | None:
    place = facts.business_address
    codes = () if place is None else (place.state_or_country, place.country_code)
    code = next((code for code in codes if code in ff.CHINA_CODES), None)
    return None if code is None else NoteFact(fact="business_address", value=code, filing=None)


def _category(facts: IssuerStructure) -> tuple[NoteFact, ...]:
    forms = facts.filer_forms
    foreign = forms.files_as == "foreign_issuer_forms" and forms.deciding is not None
    if not foreign or ff.NON_ACCELERATED not in facts.filer_category:
        return ()
    return (
        NoteFact(fact="filer_category", value=ff.NON_ACCELERATED, filing=None),
        NoteFact(fact="filer_forms", value=forms.files_as, filing=forms.deciding),
    )


def auditor_note(facts: IssuerStructure, flags: Sequence[Flag]) -> AuditorNote | None:
    """The note, or None when no auditor change is flagged or the record marks nothing."""
    covers = sum(flag.kind in AUDITOR_KINDS for flag in flags)
    address = _address(facts)
    found = ((address,) if address is not None else ()) + _category(facts)
    if not covers or not found:
        return None
    return AuditorNote(covers=covers, facts=found)
