"""MeetLens LLM Summarizer Module
Supports Local Rules (spaCy), Ollama (Local LLM), Google Gemini, and OpenAI-compatible endpoints.
"""
from datetime import datetime
import json
import os
import re
import urllib.request
import urllib.error
import dateparser

DEFAULT_OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
DEFAULT_OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "llama3.2")
DEFAULT_GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-1.5-flash")
DEFAULT_OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
DEFAULT_OPENAI_BASE_URL = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")

URGENT_RE = re.compile(
    r"\b(urgent|urgently|asap|immediately|critical|right away|today|tonight|tomorrow|eod|end of day)\b",
    re.IGNORECASE,
)
LOW_RE = re.compile(
    r"\b(whenever|eventually|sometime|when you can|if possible|optional|no rush|low priority)\b",
    re.IGNORECASE,
)


def detect_priority_fallback(text, deadline_iso, meeting_date):
    """Keyword cues first, then proximity to meeting date."""
    if text and URGENT_RE.search(text):
        return "High"
    if text and LOW_RE.search(text):
        return "Low"
    if deadline_iso:
        try:
            d = datetime.strptime(deadline_iso, "%Y-%m-%d")
            days = (d - meeting_date).days
            if days <= 2:
                return "High"
            if days > 14:
                return "Low"
        except Exception:
            pass
    return "Medium"


def check_ollama_status(host=None):
    """Quick check if Ollama server is responding."""
    host = host or DEFAULT_OLLAMA_HOST
    url = f"{host.rstrip('/')}/api/tags"
    req = urllib.request.Request(url, headers={"User-Agent": "MeetLens"})
    try:
        with urllib.request.urlopen(req, timeout=1.5) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                models = [m.get("name") for m in data.get("models", [])]
                return True, models
    except Exception:
        pass
    return False, []


def get_available_engines():
    """Returns dictionary of available LLM backends and their readiness."""
    gemini_key = bool(os.environ.get("GEMINI_API_KEY"))
    openai_key = bool(os.environ.get("OPENAI_API_KEY"))
    ollama_ok, ollama_models = check_ollama_status()
    ollama_ready = ollama_ok and len(ollama_models) > 0
    active_model = ollama_models[0] if ollama_models else DEFAULT_OLLAMA_MODEL

    return {
        "local": {
            "name": "Local Rules (spaCy)",
            "available": True,
            "badge": "Offline NLP",
            "desc": "Fast rule-based extractive summarization & NER",
        },
        "ollama": {
            "name": f"Ollama Local LLM ({active_model})",
            "available": ollama_ready,
            "badge": "Local AI (Private)" if ollama_ready else "Ollama (No Models)",
            "desc": (
                f"Ready with {len(ollama_models)} installed model(s)"
                if ollama_ready
                else (
                    "Ollama is running, but no models are installed. Run: ollama pull llama3.2"
                    if ollama_ok
                    else "Ollama is not running on localhost:11434"
                )
            ),
            "models": ollama_models,
            "is_up": ollama_ok,
        },
        "gemini": {
            "name": f"Google Gemini ({DEFAULT_GEMINI_MODEL})",
            "available": gemini_key,
            "badge": "Cloud AI (Fast & Accurate)",
            "desc": "High accuracy abstractive synthesis & smart action items",
            "has_key": gemini_key,
        },
        "openai": {
            "name": f"OpenAI / Custom ({DEFAULT_OPENAI_MODEL})",
            "available": openai_key,
            "badge": "Cloud AI",
            "desc": "GPT-4o mini or any OpenAI-compatible endpoint",
            "has_key": openai_key,
        },
    }


def clean_json_markdown(raw_text):
    """Strips markdown code blocks (```json ... ```) to extract raw JSON string."""
    cleaned = raw_text.strip()
    match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned, re.IGNORECASE)
    if match:
        cleaned = match.group(1).strip()
    return cleaned


def build_prompt(transcript, mode, meeting_date_str):
    date_formatted = meeting_date_str or datetime.now().strftime("%Y-%m-%d")
    is_meeting = mode == "meeting"

    schema = {
        "short_summary": [
            "Concise executive bullet point 1",
            "Concise executive bullet point 2",
        ],
        "detailed_summary": [
            "Comprehensive bullet point 1",
            "Comprehensive bullet point 2",
            "Comprehensive bullet point 3",
        ],
    }

    if is_meeting:
        schema["decisions"] = [
            "Definite decision or agreement reached during the meeting"
        ]
        schema["action_items"] = [
            {
                "task": "Clear, imperative description of what must be done",
                "owner": "Person name or team assigned (or 'Unassigned')",
                "deadline": "YYYY-MM-DD or relative date mention like 'by next Friday'",
                "priority": "High / Medium / Low",
            }
        ]
    else:
        schema["concepts"] = [
            "Key academic concept, theory, or term taught in this lecture"
        ]
        schema["action_items"] = [
            {
                "task": "Assignment, homework, quiz, or project deadline mentioned",
                "owner": "Students",
                "deadline": "YYYY-MM-DD or date phrase like 'next Tuesday'",
                "priority": "High / Medium / Low",
            }
        ]

    prompt = (
        f"You are MeetLens AI, an expert meeting and lecture summarizer.\n"
        f"Today's meeting / lecture date is: {date_formatted}.\n"
        f"Mode: {'Business Meeting' if is_meeting else 'Academic Lecture'}.\n\n"
        f"TRANSCRIPT TO ANALYZE:\n\"\"\"\n{transcript}\n\"\"\"\n\n"
        f"INSTRUCTIONS:\n"
        f"1. Provide a 2-sentence high-level executive summary ('short_summary').\n"
        f"2. Provide a 4-6 point comprehensive summary of key discussions ('detailed_summary').\n"
    )

    if is_meeting:
        prompt += (
            f"3. Extract all concrete decisions agreed upon ('decisions').\n"
            f"4. Extract all actionable follow-ups ('action_items'). For each, extract the specific task, "
            f"the responsible owner, the deadline (resolve relative to {date_formatted}), and priority (High/Medium/Low).\n"
        )
    else:
        prompt += (
            f"3. Extract the 5-8 most crucial academic concepts or terms taught ('concepts').\n"
            f"4. Extract any assignment submissions, homework, readings, exams, or project deadlines ('action_items').\n"
        )

    prompt += (
        f"\nRESPOND ONLY WITH VALID JSON matching this exact structure with no extra conversational commentary:\n"
        f"{json.dumps(schema, indent=2)}\n"
    )

    return prompt


def call_gemini(transcript, mode, meeting_date_str, api_key=None, model=None):
    key = api_key or os.environ.get("GEMINI_API_KEY")
    if not key:
        raise ValueError("Missing Gemini API Key. Provide it in .env or via the web form.")
    model = model or DEFAULT_GEMINI_MODEL
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"

    prompt = build_prompt(transcript, mode, meeting_date_str)
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json",
        },
    }

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "MeetLens"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        res_data = json.loads(resp.read().decode("utf-8"))
        candidates = res_data.get("candidates", [])
        if not candidates:
            raise RuntimeError(f"Gemini returned empty response: {res_data}")
        parts = candidates[0].get("content", {}).get("parts", [])
        raw_text = parts[0].get("text", "") if parts else ""
        return json.loads(clean_json_markdown(raw_text))


def call_ollama(transcript, mode, meeting_date_str, host=None, model=None):
    host = (host or DEFAULT_OLLAMA_HOST).rstrip("/")

    # Check server and installed models first to give a crystal clear message instead of 404
    ollama_ok, models = check_ollama_status(host)
    if not ollama_ok:
        raise RuntimeError("Ollama server is not running on localhost:11434. Start Ollama first.")
    if not models:
        raise RuntimeError(
            "Ollama server is running, but has no models installed. "
            "Please open your terminal and run 'ollama pull llama3.2' (or another model) to download one."
        )

    # Use specified model or first installed model
    target_model = model or (models[0] if models else DEFAULT_OLLAMA_MODEL)
    if model and model not in models and not any(m.startswith(model) for m in models):
        target_model = models[0]

    url = f"{host}/api/generate"

    prompt = build_prompt(transcript, mode, meeting_date_str)
    payload = {
        "model": target_model,
        "prompt": prompt,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.2},
    }

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "MeetLens"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            res_data = json.loads(resp.read().decode("utf-8"))
            raw_text = res_data.get("response", "")
            return json.loads(clean_json_markdown(raw_text))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise RuntimeError(
                f"Ollama model '{target_model}' was not found. "
                f"Please run 'ollama pull {target_model}' in your terminal."
            )
        raise


def call_openai(transcript, mode, meeting_date_str, api_key=None, base_url=None, model=None):
    key = api_key or os.environ.get("OPENAI_API_KEY")
    if not key:
        raise ValueError("Missing OpenAI API Key. Provide it in .env or via the web form.")
    base = (base_url or DEFAULT_OPENAI_BASE_URL).rstrip("/")
    model = model or DEFAULT_OPENAI_MODEL
    url = f"{base}/chat/completions"

    prompt = build_prompt(transcript, mode, meeting_date_str)
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You are MeetLens AI. Always output valid JSON."},
            {"role": "user", "content": prompt},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.2,
    }

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {key}",
            "User-Agent": "MeetLens",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        res_data = json.loads(resp.read().decode("utf-8"))
        choices = res_data.get("choices", [])
        if not choices:
            raise RuntimeError(f"OpenAI returned empty response: {res_data}")
        content = choices[0].get("message", {}).get("content", "")
        return json.loads(clean_json_markdown(content))


def normalize_llm_result(llm_data, mode, meeting_date, engine_name):
    """Sanitizes and normalizes LLM outputs into MeetLens result format."""
    short_raw = llm_data.get("short_summary") or []
    if isinstance(short_raw, str):
        short_raw = [short_raw]
    short_summary = [{"text": str(s).strip(), "time": None, "label": None} for s in short_raw if str(s).strip()]

    det_raw = llm_data.get("detailed_summary") or []
    if isinstance(det_raw, str):
        det_raw = [det_raw]
    detailed_summary = [{"text": str(s).strip(), "time": None, "label": None} for s in det_raw if str(s).strip()]

    result = {
        "short_summary": short_summary,
        "detailed_summary": detailed_summary,
        "engine": engine_name,
        "llm_status": "success",
    }

    if mode == "meeting":
        dec_raw = llm_data.get("decisions") or []
        if isinstance(dec_raw, str):
            dec_raw = [dec_raw]
        result["decisions"] = [str(d).strip() for d in dec_raw if str(d).strip()]
    else:
        conc_raw = llm_data.get("concepts") or []
        if isinstance(conc_raw, str):
            conc_raw = [conc_raw]
        result["concepts"] = [str(c).strip() for c in conc_raw if str(c).strip()]

    items = []
    raw_items = llm_data.get("action_items") or []
    for row in raw_items:
        if not isinstance(row, dict):
            continue
        task = str(row.get("task") or "").strip()
        if not task:
            continue
        owner = str(row.get("owner") or "").strip() or ("Students" if mode != "meeting" else "Unassigned")
        deadline_raw = str(row.get("deadline") or "").strip()
        priority = str(row.get("priority") or "Medium").capitalize()
        if priority not in ("High", "Medium", "Low"):
            priority = "Medium"

        deadline_iso, deadline_show = None, "Not specified"
        if deadline_raw and deadline_raw.lower() not in ("none", "not specified", "n/a", "null"):
            parsed = dateparser.parse(
                deadline_raw,
                settings={"PREFER_DATES_FROM": "future", "RELATIVE_BASE": meeting_date},
            )
            if parsed:
                deadline_iso = parsed.strftime("%Y-%m-%d")
                deadline_show = parsed.strftime("%a, %b %d, %Y")
            else:
                deadline_show = deadline_raw

        # Refine priority if not explicitly high/low
        if priority == "Medium" and deadline_iso:
            priority = detect_priority_fallback(task, deadline_iso, meeting_date)

        items.append({
            "task": task,
            "owner": owner,
            "deadline": deadline_show,
            "deadline_iso": deadline_iso,
            "priority": priority,
        })

    result["items"] = items
    return result
