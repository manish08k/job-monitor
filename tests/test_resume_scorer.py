"""tests/test_resume_scorer.py – Resume scoring tests."""
from core.resume_scorer import score_resume_against_jd

def test_perfect_match():
    jd = "We need Python, FastAPI, PyTorch, Docker, AWS, and Redis."
    skills = ["python", "fastapi", "pytorch", "docker", "aws", "redis"]
    result = score_resume_against_jd(skills, jd)
    assert result.match_pct >= 80.0
    assert result.missing_skills == [] or len(result.missing_skills) < 2

def test_zero_match():
    jd = "Requires Swift, Objective-C, and Xcode for iOS development."
    skills = ["cobol", "fortran"]
    result = score_resume_against_jd(skills, jd)
    assert result.match_pct < 50.0

def test_partial_match():
    jd = "Python, PyTorch, Kubernetes, Terraform, Go, Rust"
    skills = ["python", "pytorch"]
    result = score_resume_against_jd(skills, jd)
    assert 0 < result.match_pct < 100
    assert "go" in result.missing_skills or "rust" in result.missing_skills
