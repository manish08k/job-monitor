"""
tests/test_filters.py – Unit tests for role and location filters.
"""

import pytest
from core.filters import job_passes_filters, matches_location, matches_role

ROLE_FILTERS = [
    "Software Engineer", "SDE", "Machine Learning", "AI Engineer",
    "Data Scientist", "Intern", "New Grad", "Quant",
]
LOC_FILTERS = ["USA", "United States", "India", "Remote"]


def test_role_match_exact():
    assert matches_role("Software Engineer", ROLE_FILTERS)


def test_role_match_substring():
    assert matches_role("Senior Machine Learning Engineer", ROLE_FILTERS)


def test_role_no_match():
    assert not matches_role("Marketing Manager", ROLE_FILTERS)


def test_role_case_insensitive():
    assert matches_role("AI engineer", ROLE_FILTERS)


def test_location_remote():
    assert matches_location("Remote / Anywhere", LOC_FILTERS)
    assert matches_location("Remote", LOC_FILTERS)
    assert matches_location("Worldwide", LOC_FILTERS)


def test_location_usa():
    assert matches_location("San Francisco, USA", LOC_FILTERS)
    assert matches_location("New York, United States", LOC_FILTERS)


def test_location_india():
    assert matches_location("Bangalore, India", LOC_FILTERS)


def test_location_empty():
    # Empty location passes (unknown = allow)
    assert matches_location("", LOC_FILTERS)


def test_location_no_match():
    assert not matches_location("Berlin, Germany", LOC_FILTERS)


def test_full_pass():
    assert job_passes_filters("ML Engineer Intern", "Remote", ROLE_FILTERS, LOC_FILTERS)


def test_full_fail_role():
    assert not job_passes_filters("DevOps Manager", "USA", ROLE_FILTERS, LOC_FILTERS)


def test_full_fail_location():
    assert not job_passes_filters("Software Engineer", "London, UK", ROLE_FILTERS, LOC_FILTERS)
