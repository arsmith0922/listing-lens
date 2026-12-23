"""The titles that give a section its kind (D97): each title seen in a recorded or an observed
statement by its rule, near ones that only hold a rule's words, and every other title of the 24
prospectuses read, none of which gets a kind. A title that met two rules would get none. The kind
is told from the whole title, and only the label is cut. The models refuse what does not fit."""

from __future__ import annotations

import re

import pytest

from listinglens.core.errors import InputValidationError
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.statement import AlternatePage, Section, SectionKind, StatementSections
from listinglens.reader import section_words as w

DISCUSSION = "Management\u2019s Discussion and Analysis of Financial Condition and Results of "
GIVEN: dict[SectionKind, tuple[str, ...]] = {
    "summary": ("Prospectus Summary", "Summary"),
    "offering": ("The Offering",),
    "risk_factors": ("Risk Factors",),
    "corporate_structure": (
        "Corporate History and Structure",
        "Our Corporate Structure",
        "Our History and Structure",
        "Our History and Corporate Structure",
        "History and Corporate Structure",
        "Our Corporate History and Structure",
    ),
    "management_discussion": (f"{DISCUSSION}Operations", f"{DISCUSSION}Operation"),
    "principal_shareholders": (
        "Principal Shareholders",
        "Principal Shareholder",
        "Principal Stockholders",
        "Principal and Registered Stockholders",
        "Principal and Selling Shareholders",
        "Principal and Selling Stockholders",
        "Security Ownership of Certain Beneficial Owners and Management",
    ),
    # The second is from general knowledge. No recorded or observed statement has it.
    "underwriting": ("Underwriting", "Underwriting (Conflicts of Interest)"),
    "experts": ("Experts",),
    "financial_statements": (
        "Index to Consolidated Financial Statements",
        "Index to Financial Statements",
        "Index to the Consolidated Financial Statements",
        "Index to Consolidated and Combined Financial Statements",
        "Financial Statements",
    ),
}
NEAR = (
    "Summary of the Offering", "The Offering Price", "Expenses of the Offering",
    "Summary of Risk Factors", "Risk Factors Summary", "Capital Structure", "Corporate History",
    "Our Corporate Structure and Business", "Overview of Management's Discussion and Analysis",
    "Principal Executive Offices", "Selling and Principal Shareholders", "Shareholders",
    "Changes in Security Ownership of Certain Beneficial Owners", "Plan of Distribution",
    "Plan of Distribution and Underwriting", "Underwriters", "Experts and Counsel",
    "Interests of Experts", "Notes to Financial Statements", "Table of Contents", "Cover", "",
    "Index to Financial Statement Schedules", "Financial Statements and Schedules",
)  # fmt: skip
# The 94 other titles of the 24 prospectuses, as the rules compare them.
OTHERS = """
a letter from our co-founder and ceo | a letter from our founders | about this prospectus
additional information | board of directors | business | capitalization
cautionary note regarding forward-looking statements | certain taxation considerations
cautionary statement regarding forward-looking statements | change in accountants
certain cayman islands company considerations | change in registrant's certifying accountant
certain material u.s. federal income tax consequences to non-u.s. holders of our common stock
certain relationships and related party transactions | conventions which apply to this prospectus
certain relationships and related transactions | currencies and exchange rates | definitions
certain relationships and related transactions, and director independence | dilution
description of american depositary shares | description of capital stock | dividend policy
description of ordinary shares | description of securities | description of share capital
description of share capital and articles of association | enforceability of civil liabilities
description of share capital and governing documents | enforcement of civil liabilities
directors, executive officers, promoters and control persons | exchange rate information
disclosure of commission position on indemnification | executive and director compensation
disclosure of commission position on indemnification of securities act liabilities
disclosure regarding forward-looking statements | executive compensation
expenses of the registration | expenses related to this offering
expenses relating to this offering | glossary of oil and gas industry terms
glossary to the cryptoeconomy | implications of being an emerging growth company | industry
industry and market data | industry overview | interests of named experts and counsel
legal matters | letter from daniel ek | management | market and industry data
market price of common stock and other stockholder matters | material income tax consideration
material income tax considerations | material tax considerations
material tax consequences applicable to u.s. holders of our class a ordinary shares
material u.s. federal income tax consequences to non-u.s. holders
note regarding forward-looking statements | ordinary shares and adss eligible for future sale
our corporate information | plan of distribution | post-offering ownership | prc regulation
presentation of financial and other information | private placement | recent developments
quantitative and qualitative disclosures about market risk | registered shareholders | regulation
regulations | regulatory environment and the laws and regulations of hong kong
related party transactions | sale price history of ordinary shares | use of proceeds
sale price history of our capital stock | selected consolidated financial data
securities authorized for issuance under equity compensation plans | selling security holder
selected consolidated and combined financial and other data | shares eligible for future sale
selected consolidated financial and operating data | summary financial data | taxation
selected consolidated financials and other data | tax considerations
selected historical financial information and other data
special note regarding forward-looking statements
summary consolidated financial and operating information
summary consolidated financial and other data
summary consolidated financial data and operating data
trademarks, service marks, copyrights, and tradenames
where you can find additional information | where you can find more information
"""
OTHER = tuple(title.strip() for title in re.split(r"[|\n]", OTHERS.strip()))


@pytest.mark.parametrize(
    ("title", "kind"), [(title, kind) for kind, titles in GIVEN.items() for title in titles]
)
def test_each_title_seen_gets_its_kind(title: str, kind: SectionKind) -> None:
    assert w.kind_of(title) == w.kind_of(title.upper()) == kind


@pytest.mark.parametrize("title", NEAR)
def test_a_title_that_only_holds_the_words_gets_no_kind(title: str) -> None:
    assert w.kind_of(title) is None


def test_the_94_other_titles_get_no_kind() -> None:
    assert len(OTHER) == len(set(OTHER)) == 94
    assert {title: w.kind_of(title) for title in OTHER if w.kind_of(title)} == {}


def test_no_title_meets_two_rules_and_one_that_did_would_get_no_kind(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    given = [title for titles in GIVEN.values() for title in titles]
    met = {t: [k for k, rule in w.KINDS if rule.fullmatch(w.plain(t))] for t in (*given, *OTHER)}
    assert [title for title, kinds in met.items() if len(kinds) > 1] == []
    assert {kind for kind, _ in w.KINDS} == set(GIVEN) and len(w.KINDS) == len(GIVEN)
    monkeypatch.setattr(w, "KINDS", (*w.KINDS, ("experts", re.compile("summary"))))
    assert w.kind_of("Summary") is None and w.kind_of("Prospectus Summary") == "summary"


@pytest.mark.parametrize(
    "title",
    ["MANAGEMENT'S DISCUSSION AND ANALYSIS", "Management\u2019s Discussion and Analysis.",
     "Management\u2018s Discussion and Analysis:", " Management's\n Discussion\tand  Analysis ;",
     "Management's Discussion and Analysis . . . . ,"],
)  # fmt: skip
def test_case_curly_quotes_spaces_and_end_punctuation_are_ignored(title: str) -> None:
    assert w.plain(title) == "management's discussion and analysis"
    assert w.kind_of(title) == "management_discussion"


def test_nothing_else_is_forgiven() -> None:
    for title in ("(Experts)", "- Experts", "Experts 12", "Experts?", "Expert", "Ex perts"):
        assert w.kind_of(title) is None, title


def test_a_label_is_the_title_s_own_words_cut_at_120_characters() -> None:
    assert w.label_of(" Use \n of\tProceeds. ") == "Use of Proceeds."
    assert w.label_of("x" * 120) == "x" * 120 and w.label_of("x" * 121) == "x" * 120
    assert w.label_of("x" * 119 + " more") == "x" * 119


ACC = AccessionNumber.parse("0001234567-26-000002")
COVER = Section(label="Cover", kind="cover", byte_start=0, byte_end=10)
LAST = Section(
    label="Financial Statements", kind="financial_statements", byte_start=10, byte_end=30
)
READ = StatementSections(
    cik=Cik.parse(1234567), accession_no=ACC, document_name="f1.htm", document_size=30,
    text_rules="1", reading_rules="1", sections=(COVER, LAST), alternate_page=None,
    ends_at_financial_statements=True, not_read=None,
)  # fmt: skip
PAGE = AlternatePage(byte_start=10, words="[Alternate Page")
NO_KIND = LAST.model_copy(update={"kind": None})


@pytest.mark.parametrize(
    "change",
    [
        {"not_read": "contents_broken"}, {"sections": (), "ends_at_financial_statements": False},
        {"document_size": 31}, {"sections": (LAST,)}, {"sections": (COVER, COVER, LAST)},
        {"sections": (COVER, LAST.model_copy(update={"byte_start": 11}))},
        {"sections": (COVER.model_copy(update={"kind": None}), LAST)},
        {"sections": (COVER, NO_KIND.model_copy(update={"kind": "cover"})),
         "ends_at_financial_statements": False},
        {"ends_at_financial_statements": False}, {"sections": (COVER, NO_KIND)},
        {"alternate_page": PAGE.model_copy(update={"byte_start": 9})},
        {"alternate_page": PAGE.model_copy(update={"byte_start": 30})},
        {"sections": (), "ends_at_financial_statements": False, "not_read": "not_html",
         "alternate_page": PAGE},
    ],
)  # fmt: skip
def test_the_sections_of_a_document_refuse_what_does_not_fit(change: dict[str, object]) -> None:
    assert StatementSections.model_validate(dict(READ) | {"alternate_page": PAGE})
    with pytest.raises(InputValidationError):
        StatementSections.model_validate(dict(READ) | change)


@pytest.mark.parametrize(
    "change",
    [{"label": " "}, {"label": "x" * 121}, {"byte_start": -1}, {"byte_end": 10}, {"byte_end": 9}],
)
def test_a_section_and_a_mark_refuse_what_does_not_fit(change: dict[str, object]) -> None:
    assert Section.model_validate(dict(LAST) | {"label": "x" * 120})
    with pytest.raises(InputValidationError):
        Section.model_validate(dict(LAST) | change)
    with pytest.raises(InputValidationError):
        AlternatePage(byte_start=10, words=" ")
