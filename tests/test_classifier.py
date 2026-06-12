"""tests/test_classifier.py – Job title classification tests."""
import pytest
from core.job_classifier import classify_job
from storage.models import JobCategory

def test_intern():
    assert classify_job("Software Engineering Intern") == JobCategory.INTERNSHIP
    assert classify_job("Summer ML Internship 2024") == JobCategory.INTERNSHIP

def test_new_grad():
    assert classify_job("New Grad Software Engineer") == JobCategory.NEW_GRAD
    assert classify_job("University Graduate – SWE") == JobCategory.NEW_GRAD

def test_genai():
    assert classify_job("LLM Engineer – GenAI Platform") == JobCategory.GENAI
    assert classify_job("Generative AI Research Engineer") == JobCategory.GENAI

def test_aiml():
    assert classify_job("Machine Learning Engineer") == JobCategory.AI_ML
    assert classify_job("Applied Scientist – NLP") == JobCategory.AI_ML

def test_quant():
    assert classify_job("Quantitative Researcher") == JobCategory.QUANT
    assert classify_job("HFT Systems Developer") == JobCategory.QUANT

def test_swe():
    assert classify_job("Senior Software Engineer") == JobCategory.SOFTWARE_ENGINEERING
    assert classify_job("Backend SDE II") == JobCategory.SOFTWARE_ENGINEERING

def test_intern_beats_ai():
    # Internship tag should win even when ML is in title
    assert classify_job("Machine Learning Intern") == JobCategory.INTERNSHIP
