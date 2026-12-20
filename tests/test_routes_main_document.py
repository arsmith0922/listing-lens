"""D94: the main document is the one file a filing's own list types as the filing's form, never
the file the record names. Commit 1 parses no page (D94's ruling 10): each list here is copied by
hand from the recorded header page it names, and each choice is written by hand from the raw rows.
Also the selection's own models: each refuses what it must."""

from __future__ import annotations

from datetime import date

import pytest
from pydantic import ValidationError

from listinglens.core.errors import InputValidationError
from listinglens.domain.filing import _DOCUMENT_NAME, ListedDocument
from listinglens.domain.identifiers import AccessionNumber, Cik
from listinglens.domain.pathway import Pathway
from listinglens.ingestion.endpoints import _DOCUMENT_NAME_PATTERN
from listinglens.routes.document import DocumentChoice, MainDocument, NotRead, main_document
from listinglens.routes.models import CitedFiling
from tests.issuer_support import RECORDED

Row = tuple[int, str, str, str]
D = date.fromisoformat

# Copied by hand from settling_header_aixi_0001213900-23-017726.html (F-1/A No. 2).
XIAO_I: tuple[Row, ...] = (
    (1, "F-1/A", "ff12023a2_xiaoicorp.htm", "REGISTRATION STATEMENT"),
    (2, "EX-1.1", "ff12023a2ex1-1_xiaoicorp.htm", "FORM OF UNDERWRITING AGREEMENT"),
    (3, "EX-FILING FEES", "ff12023a2ex-fee_xiaoicorp.htm", "FILING FEE TABLE"),
    (4, "GRAPHIC", "txiao_logo.jpg", "GRAPHIC"),
    (5, "GRAPHIC", "txiao_logo1.jpg", "GRAPHIC"),
    (6, "GRAPHIC", "tprime_logo.jpg", "GRAPHIC"),
    (7, "GRAPHIC", "tflowchart_001.jpg", "GRAPHIC"),
    (8, "GRAPHIC", "timage_005.jpg", "GRAPHIC"),
    (9, "GRAPHIC", "timage_002.jpg", "GRAPHIC"),
    (10, "GRAPHIC", "tflowchart_0051.jpg", "GRAPHIC"),
    (11, "GRAPHIC", "tflowchart_0052.jpg", "GRAPHIC"),
    (12, "GRAPHIC", "tflowchart_002.jpg", "GRAPHIC"),
    (13, "GRAPHIC", "tflowchart_003.jpg", "GRAPHIC"),
    (14, "GRAPHIC", "tbarchart_001.jpg", "GRAPHIC"),
    (15, "GRAPHIC", "tbarchart_002.jpg", "GRAPHIC"),
    (16, "GRAPHIC", "tbarchart_003.jpg", "GRAPHIC"),
    (17, "GRAPHIC", "tlinechart_001.jpg", "GRAPHIC"),
    (18, "GRAPHIC", "tbarchart_004.jpg", "GRAPHIC"),
    (19, "GRAPHIC", "tbarchart_005.jpg", "GRAPHIC"),
    (20, "GRAPHIC", "tbarchart_006.jpg", "GRAPHIC"),
    (21, "GRAPHIC", "tbarchart_007.jpg", "GRAPHIC"),
    (22, "GRAPHIC", "tbarchart_008.jpg", "GRAPHIC"),
    (23, "GRAPHIC", "tbarchart_009.jpg", "GRAPHIC"),
    (24, "GRAPHIC", "tbarchart_010.jpg", "GRAPHIC"),
    (25, "GRAPHIC", "tbarchart_011.jpg", "GRAPHIC"),
    (26, "GRAPHIC", "tbarchart_012.jpg", "GRAPHIC"),
    (27, "GRAPHIC", "timage_003.jpg", "GRAPHIC"),
)
# Copied by hand from settling_header_agmh_0001213900-17-012457.html (F-1/A No. 7).
AGM_GROUP: tuple[Row, ...] = (
    (1, "F-1/A", "ff12017a7_agmgroup.htm", "AMENDMENT NO. 7 TO FORM F-1"),
    (2, "GRAPHIC", "image001.jpg", "GRAPHIC"),
    (3, "GRAPHIC", "image002.jpg", "GRAPHIC"),
    (4, "GRAPHIC", "image003.jpg", "GRAPHIC"),
    (5, "GRAPHIC", "image004.jpg", "GRAPHIC"),
)
# Copied by hand from settling_header_trans_american_0001683168-24-000829.html (S-1/A No. 4).
TRANS_AMERICAN: tuple[Row, ...] = (
    (1, "S-1/A", "transamaqua_s1a4.htm", "FORM S-1 AMENDMENT 4"),
    (2, "EX-5.1", "transamaqua_ex0501.htm", "LEGAL OPINION OF BUSINESS LEGAL ADVISORS, LLC"),
    (
        3,
        "EX-23.1",
        "transamaqua_ex2301.htm",
        "CONSENT OF INDEPENDENT REGISTERED PUBLIC ACCOUNTING FIRM",
    ),
    (4, "GRAPHIC", "shrimplifecycle.jpg", "GRAPHIC"),
    (5, "GRAPHIC", "image_001.jpg", "GRAPHIC"),
    (6, "GRAPHIC", "image_002.jpg", "GRAPHIC"),
    (7, "GRAPHIC", "image_003.jpg", "GRAPHIC"),
    (8, "GRAPHIC", "image_005.jpg", "GRAPHIC"),
    (9, "GRAPHIC", "image_004.jpg", "GRAPHIC"),
)


def listed(rows: tuple[Row, ...]) -> list[ListedDocument]:
    return [
        ListedDocument(sequence=n, document_type=kind, filename=name, description=text)
        for n, kind, name, text in rows
    ]


def retyped(rows: tuple[Row, ...], sequence: int, kind: str) -> tuple[Row, ...]:
    return tuple((n, kind if n == sequence else k, name, t) for n, k, name, t in rows)


def choice(stem: str, accession: str, form: str, filed: str, **parts: object) -> DocumentChoice:
    """A registration statement chosen, written by hand from its raw row."""
    cik = Cik.parse(RECORDED[stem])
    filing = CitedFiling(
        cik=cik, accession_no=AccessionNumber.parse(accession), form_type=form, filed_date=D(filed)
    )
    return DocumentChoice.model_validate(
        {
            "cik": cik,
            "route": Pathway.TRADITIONAL_IPO,
            "role": "registration_statement",
            "filing": filing,
            **parts,
        }
    )


XIAO_I_NO_2 = choice(
    "aixi",
    "0001213900-23-017726",
    "F-1/A",
    "2023-03-06",
    cutoff=D("2023-03-08"),
    file_number="333-268889",
    named_document="ff12023a2_xiaoicorp.htm",
    effective_on=D("2023-03-08"),
)
AGM_GROUP_NO_7 = choice(
    "agmh",
    "0001213900-17-012457",
    "F-1/A",
    "2017-11-21",
    cutoff=D("2017-11-25"),
    file_number="333-218020",
    named_document="ff12017a7_agmgroup.htm",
    effective_on=D("2017-11-22"),
)
TRANS_AMERICAN_NO_4 = choice(
    "trans_american",
    "0001683168-24-000829",
    "S-1/A",
    "2024-02-09",
    cutoff=D("2024-02-20"),
    file_number="333-274059",
    named_document="transamaqua_s1a4.htm",
    effective_on=D("2024-02-14"),
)
FEE_TABLE = "ff12023a2ex-fee_xiaoicorp.htm"  # sequence 3, the kind of file Hacker's F-1 row names


@pytest.mark.parametrize(
    ("chosen", "rows", "name"),
    [
        (XIAO_I_NO_2, XIAO_I, "ff12023a2_xiaoicorp.htm"),
        (AGM_GROUP_NO_7, AGM_GROUP, "ff12017a7_agmgroup.htm"),
        (TRANS_AMERICAN_NO_4, TRANS_AMERICAN, "transamaqua_s1a4.htm"),
    ],
)
def test_the_main_document_is_the_one_file_typed_as_the_form(
    chosen: DocumentChoice, rows: tuple[Row, ...], name: str
) -> None:
    found = main_document(chosen, listed(rows))
    assert found == MainDocument(choice=chosen, document=name, sequence=1, named_by_record=True)


def test_a_record_naming_an_exhibit_never_moves_the_main_document() -> None:
    trap = DocumentChoice.model_validate({**dict(XIAO_I_NO_2), "named_document": FEE_TABLE})
    found = main_document(trap, listed(XIAO_I))
    assert isinstance(found, MainDocument)
    assert (found.document, found.sequence, found.named_by_record) == (
        "ff12023a2_xiaoicorp.htm",
        1,
        False,
    )


def test_no_file_of_the_form_or_two_of_them_is_not_read_with_the_filing_cited() -> None:
    none_typed = main_document(AGM_GROUP_NO_7, listed(retyped(AGM_GROUP, 1, "F-1")))
    assert none_typed == NotRead(
        cik=AGM_GROUP_NO_7.cik,
        cutoff=AGM_GROUP_NO_7.cutoff,
        reason="no_main_document",
        filing=AGM_GROUP_NO_7.filing,
    )
    assert main_document(AGM_GROUP_NO_7, []) == none_typed
    two = main_document(TRANS_AMERICAN_NO_4, listed(retyped(TRANS_AMERICAN, 2, "S-1/A")))
    assert two == NotRead(
        cik=TRANS_AMERICAN_NO_4.cik,
        cutoff=TRANS_AMERICAN_NO_4.cutoff,
        reason="main_document_ambiguous",
        filing=TRANS_AMERICAN_NO_4.filing,
    )


@pytest.mark.parametrize(
    "rows",
    [
        (*AGM_GROUP, (5, "GRAPHIC", "image005.jpg", "GRAPHIC")),  # a sequence twice
        (*AGM_GROUP, (6, "GRAPHIC", "image004.jpg", "GRAPHIC")),  # a file twice
    ],
)
def test_a_list_that_repeats_a_sequence_or_a_file_is_refused(rows: tuple[Row, ...]) -> None:
    with pytest.raises(InputValidationError) as refused:
        main_document(AGM_GROUP_NO_7, listed(rows))
    assert (refused.value.field, refused.value.value) == ("listed", "0001213900-17-012457")


@pytest.mark.parametrize(
    "update",
    [
        {"route": Pathway.DIRECT_LISTING},
        {"role": "merger_prospectus"},
        {"cik": Cik.parse(1234567)},
        {"role": "final_prospectus", "effective_on": None},
        {"role": "final_prospectus", "effective_on": D("2023-03-07")},
    ],
)
def test_a_choice_refuses_what_the_selection_never_reads(update: dict[str, object]) -> None:
    final = {"role": "final_prospectus", "effective_on": D("2023-03-06")}  # effective the same day
    assert DocumentChoice.model_validate({**dict(XIAO_I_NO_2), **final}).role == "final_prospectus"
    with pytest.raises(InputValidationError) as refused:
        DocumentChoice.model_validate({**dict(XIAO_I_NO_2), **update})
    assert (refused.value.field, refused.value.value) == ("document_choice", "0001213900-23-017726")


def test_not_read_cites_a_filing_only_for_its_two_document_reasons() -> None:
    parts = {"cik": XIAO_I_NO_2.cik, "cutoff": XIAO_I_NO_2.cutoff}
    with pytest.raises(InputValidationError):
        NotRead.model_validate({**parts, "reason": "no_main_document", "filing": None})
    with pytest.raises(InputValidationError):
        NotRead.model_validate({**parts, "reason": "not_settled", "filing": XIAO_I_NO_2.filing})


def test_a_main_document_says_truly_whether_the_record_named_it() -> None:
    with pytest.raises(InputValidationError) as refused:
        MainDocument(choice=XIAO_I_NO_2, document=FEE_TABLE, sequence=3, named_by_record=True)
    assert refused.value.field == "named_by_record"


@pytest.mark.parametrize(
    "parts",
    [
        {"sequence": 0},
        {"document_type": ""},
        {"filename": "../index.htm"},
        {"filename": "a b.htm"},
        {"sequence": True},
    ],
)
def test_a_listed_document_holds_to_its_shape(parts: dict[str, object]) -> None:
    good = {"sequence": 1, "document_type": "F-1", "filename": "f1.htm", "description": None}
    assert ListedDocument.model_validate(good).filename == "f1.htm"
    with pytest.raises(ValidationError):
        ListedDocument.model_validate({**good, **parts})


def test_a_listed_file_name_holds_to_the_shape_ingestion_gives_a_url_part() -> None:
    """domain/ may not import ingestion/, so the shape is copied, and pinned here."""
    copied, given = _DOCUMENT_NAME, "^" + _DOCUMENT_NAME_PATTERN.pattern + "$"
    assert copied == given


@pytest.mark.parametrize("name", ["a/b.htm", "../x.htm", ".x.htm", "a b.htm", ""])
def test_a_listed_file_name_of_another_shape_is_refused(name: str) -> None:
    with pytest.raises(ValidationError):
        ListedDocument(sequence=1, document_type="F-1/A", filename=name, description=None)


@pytest.mark.parametrize("name", ["ff12023a2_xiaoicorp.htm", "d544187df1a.htm"])
def test_a_listed_file_name_of_the_shape_is_kept(name: str) -> None:
    listed = ListedDocument(sequence=1, document_type="F-1/A", filename=name, description=None)
    assert listed.filename == name
