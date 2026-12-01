"""Regressions for the former fresh28 unsafe PASS; synthetic documents only."""
from dataclasses import replace
from datetime import date
import pytest
import pymupdf
from demo.backend.ocr import read_document
from demo.backend.ocr.base import OcrResult
from demo.backend.rules.doc_check import check_document
from demo.backend.rules.doc_types import DocType
from demo.backend.rules.identity import Identity
from demo.backend.tests.test_document_date_parity import requirement, fact
from demo.backend.engine_adapter import to_engine_documents

BASE=['면접확인서','성명 합성가상','생년월일 2000-05-15','회사명 온잇합성', '발급일자 2026-11-22']

def pdf(path, lines):
    with pymupdf.open() as doc:
        page=doc.new_page(); writer=pymupdf.TextWriter(page.rect);font=pymupdf.Font('cjk')
        for i,line in enumerate(lines): writer.append((60,80+24*i),line,font=font,fontsize=11)
        writer.write_text(page);doc.save(path)
    return path

@pytest.mark.parametrize('event,expected', [
    (None,'NEEDS_REVIEW'), ('면접일 2026-02-30','NEEDS_REVIEW'),
    ('면접일 2026-11-01','PASS'),
    ('면접일 2026-11-01 / 2026-11-02','NEEDS_REVIEW'),
    ('면접일 2026-11-01\n면접일자 2026-11-02','NEEDS_REVIEW'),
    ('면접일 2026-11-01\n면접일자 2026-11-01','PASS'),
])
def test_required_interview_date_text(event,expected,tmp_path,monkeypatch):
    monkeypatch.setenv('ENGINE_V2_OCR','off')
    lines=BASE+(event.splitlines() if event else [])
    ocr=read_document(str(pdf(tmp_path/'synthetic.pdf',lines)),DocType.INTERVIEW_CONFIRMATION)
    result=check_document(requirement(),ocr,None,'pdf')
    assert result.status==expected
    if expected=='NEEDS_REVIEW':
        assert '면접일' not in ocr.fields
        assert result.findings and all(f.severity=='NEEDS_REVIEW' for f in result.findings)

@pytest.mark.parametrize('missing', ['성명','회사명','면접일'])
def test_required_interview_evidence_absent_is_review(missing):
    fields={'성명':'합성가상','회사명':'온잇합성','면접일':'2026-11-01','발급일':'2026-11-22'}
    fields.pop(missing)
    ocr=OcrResult(DocType.INTERVIEW_CONFIRMATION,.95,fields=fields,tier='localocr',engine='pdftext')
    assert check_document(requirement(),ocr).status=='NEEDS_REVIEW'
    converted=to_engine_documents([fact(requirement(),ocr,status='PASS')],[requirement()])[0]
    assert converted.required_evidence_review  # old cached PASS must not create a new PASS

@pytest.mark.parametrize('value', ['2026-02-30','2026-11-01T00:00:00','20261101','garbage'])
def test_invalid_raw_date_never_satisfies_required_evidence(value):
    ocr=OcrResult(DocType.INTERVIEW_CONFIRMATION,.95,fields={'성명':'합성가상','회사명':'온잇합성','면접일':value,'발급일':'2026-11-22'},tier='localocr',engine='pdftext')
    assert check_document(requirement(),ocr).status=='NEEDS_REVIEW'
    assert to_engine_documents([fact(requirement(),ocr)],[requirement()])[0].required_evidence_review


def test_missing_date_does_not_erase_independent_failure():
    ocr=OcrResult(DocType.INTERVIEW_CONFIRMATION,.95,fields={'성명':'타인합성','회사명':'온잇합성','발급일':'2026-11-22'},tier='localocr',engine='pdftext')
    result=check_document(requirement(),ocr,identity=Identity('합성가상',date(2000,5,15)))
    assert result.status=='FAIL' and 'IDENTITY_MISMATCH' in result.codes
    assert any(f.severity=='NEEDS_REVIEW' for f in result.findings)


def test_low_confidence_date_remains_review_and_informational_warning_keeps_pass():
    ocr=OcrResult(DocType.INTERVIEW_CONFIRMATION,.5,fields={'성명':'합성가상','회사명':'온잇합성','면접일':'2026-11-01','발급일':'2026-11-22'},tier='localocr',engine='own')
    assert check_document(requirement(),ocr).status=='NEEDS_REVIEW'
    normal=replace(ocr,confidence=.95,fields={**ocr.fields,'판독경고':'면접시간은 참고 정보입니다.'})
    assert check_document(requirement(),normal).status=='PASS'


def test_wrong_type_preserves_failure():
    ocr=OcrResult(DocType.NHIS_QUALIFICATION,.95,fields={'발급일':'2026-11-22'},tier='localocr',engine='pdftext')
    result=check_document(requirement(),ocr)
    assert result.status=='FAIL' and 'WRONG_DOCUMENT_TYPE' in result.codes

@pytest.mark.parametrize('marker,expected',[('1 / 2','NEEDS_REVIEW'),('1 / 1','PASS'),(None,'PASS')])
def test_bounded_page_evidence(marker,expected,tmp_path,monkeypatch):
    monkeypatch.setenv('ENGINE_V2_OCR','off')
    path=pdf(tmp_path/'pages.pdf',BASE+['면접일 2026-11-01','참고 비율 1 / 2'])
    if marker:
        with pymupdf.open(path) as d:
            d[0].insert_text((510,40),marker,fontsize=12);d.saveIncr()
    ocr=read_document(str(path),DocType.INTERVIEW_CONFIRMATION)
    assert check_document(requirement(),ocr).status==expected
    if expected=='NEEDS_REVIEW':
        assert to_engine_documents([fact(requirement(),ocr,status='PASS')],[requirement()])[0].required_evidence_review

@pytest.mark.parametrize('title',['응시확인서','성적표'])
@pytest.mark.parametrize('extra,expected',[('응시일자 2026-10-15','NEEDS_REVIEW'),('발급일자 2026-11-21','NEEDS_REVIEW'),('응시일자 2026-10-01','PASS')])
def test_exam_conflicting_dates_review(title,extra,expected,tmp_path,monkeypatch):
    monkeypatch.setenv('ENGINE_V2_OCR','off')
    from demo.backend.rules.required_docs import DocRequirement
    req=DocRequirement('certificate_1_exam',DocType.EXAM_CONFIRMATION,'응시확인서',accepted_doc_types=[DocType.EXAM_CONFIRMATION,DocType.EXAM_TRANSCRIPT],required_fields=['응시일'])
    path=pdf(tmp_path/'exam.pdf',[title,'성명 합성가상','시험명 합성시험','응시일자 2026-10-01','발급일자 2026-11-22',extra])
    ocr=read_document(str(path),req.doc_type)
    assert check_document(req,ocr).status==expected


def test_legacy_missing_date_does_not_erase_certain_issue_date_failure():
    ocr=OcrResult(DocType.INTERVIEW_CONFIRMATION,.95,fields={'성명':'합성가상','회사명':'온잇합성','발급일':'2025-01-01'},tier='localocr',engine='pdftext')
    from demo.backend.engine_adapter import engine_check_single_document
    from demo.backend.rules.doc_check import to_engine_spec
    converted=to_engine_documents([fact(requirement(),ocr,status='PASS')],[requirement()])[0]
    assert converted.required_evidence_review and converted.ocr_confidence==.95
    assert 'DOCUMENT_ISSUED_TOO_EARLY' in {f.code.value for f in engine_check_single_document(converted,to_engine_spec(requirement()))}


def test_normal_interview_with_instructions_keeps_pass(tmp_path,monkeypatch):
    monkeypatch.setenv('ENGINE_V2_OCR','off')
    path=pdf(tmp_path/'normal.pdf',BASE+['면접일 2026-11-01','참고: 면접일은 실제 참석한 날을 적습니다.'])
    ocr=read_document(str(path),DocType.INTERVIEW_CONFIRMATION)
    assert ocr.fields['면접일']=='2026-11-01'
    assert check_document(requirement(),ocr).status=='PASS'


# Preserve this module's original parser/policy predicate independently of D10-b.
# The production-default hold is exercised in test_nonresident_text_pdf.
from demo.backend.tests.text_pdf_hold import text_pdf_hold_off  # noqa: F401,E402
import pytest as _d10b_pytest
pytestmark = [*(globals().get("pytestmark", []) if isinstance(globals().get("pytestmark", []), list)
               else [globals()["pytestmark"]]), _d10b_pytest.mark.usefixtures("text_pdf_hold_off")]
