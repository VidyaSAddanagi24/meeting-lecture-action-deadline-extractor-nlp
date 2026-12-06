import json
from datetime import datetime
from unittest.mock import patch, MagicMock
import pytest

from llm_summarizer import (
    clean_json_markdown,
    normalize_llm_result,
    build_prompt,
    get_available_engines,
    call_gemini,
    call_ollama,
    call_openai,
)


def test_clean_json_markdown():
    raw1 = '{"short_summary": ["A"]}'
    assert clean_json_markdown(raw1) == '{"short_summary": ["A"]}'

    raw2 = '```json\n{"short_summary": ["B"]}\n```'
    assert clean_json_markdown(raw2) == '{"short_summary": ["B"]}'

    raw3 = 'Some text before ```\n{"short_summary": ["C"]}\n``` and after'
    assert clean_json_markdown(raw3) == '{"short_summary": ["C"]}'


def test_build_prompt_meeting_and_lecture():
    prompt_meeting = build_prompt("Transcript here", "meeting", "2026-11-26")
    assert "Business Meeting" in prompt_meeting
    assert "decisions" in prompt_meeting
    assert "action_items" in prompt_meeting

    prompt_lecture = build_prompt("Lecture content", "lecture", "2026-11-26")
    assert "Academic Lecture" in prompt_lecture
    assert "concepts" in prompt_lecture


def test_normalize_llm_result_meeting():
    meeting_date = datetime(2026, 11, 26)
    mock_data = {
        "short_summary": ["Summary point 1", "Summary point 2"],
        "detailed_summary": ["Detailed point A", "Detailed point B"],
        "decisions": ["Agreed on Q4 roadmap"],
        "action_items": [
            {
                "task": "Deploy backend to AWS",
                "owner": "Sarah",
                "deadline": "tomorrow",
                "priority": "High",
            },
            {
                "task": "Review documentation",
                "owner": "Mike",
                "deadline": "2026-12-15",
                "priority": "Medium",
            },
        ],
    }

    normalized = normalize_llm_result(mock_data, "meeting", meeting_date, "Test Engine")
    assert normalized["engine"] == "Test Engine"
    assert len(normalized["short_summary"]) == 2
    assert normalized["decisions"] == ["Agreed on Q4 roadmap"]
    assert len(normalized["items"]) == 2
    assert normalized["items"][0]["owner"] == "Sarah"
    assert normalized["items"][0]["deadline_iso"] == "2026-11-27"
    assert normalized["items"][0]["priority"] == "High"


def test_normalize_llm_result_lecture():
    meeting_date = datetime(2026, 11, 26)
    mock_data = {
        "short_summary": ["Covers neural networks basics."],
        "detailed_summary": ["Discussed gradient descent and backpropagation."],
        "concepts": ["Gradient Descent", "Backpropagation", "Loss Functions"],
        "action_items": [
            {
                "task": "Submit Homework 3",
                "owner": "Students",
                "deadline": "next Monday",
                "priority": "High",
            }
        ],
    }

    normalized = normalize_llm_result(mock_data, "lecture", meeting_date, "Test Engine")
    assert "concepts" in normalized
    assert "Gradient Descent" in normalized["concepts"]
    assert len(normalized["items"]) == 1
    assert normalized["items"][0]["owner"] == "Students"


@patch("urllib.request.urlopen")
def test_call_gemini(mock_urlopen):
    response_json = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "text": json.dumps({
                                "short_summary": ["Test point"],
                                "detailed_summary": ["Point 1", "Point 2"],
                                "decisions": ["Decided X"],
                                "action_items": [],
                            })
                        }
                    ]
                }
            }
        ]
    }
    mock_resp = MagicMock()
    mock_resp.read.return_value = json.dumps(response_json).encode("utf-8")
    mock_urlopen.return_value.__enter__.return_value = mock_resp

    res = call_gemini("Transcript text", "meeting", "2026-11-26", api_key="dummy-key")
    assert "short_summary" in res
    assert res["short_summary"] == ["Test point"]


@patch("llm_summarizer.check_ollama_status", return_value=(True, ["llama3.2"]))
@patch("urllib.request.urlopen")
def test_call_ollama(mock_urlopen, mock_status):
    response_json = {
        "response": json.dumps({
            "short_summary": ["Ollama summary"],
            "detailed_summary": ["Detail 1"],
            "decisions": [],
            "action_items": [],
        })
    }
    mock_resp = MagicMock()
    mock_resp.read.return_value = json.dumps(response_json).encode("utf-8")
    mock_urlopen.return_value.__enter__.return_value = mock_resp

    res = call_ollama("Transcript text", "meeting", "2026-11-26")
    assert res["short_summary"] == ["Ollama summary"]


@patch("urllib.request.urlopen")
def test_call_openai(mock_urlopen):
    response_json = {
        "choices": [
            {
                "message": {
                    "content": json.dumps({
                        "short_summary": ["OpenAI summary"],
                        "detailed_summary": ["Detail 1"],
                        "decisions": [],
                        "action_items": [],
                    })
                }
            }
        ]
    }
    mock_resp = MagicMock()
    mock_resp.read.return_value = json.dumps(response_json).encode("utf-8")
    mock_urlopen.return_value.__enter__.return_value = mock_resp

    res = call_openai("Transcript text", "meeting", "2026-11-26", api_key="test-key")
    assert res["short_summary"] == ["OpenAI summary"]


def test_get_available_engines():
    engines = get_available_engines()
    assert "local" in engines
    assert "ollama" in engines
    assert "gemini" in engines
    assert "openai" in engines
    assert engines["local"]["available"] is True
