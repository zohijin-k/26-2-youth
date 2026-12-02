"""Resolution proxies cannot establish a document violation, even after OCR fails."""
from copy import deepcopy
from datetime import date
import json

import pytest

from demo.backend.engine_adapter import engine_models
from demo.backend.ocr.base import OcrResult
from demo.backend.rules.doc_check import check_document, to_engine_document, to_engine_spec
from demo.backend.rules.doc_types import DocType
from demo.backend.rules.required_docs import DocRequirement
from engine.stage1_document_check import run_stage1


def requirement():
    return DocRequirement("certificate_1_exam", DocType.EXAM_CONFIRMATION, "응시 증빙",
                          required_fields=["응시일"], min_issue_date=date(2026, 1, 1))


def reading(quality=.55, *, missing=False, small=False):
    fields = {"성명": "강다온", "생년월일": "1997-06-21", "시험명": "합성 검정",
              "응시일": "2026-10-10", "발급일": "2026-10-15"}
    if missing:
        fields = {"원본이미지크기": json.dumps([{"page": 0, "width": 480, "height": 640}])} if small else {}
    return OcrResult(detected_doc_type=None if missing else DocType.EXAM_CONFIRMATION,
                    confidence=.1 if missing else .95, image_quality=quality,
                    fields=fields, issue_date=None if missing else date(2026, 10, 15),
                    classification_confidence=.99, tier="localocr", engine="own")


@pytest.mark.parametrize("quality", [0., .35, .55])
@pytest.mark.parametrize("missing,small", [(False, False), (True, False), (True, True)])
def test_quality_and_unreadable_fields_are_review_without_invented_violation(quality, missing, small):
    ocr = reading(quality, missing=missing, small=small)
    before = deepcopy(ocr)
    result = check_document(requirement(), ocr, file_format="png")
    assert result.status == "NEEDS_REVIEW"
    assert all(f.severity == "NEEDS_REVIEW" for f in result.findings)
    assert not {"MISSING_REQUIRED_FIELD", "IDENTITY_MISMATCH"} & set(result.codes)
    if small:
        assert "IMAGE_RESOLUTION_TOO_LOW" in result.codes
    else:
        assert "LOW_IMAGE_QUALITY" in result.codes
    assert all("읽을 수 없습니다" not in f.message for f in result.findings)
    assert ocr == before


def test_quality_review_is_preserved_by_final_engine():
    ocr = reading()
    doc = to_engine_document(requirement(), ocr, None, "png")
    applicant = engine_models.Applicant("synthetic", "강다온", date(1997, 6, 21), "전주시", "job_package", None)
    result = run_stage1(applicant, [doc], [to_engine_spec(requirement())])
    assert result.status.value == "NEEDS_REVIEW"
    assert "LOW_IMAGE_QUALITY" in [f.code.value for f in result.findings]


@pytest.mark.parametrize("kind,code", [("type", "WRONG_DOCUMENT_TYPE"),
                                      ("date", "DOCUMENT_ISSUED_TOO_EARLY")])
def test_quality_review_never_erases_independent_violation(kind, code):
    ocr = reading()
    if kind == "type":
        ocr.detected_doc_type = DocType.INTERVIEW_CONFIRMATION
    else:
        ocr.issue_date = date(2025, 12, 20)
        ocr.fields["발급일"] = "2025-12-20"
    result = check_document(requirement(), ocr, file_format="png")
    assert result.status == "FAIL"
    assert any(f.code == code and f.severity == "FAIL" for f in result.findings)
    assert next(f.severity for f in result.findings if f.code == "LOW_IMAGE_QUALITY") == "NEEDS_REVIEW"


def test_tiny_unknown_keeps_independently_observed_missing_pages():
    ocr = reading(.35, missing=True, small=True)
    ocr.fields["독립쪽표기자료"] = json.dumps({"markers": [[1, 2]], "confidence": .99})
    result = check_document(requirement(), ocr, file_format="png")
    assert result.status == "FAIL"
    assert next(f.severity for f in result.findings if f.code == "IMAGE_RESOLUTION_TOO_LOW") == "NEEDS_REVIEW"
    assert next(f.severity for f in result.findings if f.code == "PAGES_INCOMPLETE") == "FAIL"


def test_unopenable_file_retains_separate_failure():
    result = check_document(requirement(), OcrResult(is_encrypted=True), file_format="pdf")
    assert result.status == "FAIL" and result.codes == ["UNREADABLE_FILE"]


def test_readable_normal_image_keeps_pass():
    result = check_document(requirement(), reading(.75), file_format="png")
    assert result.status == "PASS"


@pytest.mark.parametrize("missing_pages", [False, True])
def test_nonreceipt_suffix_fallback_keeps_review_and_independent_fail(tmp_path, missing_pages):
    # Shared orchestration contract, not a claim about a natural OCR output.
    from PIL import Image
    from demo.backend.upload_assessment import assess_upload
    path = tmp_path / "synthetic.png"
    Image.new("RGB", (480, 640), "white").save(path)
    ocr = reading(.35, missing=True, small=True)
    ocr.tier = "none"
    if missing_pages:
        ocr.fields["독립쪽표기자료"] = json.dumps({"markers": [[1, 2]], "confidence": .99})
    req = DocRequirement("custom_receipt", DocType.FARM_BIZ_CERT, "합성 비영수증")
    _, result = assess_upload(path, req, reader=lambda *_: ocr)
    assert result.status == ("FAIL" if missing_pages else "NEEDS_REVIEW")
    assert next(f.severity for f in result.findings if f.code == "IMAGE_RESOLUTION_TOO_LOW") == "NEEDS_REVIEW"
    assert ("PAGES_INCOMPLETE" in result.codes) is missing_pages
    if missing_pages:
        assert next(f.severity for f in result.findings if f.code == "PAGES_INCOMPLETE") == "FAIL"
