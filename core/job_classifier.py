"""
core/job_classifier.py – Classify job titles into JobCategory enum.
Uses keyword scoring — no ML dependency, runs in microseconds.
"""

from __future__ import annotations

import re
from functools import lru_cache

from storage.models import JobCategory

# (category, keywords_that_bump_score)
_RULES: list[tuple[JobCategory, list[str]]] = [
    (JobCategory.INTERNSHIP, [
        "intern", "internship", "co-op", "coop", "summer student",
        "undergraduate research", "student researcher",
    ]),
    (JobCategory.NEW_GRAD, [
        "new grad", "new graduate", "university grad", "entry level",
        "associate engineer", "junior engineer", "recent graduate",
        "campus hire", "0-1 year", "0-2 year",
    ]),
    (JobCategory.GENAI, [
        "genai", "gen ai", "generative ai", "large language model", "llm",
        "foundation model", "prompt engineer", "rag", "retrieval augmented",
        "diffusion model", "multimodal",
    ]),
    (JobCategory.AI_ML, [
        "machine learning", "ml engineer", "ai engineer", "deep learning",
        "nlp", "computer vision", "reinforcement learning", "applied scientist",
        "research scientist", "data scientist", "research engineer",
        "neural network", "model training", "mlops", "feature engineering",
    ]),
    (JobCategory.QUANT, [
        "quantitative", "quant researcher", "quant developer", "quant trader",
        "algorithmic trading", "systematic trading", "hft", "high frequency",
        "statistical arbitrage", "trading systems",
    ]),
    (JobCategory.SECURITY, [
        "security engineer", "security researcher", "penetration test",
        "red team", "blue team", "soc analyst", "vulnerability", "appsec",
        "cloud security", "devsecops", "cryptography", "threat intelligence",
    ]),
    (JobCategory.DEVOPS, [
        "devops", "site reliability", "sre", "platform engineer",
        "infrastructure engineer", "cloud engineer", "kubernetes", "terraform",
        "ci/cd", "release engineer", "systems engineer",
    ]),
    (JobCategory.DATA_ENGINEERING, [
        "data engineer", "data platform", "etl", "data pipeline",
        "analytics engineer", "bi engineer", "data infrastructure",
        "spark", "kafka", "airflow", "dbt",
    ]),
    (JobCategory.SOFTWARE_ENGINEERING, [
        "software engineer", "sde", "swe", "backend engineer",
        "frontend engineer", "full stack", "fullstack", "mobile engineer",
        "ios engineer", "android engineer", "embedded engineer",
        "systems engineer", "developer",
    ]),
]

_CACHE: dict[str, JobCategory] = {}


def classify_job(title: str) -> JobCategory:
    """Return the best-matching JobCategory for a job title."""
    key = title.lower().strip()
    if key in _CACHE:
        return _CACHE[key]

    scores: dict[JobCategory, int] = {}
    for category, keywords in _RULES:
        score = 0
        for kw in keywords:
            if kw in key:
                score += 2 if len(kw) > 10 else 1
        if score:
            scores[category] = score

    if not scores:
        result = JobCategory.OTHER
    else:
        result = max(scores, key=lambda c: scores[c])

    # Intern/new_grad always takes precedence when detected
    if JobCategory.INTERNSHIP in scores:
        result = JobCategory.INTERNSHIP
    elif JobCategory.NEW_GRAD in scores and result not in (JobCategory.INTERNSHIP,):
        result = JobCategory.NEW_GRAD

    _CACHE[key] = result
    return result
