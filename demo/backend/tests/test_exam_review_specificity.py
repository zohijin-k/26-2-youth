"""Only observed missing/ambiguous evidence determines exam review tasks."""
from copy import deepcopy
from datetime import date

import pytest

from demo.backend.ocr.base import OcrResult
from demo.backend.rules.doc_check import check_document
from demo.backend.rules.doc_types import DocType
from demo.backend.rules.required_docs import DocRequirement


@pytest.mark.parametrize("kind", [DocType.EXAM_CONFIRMATION, DocType.EXAM_TRANSCRIPT])
@pytest.mark.parametrize("engine,tier", [("pdftext", "localocr"), ("own", "localocr")])
@pytest.mark.parametrize("missing,failures,expected", [
    (None, "exam_date_found, exam_date_invalid", ["응시일"]),
    (None, "exam_date_ambiguous", ["응시일"]),
    (None, "issue_date_invalid", ["발급일"]),
    (None, "issue_date_ambiguous", ["발급일"]),
    ("성명", "name_found", ["성명"]),
    ("성명", "exam_date_invalid, issue_date_ambiguous", ["성명", "응시일", "발급일"]),
])
def test_exam_review_names_only_observed_uncertain_fields(kind, engine, tier, missing, failures, expected):
    fields = {"성명": "강다온", "생년월일": "1997-06-21", "시험명": "합성평가시험",
              "응시일": "2026-10-11", "발급일": "2026-10-15", "판독검증실패": failures}
    if missing:
        fields.pop(missing)
    ocr = OcrResult(detected_doc_type=kind, confidence=.9, image_quality=1., tier=tier,
                    engine=engine, fields=fields, issue_date=date(2026, 10, 15))
    before = deepcopy(ocr)
    req = DocRequirement(slot_key="certificate_1_exam", doc_type=DocType.EXAM_CONFIRMATION,
                         accepted_doc_types=[DocType.EXAM_CONFIRMATION, DocType.EXAM_TRANSCRIPT],
                         label="응시 증빙", required_fields=["응시일"], check_declared_date=False)
    result = check_document(req, ocr, None, "pdf")
    causes = [f for f in result.findings if f.code == "REQUIRED_FIELD_UNREADABLE"]
    assert result.status == "NEEDS_REVIEW"
    assert len(causes) == len(expected)
    for finding, name in zip(causes, expected):
        assert name in finding.message
        assert name in finding.how_to_fix
        assert finding.severity == "NEEDS_REVIEW"
        assert all(other not in finding.message + finding.how_to_fix
                   for other in {"성명", "응시일", "발급일"} - {name})
    assert ocr == before


def test_exam_complete_read_does_not_add_review_tasks():
    fields = {"성명": "강다온", "응시일": "2026-10-11", "발급일": "2026-10-15"}
    ocr = OcrResult(detected_doc_type=DocType.EXAM_TRANSCRIPT, confidence=.95,
                    image_quality=1., tier="localocr", engine="own", fields=fields,
                    issue_date=date(2026, 10, 15))
    req = DocRequirement(slot_key="certificate_1_exam", doc_type=DocType.EXAM_TRANSCRIPT,
                         label="성적표", required_fields=["응시일"], check_declared_date=False)
    result = check_document(req, ocr, None, "png")
    assert result.status == "PASS"
    assert "REQUIRED_FIELD_UNREADABLE" not in result.codes


def test_exam_specific_review_keeps_independently_confirmed_failure():
    fields = {"성명": "강다온", "발급일": "2026-10-14", "판독검증실패": "exam_date_invalid"}
    ocr = OcrResult(detected_doc_type=DocType.EXAM_TRANSCRIPT, confidence=.95,
                    image_quality=1., tier="localocr", engine="own", fields=fields,
                    issue_date=date(2026, 10, 14))
    req = DocRequirement(slot_key="certificate_1_exam", doc_type=DocType.EXAM_TRANSCRIPT,
                         label="성적표", required_fields=["응시일"])
    result = check_document(req, ocr, date(2026, 10, 15), "png")
    assert result.status == "FAIL"
    assert "DECLARED_DATE_MISMATCH" in result.codes
    assert any(f.code == "REQUIRED_FIELD_UNREADABLE" and "응시일" in f.message
               for f in result.findings)
