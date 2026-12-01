"""Response-only qualification of historical generic automatic source conclusions."""
from copy import deepcopy
import pytest
from sqlmodel import select
from demo.backend import models
from demo.backend.tests.test_generic_officer import client, submitted, review_path


@pytest.mark.parametrize('confidence,status,expected', [(None, 'PASS', 'NEEDS_REVIEW'),
    (.6, 'PASS', 'NEEDS_REVIEW'), (.99, 'PASS', 'PASS'), (None, 'FAIL', 'FAIL')])
def test_historical_automatic_criterion_requires_verified_source(client, monkeypatch, confidence, status, expected):
    posting, application, document = submitted(client, monkeypatch)
    with models.get_session() as session:
        source = session.get(models.Document, document['document_id'])
        source.file_format = 'png'
        source.ocr_json = {'tier': 'own', 'engine': 'own', 'confidence': confidence,
                           'fields': {'취업일': '2020-01-01'}}
        source.stage1_status = status
        snapshot = session.get(models.ProgramApplicationSnapshot, application['id'])
        snapshot.snapshot_json = {**snapshot.snapshot_json, 'criteria': [
            {'id': 'historical', 'type': 'date', 'label': '기준일', 'values': {}}]}
        review = session.exec(select(models.Review).where(models.Review.application_id == application['id'])).one()
        review.review_payload_json = {**review.review_payload_json, 'criteria_results': [{'id': 'historical',
            'status': status, 'basis': '저장된 판독 근거', 'source_document_ids': [source.id]}]}
        session.add(source); session.add(snapshot); session.add(review); session.commit()
        session.refresh(review)
        before = deepcopy(review.model_dump())
    detail = client.get(review_path(posting, application)).json()
    criterion = detail['criteria'][0]
    assert criterion['result'] == expected
    assert criterion['requires_check'] == (expected != 'PASS')
    if expected == 'NEEDS_REVIEW':
        assert criterion['stored_result'] == 'PASS'
        assert criterion['unverified_ocr_source']
        assert '원본' in criterion['basis']
        assert detail['checks']['required_checklist_ids'] == ['historical']
    with models.get_session() as session:
        after = session.exec(select(models.Review).where(models.Review.application_id == application['id'])).one()
        assert after.model_dump() == before
