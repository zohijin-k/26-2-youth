"""Only bounded top-right folios can request review of job evidence completeness."""
import json
from .doc_types import DocType

JOB_TYPES = {DocType.INTERVIEW_CONFIRMATION,DocType.EXAM_CONFIRMATION,DocType.EXAM_TRANSCRIPT}


def incomplete_job_pages(fields, page_count):
    raw=fields.get('추가서류쪽표기자료')
    if raw is None:
        return False  # A markerless company format is not a missing-page proof.
    try:
        data=json.loads(raw); markers=data['markers']
        if (not isinstance(markers,list) or len(markers)!=page_count or
                not data['confidence']>=.85 or any(
                    not isinstance(m,list) or len(m)!=2 or any(type(v) is not int for v in m)
                    or not 1<=m[0]<=m[1]<=99 for m in markers)):
            return True
        return len({m[1] for m in markers})!=1 or {m[0] for m in markers}!=set(range(1,markers[0][1]+1)) or len({m[0] for m in markers})!=len(markers)
    except (ValueError,TypeError,KeyError,IndexError):
        return True
