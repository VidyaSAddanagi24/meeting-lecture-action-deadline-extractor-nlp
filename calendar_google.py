"""
MeetLens - Google Calendar Integration Module
Provides OAuth 2.0 authentication, token management, event creation/deduplication,
and calendar synchronization for meeting action items.
"""

from datetime import datetime, timedelta
import hashlib
import json
import os
from pathlib import Path
import re
import string
import time
from typing import Any, Dict, List, Optional, Tuple
import urllib.parse
import warnings

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build, Resource
from googleapiclient.errors import HttpError

SCOPES = ["https://www.googleapis.com/auth/calendar.events"]
DEFAULT_REDIRECT_URI = "http://127.0.0.1:5000/oauth/callback"
TOKEN_FILE = "token.json"

PRIORITY_COLORS = {
    "High": "11",    # Flamingo / Red
    "Medium": "5",    # Banana / Yellow
    "Low": "10",     # Basil / Green
}


class TokenRefreshError(Exception):
    """Raised when an expired Google token cannot be refreshed and reconnection is required."""
    pass


def get_client_secret_path() -> Path:
    """Returns the path to client_secret.json (from env or project root)."""
    env_path = os.environ.get("GOOGLE_CLIENT_SECRET_FILE")
    if env_path:
        return Path(env_path)
    return Path("client_secret.json")


def is_configured() -> bool:
    """Returns True if the Google OAuth client secret JSON file exists."""
    return get_client_secret_path().is_file()


def normalize_task(task: str) -> str:
    """Normalizes task text for stable deduplication ID calculation."""
    if not task:
        return ""
    t = task.lower()
    t = t.translate(str.maketrans("", "", string.punctuation))
    return re.sub(r"\s+", " ", t).strip()


def compute_meetlens_id(owner: str, task: str, deadline_iso: Optional[str] = None) -> str:
    """
    Computes a deterministic SHA-1 hash for an action item.
    meetlensId = sha1(owner + normalized task + deadline_iso).
    """
    owner_str = (owner or "").strip().lower()
    task_str = normalize_task(task or "")
    dl_str = (deadline_iso or "").strip()
    raw = f"{owner_str}{task_str}{dl_str}".encode("utf-8")
    return hashlib.sha1(raw).hexdigest()


def calculate_all_day_end_date(deadline_iso: str) -> str:
    """
    Calculates the exclusive end date for an all-day Google Calendar event (start + 1 day).
    Handles month and year rollovers (e.g. 2026-11-30 -> 2026-12-01, 2026-12-31 -> 2027-01-01).
    """
    dt = datetime.strptime(deadline_iso, "%Y-%m-%d")
    end_dt = dt + timedelta(days=1)
    return end_dt.strftime("%Y-%m-%d")


def build_event_body(
    item: Dict[str, Any],
    options: Dict[str, Any],
    meetlens_id: str,
    meeting_date: Optional[str] = None
) -> Dict[str, Any]:
    """
    Builds the Google Calendar event resource dictionary.
    - Title: '[Priority] Owner: Task' (max 120 chars)
    - Description: task, owner, priority, meeting date, 'Created by MeetLens'
    - All-day start/end dates or dateTime with timezone
    - Color by priority
    - Reminders overrides
    - Extended private meetlensId property for deduplication
    """
    task = str(item.get("task") or "").strip()
    owner = str(item.get("owner") or "Unassigned").strip()
    priority = item.get("priority") if item.get("priority") in ("High", "Medium", "Low") else "Medium"
    deadline_iso = str(item.get("deadline_iso") or "").strip()

    title = f"[{priority}] {owner}: {task}"
    if len(title) > 120:
        title = title[:117] + "..."

    desc_lines = [
        f"Task: {task}",
        f"Owner: {owner}",
        f"Priority: {priority}",
        f"Meeting Date: {meeting_date or 'N/A'}",
        "",
        "Created by MeetLens"
    ]
    description = "\n".join(desc_lines)

    time_opt = options.get("time", "all-day")
    tz = options.get("timezone", "UTC")

    if time_opt != "all-day" and re.match(r"^\d{1,2}:\d{2}$", str(time_opt)):
        duration = int(options.get("duration_minutes", 60))
        start_dt = datetime.strptime(f"{deadline_iso} {time_opt}", "%Y-%m-%d %H:%M")
        end_dt = start_dt + timedelta(minutes=duration)
        start_obj = {"dateTime": start_dt.strftime("%Y-%m-%dT%H:%M:%S"), "timeZone": tz}
        end_obj = {"dateTime": end_dt.strftime("%Y-%m-%dT%H:%M:%S"), "timeZone": tz}
    else:
        # All-day event: start.date = deadline_iso, end.date = deadline_iso + 1 day
        start_obj = {"date": deadline_iso}
        end_obj = {"date": calculate_all_day_end_date(deadline_iso)}

    # Reminders: popup overrides from options
    # Note: For all-day events, popup reminders count minutes before 00:00 of the event date.
    reminders_input = options.get("reminders", [60, 1440])
    valid_reminders = []
    if isinstance(reminders_input, list):
        for m in reminders_input:
            try:
                m_int = int(m)
                if 0 <= m_int <= 40320:
                    valid_reminders.append(m_int)
            except (ValueError, TypeError):
                continue

    reminder_overrides = [{"method": "popup", "minutes": m} for m in sorted(set(valid_reminders))]

    return {
        "summary": title,
        "description": description,
        "start": start_obj,
        "end": end_obj,
        "colorId": PRIORITY_COLORS.get(priority, "5"),
        "reminders": {
            "useDefault": False,
            "overrides": reminder_overrides
        },
        "extendedProperties": {
            "private": {
                "meetlensId": meetlens_id
            }
        }
    }


def validate_sync_payload(items: Any, options: Any) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Validates and sanitizes sync inputs:
    - Items must be a list of at most 100 items.
    - Dates must follow YYYY-MM-DD or be None.
    - Reminder minute values must be between 0 and 40320.
    """
    if not isinstance(items, list):
        raise ValueError("Invalid payload: 'items' must be a list.")
    if len(items) > 100:
        raise ValueError("Maximum 100 items allowed per sync request.")

    cleaned_items = []
    for it in items:
        if not isinstance(it, dict):
            continue
        task = str(it.get("task") or "").strip()[:500]
        owner = str(it.get("owner") or "").strip()[:80] or "Unassigned"
        dl = it.get("deadline_iso")
        if dl:
            dl_str = str(dl).strip()
            try:
                datetime.strptime(dl_str, "%Y-%m-%d")
                dl_clean = dl_str
            except ValueError:
                raise ValueError(f"Invalid date format '{dl_str}'. Expected 'YYYY-MM-DD'.")
        else:
            dl_clean = None

        prio = str(it.get("priority") or "Medium")
        if prio not in ("High", "Medium", "Low"):
            prio = "Medium"

        cleaned_items.append({
            "task": task,
            "owner": owner,
            "deadline_iso": dl_clean,
            "priority": prio
        })

    opts = options if isinstance(options, dict) else {}
    cleaned_options = {
        "calendar": str(opts.get("calendar", "primary")).lower(),
        "reminders": [],
        "time": str(opts.get("time", "all-day")),
        "duration_minutes": 60,
        "timezone": str(opts.get("timezone", "UTC")),
        "include_meeting": bool(opts.get("include_meeting", False)),
        "meeting_title": str(opts.get("meeting_title", "Meeting (MeetLens)"))[:120],
        "meeting_date": None
    }

    m_date = opts.get("meeting_date")
    if m_date:
        m_str = str(m_date).strip()
        try:
            datetime.strptime(m_str, "%Y-%m-%d")
            cleaned_options["meeting_date"] = m_str
        except ValueError:
            raise ValueError(f"Invalid meeting_date format '{m_str}'. Expected 'YYYY-MM-DD'.")

    reminders_raw = opts.get("reminders", [60, 1440])
    if isinstance(reminders_raw, list):
        for r in reminders_raw:
            try:
                r_int = int(r)
                if 0 <= r_int <= 40320:
                    cleaned_options["reminders"].append(r_int)
                else:
                    raise ValueError(f"Reminder minutes '{r_int}' out of allowed range (0 to 40320).")
            except (ValueError, TypeError) as e:
                if "out of allowed range" in str(e):
                    raise
                pass

    try:
        dur = int(opts.get("duration_minutes", 60))
        cleaned_options["duration_minutes"] = max(1, min(1440, dur))
    except (ValueError, TypeError):
        cleaned_options["duration_minutes"] = 60

    return cleaned_items, cleaned_options


def load_credentials(token_path: str = TOKEN_FILE) -> Optional[Credentials]:
    """
    Loads saved OAuth credentials from token.json.
    Automatically refreshes expired access tokens.
    Raises TokenRefreshError if token refresh fails (e.g. testing mode expiration).
    """
    token_p = Path(token_path)
    if not token_p.is_file():
        return None

    try:
        creds = Credentials.from_authorized_user_file(str(token_p), SCOPES)
    except Exception:
        return None

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            # Save updated credentials
            token_p.write_text(creds.to_json(), encoding="utf-8")
        except RefreshError as e:
            # Refresh token expired or revoked
            try:
                token_p.unlink(missing_ok=True)
            except Exception:
                pass
            raise TokenRefreshError("Google token expired or revoked. Please reconnect.") from e
        except Exception as e:
            raise TokenRefreshError(f"Failed to refresh Google token: {e}") from e

    return creds if creds and creds.valid else None


def get_status() -> Dict[str, Any]:
    """
    Returns current Google Calendar connection status:
    - configured: True if client_secret.json is present.
    - connected: True if valid credentials exist.
    - email_hint: Primary calendar ID / user email if connected.
    """
    conf = is_configured()
    if not conf:
        return {"configured": False, "connected": False, "email_hint": None}

    try:
        creds = load_credentials()
        if not creds:
            return {"configured": True, "connected": False, "email_hint": None}

        # Check primary calendar ID to provide an email hint
        service = build("calendar", "v3", credentials=creds, cache_discovery=False)
        cal = service.calendars().get(calendarId="primary").execute()
        email_hint = cal.get("id")
        return {"configured": True, "connected": True, "email_hint": email_hint}
    except TokenRefreshError:
        return {"configured": True, "connected": False, "email_hint": None, "reconnect": True}
    except Exception:
        return {"configured": True, "connected": False, "email_hint": None}


def start_oauth_flow(redirect_uri: str = DEFAULT_REDIRECT_URI) -> Tuple[str, str, str]:
    """
    Initiates Google OAuth 2.0 flow using google_auth_oauthlib.flow.Flow with PKCE.
    Returns: (authorization_url, state, code_verifier)
    """
    secret_path = get_client_secret_path()
    if not secret_path.is_file():
        raise FileNotFoundError(f"OAuth client secret not found at '{secret_path}'.")

    flow = Flow.from_client_secrets_file(
        str(secret_path),
        scopes=SCOPES,
        redirect_uri=redirect_uri
    )
    flow.autogenerate_code_verifier = True

    auth_url, state = flow.authorization_url(
        access_type="offline",
        prompt="consent",
        include_granted_scopes="true"
    )

    return auth_url, state, flow.code_verifier


def finish_oauth_flow(
    authorization_response_url: str,
    expected_state: str,
    code_verifier: Optional[str] = None,
    redirect_uri: str = DEFAULT_REDIRECT_URI,
    token_path: str = TOKEN_FILE
) -> Credentials:
    """
    Verifies OAuth state, exchanges the authorization code for tokens, and saves to token.json.
    """
    secret_path = get_client_secret_path()
    if not secret_path.is_file():
        raise FileNotFoundError(f"OAuth client secret not found at '{secret_path}'.")

    flow = Flow.from_client_secrets_file(
        str(secret_path),
        scopes=SCOPES,
        redirect_uri=redirect_uri,
        state=expected_state
    )
    if code_verifier:
        flow.code_verifier = code_verifier

    flow.fetch_token(authorization_response=authorization_response_url)
    creds = flow.credentials

    Path(token_path).write_text(creds.to_json(), encoding="utf-8")
    return creds


def disconnect_google(token_path: str = TOKEN_FILE) -> bool:
    """
    Revokes the current token with Google's revocation endpoint and deletes token.json.
    """
    token_p = Path(token_path)
    if token_p.is_file():
        try:
            creds = Credentials.from_authorized_user_file(str(token_p), SCOPES)
            if creds and creds.token:
                import requests
                requests.post(
                    "https://oauth2.googleapis.com/revoke",
                    params={"token": creds.token},
                    headers={"content-type": "application/x-www-form-urlencoded"},
                    timeout=5
                )
        except Exception:
            pass

        try:
            token_p.unlink(missing_ok=True)
        except Exception:
            pass
    return True


def execute_with_backoff(request_obj: Any, max_retries: int = 3) -> Any:
    """Executes a Google API request with exponential backoff on HTTP 429 and 5xx errors."""
    delays = [0.5, 1.0, 2.0]
    for attempt in range(max_retries):
        try:
            return request_obj.execute()
        except HttpError as err:
            status = getattr(err.resp, "status", None)
            if status in (429, 500, 502, 503, 504) and attempt < max_retries - 1:
                time.sleep(delays[attempt])
                continue
            raise


def get_target_calendar_id(service: Resource, calendar_option: str) -> str:
    """
    Resolves the target calendar ID:
    - 'primary': User's primary calendar.
    - 'meetlens': Finds or creates a secondary calendar named 'MeetLens'.
    """
    if calendar_option != "meetlens":
        return "primary"

    # Search for an existing secondary calendar titled 'MeetLens'
    try:
        cal_list = execute_with_backoff(service.calendarList().list())
        for entry in cal_list.get("items", []):
            if entry.get("summary") == "MeetLens":
                return entry["id"]

        # Create new secondary calendar
        new_cal = execute_with_backoff(service.calendars().insert(body={"summary": "MeetLens"}))
        return new_cal["id"]
    except Exception as e:
        # Fall back to primary if secondary creation fails
        warnings.warn(f"Failed to access/create 'MeetLens' calendar: {e}. Falling back to primary calendar.")
        return "primary"


def sync_items_to_google_calendar(
    items: List[Dict[str, Any]],
    options: Dict[str, Any],
    service: Optional[Resource] = None
) -> Dict[str, Any]:
    """
    Synchronizes action items to Google Calendar.
    - Idempotent upsert via meetlensId private extended property.
    - Skips items without deadline.
    - Isolates errors per row so one failure doesn't abort the entire batch.
    - Optional include_meeting event.
    """
    valid_items, clean_options = validate_sync_payload(items, options)

    if service is None:
        creds = load_credentials()
        if not creds:
            raise TokenRefreshError("Not connected to Google Calendar or token expired.")
        service = build("calendar", "v3", credentials=creds, cache_discovery=False)

    target_cal_id = get_target_calendar_id(service, clean_options.get("calendar", "primary"))

    created = 0
    updated = 0
    skipped = 0
    failed = 0
    details = []

    # Optional: include meeting itself as an event
    if clean_options.get("include_meeting") and clean_options.get("meeting_date"):
        m_date = clean_options["meeting_date"]
        m_title = clean_options.get("meeting_title") or "Meeting (MeetLens)"
        m_id = hashlib.sha1(f"meeting_{m_date}_{m_title}".encode("utf-8")).hexdigest()
        m_event_body = {
            "summary": m_title,
            "description": f"Original meeting date: {m_date}\nRecorded and summarized with MeetLens.",
            "start": {"date": m_date},
            "end": {"date": calculate_all_day_end_date(m_date)},
            "colorId": "1", # Lavender/Blue
            "extendedProperties": {
                "private": {"meetlensId": m_id}
            }
        }
        try:
            req_list = service.events().list(
                calendarId=target_cal_id,
                privateExtendedProperty=f"meetlensId={m_id}"
            )
            existing = execute_with_backoff(req_list)
            if existing.get("items"):
                ev_id = existing["items"][0]["id"]
                execute_with_backoff(service.events().update(calendarId=target_cal_id, eventId=ev_id, body=m_event_body))
                updated += 1
                details.append({"task": m_title, "status": "updated", "id": ev_id})
            else:
                new_ev = execute_with_backoff(service.events().insert(calendarId=target_cal_id, body=m_event_body))
                created += 1
                details.append({"task": m_title, "status": "created", "id": new_ev.get("id")})
        except Exception as e:
            failed += 1
            details.append({"task": m_title, "status": "failed", "reason": str(e)})

    # Process action items
    for it in valid_items:
        task = it.get("task", "")
        dl = it.get("deadline_iso")

        if not dl:
            skipped += 1
            details.append({"task": task, "status": "skipped", "reason": "No deadline specified"})
            continue

        meetlens_id = compute_meetlens_id(it.get("owner", ""), task, dl)
        event_body = build_event_body(it, clean_options, meetlens_id, clean_options.get("meeting_date"))

        try:
            # Check for existing event with privateExtendedProperty=meetlensId=<id>
            search_req = service.events().list(
                calendarId=target_cal_id,
                privateExtendedProperty=f"meetlensId={meetlens_id}"
            )
            existing_res = execute_with_backoff(search_req)
            items_found = existing_res.get("items", [])

            if items_found:
                existing_id = items_found[0]["id"]
                upd_req = service.events().update(
                    calendarId=target_cal_id,
                    eventId=existing_id,
                    body=event_body
                )
                res = execute_with_backoff(upd_req)
                updated += 1
                details.append({"task": task, "status": "updated", "id": existing_id})
            else:
                ins_req = service.events().insert(
                    calendarId=target_cal_id,
                    body=event_body
                )
                res = execute_with_backoff(ins_req)
                created += 1
                details.append({"task": task, "status": "created", "id": res.get("id")})

        except HttpError as http_err:
            failed += 1
            status_code = getattr(http_err.resp, "status", None)
            if status_code == 403:
                msg = "Access forbidden. Ensure Calendar API has appropriate permissions."
            elif status_code == 404:
                msg = "Calendar or event not found."
            elif status_code == 429:
                msg = "Rate limit exceeded. Please try again later."
            else:
                msg = f"HTTP Error {status_code}: {http_err}"
            details.append({"task": task, "status": "failed", "reason": msg})
        except Exception as e:
            failed += 1
            details.append({"task": task, "status": "failed", "reason": str(e)})

    return {
        "created": created,
        "updated": updated,
        "skipped": skipped,
        "failed": failed,
        "details": details
    }
