"""
tests/test_fingerprint.py – Unit tests for duplicate detection logic.
"""

import pytest
from storage.models import Job


def test_fingerprint_with_job_id():
    fp1 = Job.make_fingerprint("gh_123", "SWE", "NYC", "https://example.com/1")
    fp2 = Job.make_fingerprint("gh_123", "Different Title", "LA", "https://other.com")
    # Same job_id → same fingerprint regardless of other fields
    assert fp1 == fp2


def test_fingerprint_without_job_id():
    fp1 = Job.make_fingerprint(None, "SWE", "NYC", "https://example.com/1")
    fp2 = Job.make_fingerprint(None, "SWE", "NYC", "https://example.com/1")
    assert fp1 == fp2


def test_fingerprint_different_titles():
    fp1 = Job.make_fingerprint(None, "SWE", "NYC", "https://example.com/1")
    fp2 = Job.make_fingerprint(None, "MLE", "NYC", "https://example.com/1")
    assert fp1 != fp2


def test_fingerprint_length():
    fp = Job.make_fingerprint("id_abc", "title", "loc", "url")
    assert len(fp) == 32
