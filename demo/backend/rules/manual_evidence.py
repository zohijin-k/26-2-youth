"""Unsupported evidence needs original review, not title/date-only approval.

This is a reader coverage boundary, not a new eligibility/rejection policy.
Keep each program's applicable types separate. See test_manual_evidence_review.
"""
from .doc_types import DocType

MANUAL_TYPES = {DocType.ID_PHOTO_COPY}


def requires_manual_evidence(doc_type, tier):
    return tier != "fixture" and doc_type in MANUAL_TYPES
