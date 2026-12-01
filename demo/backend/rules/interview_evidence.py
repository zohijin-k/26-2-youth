"""Youth interview evidence, shared by upload and stored-document reuse.

The former fresh28 missing-date counterexample had a warning and .9 confidence
but no finding, so it became PASS. Warnings remain diagnostic text: only these
required evidence failures request review. This is not an agency rejection rule.
See test_interview_required_evidence.py and test_interview_api_consistency.py.
"""
from .document_dates import document_date

REQUIRED_FIELDS = ("성명", "회사명", "면접일")


def review_fields(fields) -> list[tuple[str, str]]:
    missing = [(name, "missing") for name in REQUIRED_FIELDS[:2]
               if not str(fields.get(name) or "").strip()]
    failed = {name.strip() for name in str(fields.get("판독검증실패") or "").split(",")}
    if "interview_date_unambiguous" in failed:
        missing.append(("면접일", "ambiguous"))
    elif "interview_date_valid" in failed or (
            fields.get("면접일") and document_date(fields, "interview_date") is None):
        missing.append(("면접일", "invalid"))
    elif document_date(fields, "interview_date") is None:
        missing.append(("면접일", "missing"))
    return missing
