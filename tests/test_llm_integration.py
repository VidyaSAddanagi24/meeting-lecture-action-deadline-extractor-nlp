import json
from unittest.mock import patch
import pytest

from app import app


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


def test_api_engines_endpoint(client):
    res = client.get("/api/engines")
    assert res.status_code == 200
    data = res.get_json()
    assert "local" in data
    assert "ollama" in data
    assert "gemini" in data
    assert "openai" in data
    assert data["local"]["available"] is True


def test_home_page_renders_engine_options(client):
    res = client.get("/")
    assert res.status_code == 200
    html = res.data.decode("utf-8")
    assert "llm_engine" in html
    assert "Local Rules (spaCy)" in html
    assert "Ollama Local LLM" in html
    assert "Google Gemini" in html


def test_process_with_local_rules(client):
    res = client.post(
        "/process",
        data={
            "mode": "meeting",
            "meeting_date": "2026-11-26",
            "llm_engine": "local",
            "transcript": "We decided to launch on Friday. John will send the report tomorrow.",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    html = res.data.decode("utf-8")
    assert "Local Rules (spaCy)" in html
    assert "John" in html


@patch("app.call_gemini")
def test_process_with_gemini_success(mock_gemini, client):
    mock_gemini.return_value = {
        "short_summary": ["Executive summary from Gemini."],
        "detailed_summary": ["Key discussion 1", "Key discussion 2"],
        "decisions": ["Approved budget"],
        "action_items": [
            {
                "task": "Deploy staging server",
                "owner": "Alex",
                "deadline": "2026-12-01",
                "priority": "High",
            }
        ],
    }

    res = client.post(
        "/process",
        data={
            "mode": "meeting",
            "meeting_date": "2026-11-26",
            "llm_engine": "gemini",
            "api_key": "fake-gemini-key",
            "transcript": "Meeting content here",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    html = res.data.decode("utf-8")
    assert "Gemini (1.5 Flash)" in html
    assert "Executive summary from Gemini." in html
    assert "Approved budget" in html
    assert "Alex" in html


@patch("app.call_gemini")
def test_process_with_gemini_fallback_on_error(mock_gemini, client):
    mock_gemini.side_effect = Exception("API quota exceeded")

    res = client.post(
        "/process",
        data={
            "mode": "meeting",
            "meeting_date": "2026-11-26",
            "llm_engine": "gemini",
            "api_key": "fake-gemini-key",
            "transcript": "We decided to ship next week. Sarah will prepare the documentation.",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    html = res.data.decode("utf-8")
    # Verified fallback to local rules with clear warning
    assert "Local Rules (spaCy)" in html
    assert "API quota exceeded" in html
    assert "Sarah" in html
