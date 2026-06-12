"""
core/filters.py – Role and location matching helpers.
"""

from __future__ import annotations


def matches_role(title: str, role_filters: list[str]) -> bool:
    """Return True if job title matches any configured role filter."""
    title_lower = title.lower()
    return any(r.lower() in title_lower for r in role_filters)


def matches_location(location: str, location_filters: list[str]) -> bool:
    """Return True if location matches any configured location filter.

    Also returns True when location is empty / 'Remote' / 'Anywhere'.
    """
    if not location:
        return True
    loc_lower = location.lower()
    if any(k in loc_lower for k in ("remote", "anywhere", "worldwide")):
        return True
    return any(f.lower() in loc_lower for f in location_filters)


def job_passes_filters(title: str, location: str,
                       role_filters: list[str],
                       location_filters: list[str]) -> bool:
    return matches_role(title, role_filters) and matches_location(location, location_filters)
