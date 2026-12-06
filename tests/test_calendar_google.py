"""
Unit and integration tests for Google Calendar synchronization module.
All tests run offline with mock Google API clients.
"""

from datetime import datetime
import os
from pathlib import Path
import sys
from unittest.mock import MagicMock, patch

import pytest
from googleapiclient.errors import HttpError
from httplib2 import Response

# Ensure project root in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app import app
from calendar_google import (
    calculate_all_day_end_date,
    compute_meetlens_id,
    build_event_body,
    validate_sync_payload,
    sync_items_to_google_calendar,
    get_status,
    PRIORITY_COLORS,
    TokenRefreshError
)


def make_mock_service(existing_items=None, throw_error_on_insert=False):
    """Creates a mock googleapiclient resource service."""
    service = MagicMock()
    existing_items = existing_items or []

    # Mock events().list().execute()
    list_mock = MagicMock()
    list_mock.execute.return_value = {"items": existing_items}
    service.events.return_value.list.return_value = list_mock

    # Mock events().insert().execute()
    insert_mock = MagicMock()
    if throw_error_on_insert:
        http_resp = Response({"status": 500, "reason": "Internal Server Error"})
        insert_mock.execute.side_effect = HttpError(http_resp, b"Internal Server Error")
    else:
        insert_mock.execute.return_value = {"id": "ev_created_123"}
    service.events.return_value.insert.return_value = insert_mock

    # Mock events().update().execute()
    update_mock = MagicMock()
    update_mock.execute.return_value = {"id": "ev_updated_123"}
    service.events.return_value.update.return_value = update_mock

    # Mock calendarList().list().execute()
    cal_list_mock = MagicMock()
    cal_list_mock.execute.return_value = {"items": []}
    service.calendarList.return_value.list.return_value = cal_list_mock

    # Mock calendars().insert().execute()
    cal_insert_mock = MagicMock()
    cal_insert_mock.execute.return_value = {"id": "cal_meetlens_secondary_id"}
    service.calendars.return_value.insert.return_value = cal_insert_mock

    return service


def test_all_day_end_date_month_rollover():
    """Verify that exclusive end date rolls over from November 30 to December 1."""
    end_date = calculate_all_day_end_date("2026-11-30")
    assert end_date == "2026-12-01"


def test_all_day_end_date_year_rollover():
    """Verify that exclusive end date rolls over across year boundary from Dec 31 to Jan 1."""
    end_date = calculate_all_day_end_date("2026-12-31")
    assert end_date == "2027-01-01"


def test_meetlens_id_deterministic_and_unique():
    """Same item twice produces the same meetlensId; changed task produces a different id."""
    id1 = compute_meetlens_id("John", "Send the report tomorrow", "2026-11-17")
    id2 = compute_meetlens_id("John", "Send the report tomorrow", "2026-11-17")
    id_changed_task = compute_meetlens_id("John", "Review the slides by Friday", "2026-11-17")
    id_changed_owner = compute_meetlens_id("Sarah", "Send the report tomorrow", "2026-11-17")

    assert id1 == id2
    assert id1 != id_changed_task
    assert id1 != id_changed_owner


def test_priority_colors_and_reminders_structure():
    """Verify colorId mapping (High=11, Medium=5, Low=10) and popup reminder overrides."""
    high_body = build_event_body(
        {"task": "Fix security vulnerability", "owner": "Alex", "priority": "High", "deadline_iso": "2026-11-16"},
        {"reminders": [60, 1440]},
        "hash_high"
    )
    assert high_body["colorId"] == "11"
    assert high_body["reminders"]["useDefault"] is False
    assert high_body["reminders"]["overrides"] == [
        {"method": "popup", "minutes": 60},
        {"method": "popup", "minutes": 1440}
    ]

    med_body = build_event_body(
        {"task": "Review documentation", "owner": "Sarah", "priority": "Medium", "deadline_iso": "2026-11-30"},
        {},
        "hash_med"
    )
    assert med_body["colorId"] == "5"

    low_body = build_event_body(
        {"task": "Optional cleanups", "owner": "David", "priority": "Low", "deadline_iso": "2026-12-10"},
        {},
        "hash_low"
    )
    assert low_body["colorId"] == "10"


def test_existing_event_calls_update():
    """When an existing event with matching meetlensId is found, events.update is called."""
    service = make_mock_service(existing_items=[{"id": "existing_ev_789"}])
    item = {"task": "Send report tomorrow", "owner": "John", "deadline_iso": "2026-11-17", "priority": "High"}

    res = sync_items_to_google_calendar([item], {}, service=service)
    assert res["created"] == 0
    assert res["updated"] == 1
    assert res["skipped"] == 0
    assert res["failed"] == 0

    assert service.events().update.called
    assert not service.events().insert.called


def test_new_event_calls_insert():
    """When no event matches meetlensId, events.insert is called."""
    service = make_mock_service(existing_items=[])
    item = {"task": "Deploy staging cluster", "owner": "Lisa", "deadline_iso": "2026-11-18", "priority": "High"}

    res = sync_items_to_google_calendar([item], {}, service=service)
    assert res["created"] == 1
    assert res["updated"] == 0
    assert res["skipped"] == 0
    assert res["failed"] == 0

    assert service.events().insert.called
    assert not service.events().update.called


def test_rows_without_deadline_are_skipped():
    """Rows without deadline_iso are skipped with reason and do not trigger Google API calls."""
    service = make_mock_service(existing_items=[])
    item = {"task": "Draft proposal whenever", "owner": "Mike", "deadline_iso": None, "priority": "Low"}

    res = sync_items_to_google_calendar([item], {}, service=service)
    assert res["skipped"] == 1
    assert res["created"] == 0
    assert res["updated"] == 0
    assert res["details"][0]["status"] == "skipped"
    assert res["details"][0]["reason"] == "No deadline specified"

    assert not service.events().insert.called
    assert not service.events().update.called


def test_one_failing_row_does_not_stop_the_rest():
    """If one row triggers an error, subsequent rows continue processing."""
    service = MagicMock()

    # First insert raises HttpError 403, second insert succeeds
    http_resp = Response({"status": 403, "reason": "Forbidden"})
    insert_req_1 = MagicMock()
    insert_req_1.execute.side_effect = HttpError(http_resp, b"Forbidden")

    insert_req_2 = MagicMock()
    insert_req_2.execute.return_value = {"id": "ev_succeeded"}

    service.events.return_value.insert.side_effect = [insert_req_1, insert_req_2]

    # No existing events found
    list_mock = MagicMock()
    list_mock.execute.return_value = {"items": []}
    service.events.return_value.list.return_value = list_mock

    items = [
        {"task": "Failing item", "owner": "John", "deadline_iso": "2026-11-17", "priority": "High"},
        {"task": "Succeeding item", "owner": "Sarah", "deadline_iso": "2026-11-30", "priority": "Medium"}
    ]

    res = sync_items_to_google_calendar(items, {}, service=service)
    assert res["failed"] == 1
    assert res["created"] == 1
    assert len(res["details"]) == 2
    assert res["details"][0]["status"] == "failed"
    assert res["details"][1]["status"] == "created"


def test_validation_rejects_oversized_item_list():
    """Input validation rejects requests with more than 100 items."""
    large_list = [{"task": f"Task {i}", "deadline_iso": "2026-11-20"} for i in range(101)]
    with pytest.raises(ValueError, match="Maximum 100 items allowed"):
        validate_sync_payload(large_list, {})


def test_validation_rejects_bad_date_format():
    """Input validation rejects dates not formatted as YYYY-MM-DD."""
    bad_items = [{"task": "Task", "deadline_iso": "20-11-2026"}]
    with pytest.raises(ValueError, match="Invalid date format"):
        validate_sync_payload(bad_items, {})


def test_validation_rejects_out_of_range_reminder_minutes():
    """Input validation rejects reminder minutes less than 0 or greater than 40320."""
    with pytest.raises(ValueError, match="out of allowed range"):
        validate_sync_payload([], {"reminders": [50000]})

    with pytest.raises(ValueError, match="out of allowed range"):
        validate_sync_payload([], {"reminders": [-5]})


def test_google_status_unconfigured_when_secret_missing(monkeypatch, tmp_path):
    """GET /google/status returns configured=false when client_secret.json is missing, and app starts."""
    non_existent = tmp_path / "does_not_exist_secret.json"
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET_FILE", str(non_existent))

    status = get_status()
    assert status["configured"] is False
    assert status["connected"] is False
    assert status["email_hint"] is None

    # Test via Flask test client
    client = app.test_client()
    resp = client.get("/google/status")
    assert resp.status_code == 200
    json_data = resp.get_json()
    assert json_data["configured"] is False
    assert json_data["connected"] is False


def test_sync_meetlens_secondary_calendar():
    """Option calendar='meetlens' locates or creates secondary calendar named MeetLens."""
    service = make_mock_service(existing_items=[])
    items = [{"task": "Secondary calendar test", "owner": "Mike", "deadline_iso": "2026-11-20", "priority": "Medium"}]

    res = sync_items_to_google_calendar(items, {"calendar": "meetlens"}, service=service)
    assert res["created"] == 1
    assert service.calendarList().list.called
    assert service.calendars().insert.called
