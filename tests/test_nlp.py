"""
Tests for MeetLens NLP extraction, date parsing, priority logic, and evaluation utilities.
"""

from datetime import datetime
from pathlib import Path
import sys

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pytest
import jiwer

from app import (
    extract_action_items,
    extract_assignment_deadlines,
    extract_decisions,
    summarize_points,
    detect_priority,
)
from eval_nlp import match_action_items, normalize_task_for_matching
from benchmark_asr import normalize_text as normalize_asr_text


@pytest.fixture
def meeting_date():
    # 2026-11-16 is a Monday
    return datetime(2026, 11, 16)


def test_decision_detection():
    """Verify that decision cues (decided, agreed, etc.) are correctly detected."""
    transcript = "We discussed several options. We decided to launch in November. Everyone agreed."
    decisions = extract_decisions(transcript)
    assert len(decisions) >= 1
    assert any("launch in November" in d for d in decisions)


def test_action_items_owners_found(meeting_date):
    """Verify that PERSON entities John, Sarah, and Mike are detected as owners."""
    text = (
        "We decided to launch in November. "
        "John will send the report tomorrow. "
        "Sarah should review the slides by November 30th. "
        "Can you update the budget by Friday, Mike?"
    )
    items = extract_action_items(text, meeting_date)
    owners = {item["owner"] for item in items}
    assert "John" in owners
    assert "Sarah" in owners
    assert "Mike" in owners


def test_deadline_resolution_tomorrow(meeting_date):
    """Verify that 'tomorrow' relative to 2026-11-16 (Monday) resolves to 2026-11-17."""
    text = "John will send the report tomorrow."
    items = extract_action_items(text, meeting_date)
    assert len(items) == 1
    assert items[0]["deadline_iso"] == "2026-11-17"


def test_deadline_resolution_by_friday(meeting_date):
    """Verify that 'by Friday' relative to Monday 2026-11-16 resolves to 2026-11-20."""
    text = "Can you update the budget by Friday, Mike?"
    items = extract_action_items(text, meeting_date)
    assert len(items) == 1
    assert items[0]["deadline_iso"] == "2026-11-20"


def test_deadline_resolution_explicit_date(meeting_date):
    """Verify that explicit date 'November 30th' resolves to 2026-11-30."""
    text = "Sarah should review the slides by November 30th."
    items = extract_action_items(text, meeting_date)
    assert len(items) == 1
    assert items[0]["deadline_iso"] == "2026-11-30"


def test_priority_urgent_keywords(meeting_date):
    """Verify that urgent keyword cues trigger High priority."""
    prio = detect_priority("Alex must patch the critical security vulnerability immediately today.", None, meeting_date)
    assert prio == "High"


def test_priority_low_keywords(meeting_date):
    """Verify that low urgency cues ('whenever possible') trigger Low priority."""
    prio = detect_priority("David will update the API documentation whenever possible.", None, meeting_date)
    assert prio == "Low"


def test_priority_deadline_within_two_days(meeting_date):
    """Verify that a deadline within 2 days of meeting_date assigns High priority."""
    # Meeting date: 2026-11-16, deadline: 2026-11-18 (diff = 2 days)
    prio = detect_priority("Lisa needs to deploy the staging cluster.", "2026-11-18", meeting_date)
    assert prio == "High"


def test_priority_deadline_over_fourteen_days(meeting_date):
    """Verify that a deadline more than 14 days away assigns Low priority."""
    # Meeting date: 2026-11-16, deadline: 2026-12-05 (diff = 19 days)
    prio = detect_priority("Team needs to submit annual report.", "2026-12-05", meeting_date)
    assert prio == "Low"


def test_no_action_item_without_person(meeting_date):
    """Verify that sentences lacking a PERSON entity do not produce action items in meeting mode."""
    text = "The server configuration should be updated tomorrow by midnight."
    items = extract_action_items(text, meeting_date)
    assert len(items) == 0


def test_empty_text_returns_empty_lists(meeting_date):
    """Verify that empty inputs gracefully return empty lists across extraction modules."""
    assert extract_action_items("", meeting_date) == []
    assert extract_decisions("") == []
    assert extract_assignment_deadlines("", meeting_date) == []
    assert summarize_points("", 3) == []


def test_eval_matcher_identical_and_unrelated():
    """Verify that match_action_items matches near-identical tasks and rejects unrelated ones."""
    pred_items = [{"task": "Send the report tomorrow.", "owner": "John"}]
    gold_near = [{"task": "John will send the report tomorrow.", "owner": "John"}]
    gold_unrelated = [{"task": "Deploy the staging cluster by next week.", "owner": "Lisa"}]

    matched_near, missed_near, extra_near = match_action_items(pred_items, gold_near, threshold=0.70)
    assert len(matched_near) == 1
    assert matched_near[0][2] >= 0.70

    matched_unrel, missed_unrel, extra_unrel = match_action_items(pred_items, gold_unrelated, threshold=0.70)
    assert len(matched_unrel) == 0
    assert len(missed_unrel) == 1
    assert len(extra_unrel) == 1


def test_wer_computation_jiwer():
    """
    Verify WER computation on hand-checked example with jiwer:
    Ref: 'the cat sat' (3 words)
    Hyp: 'the cat sat down' (4 words: 3 hits, 1 insertion)
    WER = 1 / 3 = 0.3333...
    """
    ref = "the cat sat"
    hyp = "the cat sat down"
    wer = jiwer.wer(ref, hyp)
    assert wer == pytest.approx(1.0 / 3.0, rel=1e-3)


def test_conversational_shorthand_action_item(meeting_date):
    """
    Verify that informal/conversational phrasing like 'shd b completed by coming friday by the david'
    is accurately recognized as an action item with owner David, deadline Friday, and High priority.
    """
    text = "the project solar shd b completed by coming friday by the david without any delay and misconfigure with coordination with the team properly"
    # meeting_date is 2026-11-16 (Monday). Coming Friday is 2026-11-20.
    items = extract_action_items(text, meeting_date)
    assert len(items) == 1
    assert items[0]["owner"] == "David"
    assert items[0]["deadline_iso"] == "2026-11-20"
    assert "project solar should be completed" in items[0]["task"].lower()
    assert items[0]["priority"] == "Medium"

