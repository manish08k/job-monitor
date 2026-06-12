"""
core/resume_scorer.py – Lightweight resume ↔ job description skill matcher.
No external ML deps. Returns match_pct (0-100) and missing_skills list.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Master skill vocabulary (normalized lowercase)
_SKILL_VOCAB: list[str] = [
    # Languages
    "python", "java", "c++", "c", "go", "rust", "javascript", "typescript",
    "scala", "kotlin", "swift", "ruby", "r", "matlab", "sql",
    # ML / AI
    "pytorch", "tensorflow", "jax", "keras", "scikit-learn", "hugging face",
    "transformers", "langchain", "langgraph", "llm", "rag", "fine-tuning",
    "lora", "qlora", "peft", "cuda", "triton", "onnx", "mlflow", "ray",
    "faiss", "chromadb", "openai api", "anthropic api",
    # Data
    "spark", "kafka", "airflow", "dbt", "pandas", "numpy", "sql", "postgres",
    "mysql", "redis", "elasticsearch", "snowflake", "bigquery", "databricks",
    # Backend
    "fastapi", "django", "flask", "node.js", "graphql", "rest api",
    "grpc", "microservices", "docker", "kubernetes", "terraform",
    # Frontend
    "react", "vue", "angular", "next.js", "typescript", "html", "css",
    # Cloud
    "aws", "gcp", "azure", "s3", "ec2", "lambda", "cloud run",
    # Tools / Practices
    "git", "github", "ci/cd", "agile", "linux", "bash", "system design",
    "distributed systems", "algorithms", "data structures",
]

_TOKEN_RE = re.compile(r"[\w\.\+#/-]+")


def _tokenize(text: str) -> set[str]:
    tokens = set()
    text = text.lower()
    for tok in _TOKEN_RE.findall(text):
        tokens.add(tok)
    # Multi-word skill detection
    for skill in _SKILL_VOCAB:
        if " " in skill and skill in text:
            tokens.add(skill)
    return tokens


@dataclass
class ScoreResult:
    match_pct: float          # 0.0 – 100.0
    matched_skills: list[str]
    missing_skills: list[str]


def score_resume_against_jd(
    resume_skills: list[str],
    job_description: str,
) -> ScoreResult:
    """
    Compare resume_skills against skills extracted from job_description.
    Returns ScoreResult with match_pct and missing_skills.
    """
    jd_tokens = _tokenize(job_description)
    resume_tokens = _tokenize(" ".join(resume_skills))

    # Find skills mentioned in JD
    jd_skills = [s for s in _SKILL_VOCAB if s in jd_tokens or s in job_description.lower()]

    if not jd_skills:
        return ScoreResult(match_pct=50.0, matched_skills=[], missing_skills=[])

    matched = [s for s in jd_skills if s in resume_tokens or s in " ".join(resume_skills).lower()]
    missing = [s for s in jd_skills if s not in matched]

    match_pct = round(len(matched) / len(jd_skills) * 100, 1)
    return ScoreResult(
        match_pct=match_pct,
        matched_skills=matched,
        missing_skills=missing[:10],   # cap at 10
    )
