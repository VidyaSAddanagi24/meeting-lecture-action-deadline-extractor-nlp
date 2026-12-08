
"""MeetLens: meeting and lecture summarizer. Run with: python app.py"""
import time 
import csv
import hashlib
import json
import os
import re
import sqlite3
import uuid
import warnings
from bisect import bisect_right
from collections import Counter
from datetime import datetime, timedelta
from heapq import nlargest
from io import BytesIO, StringIO
from urllib.parse import unquote
import dateparser
import spacy
from flasgger import Swagger
from flask import (
    Flask, Response, redirect, render_template,
    request, send_from_directory, url_for
)
from werkzeug.utils import secure_filename

import nlp_actions
import study
from nlp_actions import detect_priority, extract_action_items

warnings.filterwarnings("ignore", category=UserWarning)

app = Flask(__name__)
swagger = Swagger(app)

app.config["MAX_CONTENT_LENGTH"] = 200 * 1024 * 1024

nlp = spacy.load("en_core_web_sm")
nlp_actions.nlp = nlp

UPLOADS = "uploads"
os.makedirs(UPLOADS, exist_ok=True)

ALLOWED = {
    ".mp3", ".wav", ".m4a", ".mp4",
    ".mkv", ".webm", ".ogg", ".flac"
}

state = {"r": None}
_model = {"m": None}

DB_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "meetlens_history.db"
)


def get_history_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_history_db():
    with get_history_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                mode TEXT NOT NULL,
                meeting_date TEXT,
                created_at TEXT NOT NULL,
                search_text TEXT,
                result_json TEXT NOT NULL
            )
        """)


def save_history(result):
    title = (
        os.path.basename(result.get("media") or "")
        or str(result.get("transcript", ""))[:70].strip()
        or "Untitled report"
    )

    search_text = " ".join([
        str(title),
        str(result.get("mode", "")),
        str(result.get("meeting_date", "")),
        str(result.get("transcript", "")),
        json.dumps(result.get("summary", []), ensure_ascii=False),
        json.dumps(result.get("detailed", []), ensure_ascii=False)
    ])

    with get_history_connection() as conn:
        conn.execute(
            """
            INSERT INTO history (
                title, mode, meeting_date,
                created_at, search_text, result_json
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                title,
                result.get("mode", "meeting"),
                result.get("meeting_date", ""),
                datetime.now().isoformat(timespec="seconds"),
                search_text,
                json.dumps(result, ensure_ascii=False)
            )
        )


init_history_db()


# ---------- speech to text ----------

def clean(text):
    return re.sub(r"\s+", " ", text).strip()


def pick_model():
    """Use a downloaded local model if available."""
    for size in ("base", "small"):
        folder = os.path.join("models", f"faster-whisper-{size}")
        if os.path.isdir(folder):
            return folder

    return "base"


def transcribe(path):
    """
    Returns:
        text: complete transcript
        segs: [(character_offset, start_seconds)]
        raw: timestamped speech segments
        language: detected language
        language_probability: language confidence
    """
    from faster_whisper import WhisperModel

    if _model["m"] is None:
        _model["m"] = WhisperModel(
            pick_model(),
            device="cpu",
            compute_type="int8",
            cpu_threads=8,
            num_workers=1
        )

    segments, info = _model["m"].transcribe(
        path,
        language=None,
        beam_size=3,
        vad_filter=True
    )

    parts = []
    segs = []
    raw = []
    pos = 0

    for s in segments:
        t = clean(s.text)

        if t:
            segs.append((pos, s.start))

            raw.append({
                "start": float(s.start),
                "end": float(s.end),
                "text": t
            })

            parts.append(t)
            pos += len(t) + 1

    return (
        " ".join(parts),
        segs,
        raw,
        getattr(info, "language", None),
        getattr(info, "language_probability", None)
    )


def fmt_time(sec):
    return f"{int(sec) // 60}:{int(sec) % 60:02d}"


# ---------- speakers ----------

def speaker_options(form, cookies):
    """
    Returns:
        enabled, explicit, num_speakers, speaker_names
    """
    
    if "speakers" in form:
        enabled = form.get("speakers") in ("1", "true", "on")
        explicit = True
    else:
        enabled = cookies.get("ml_speakers") == "1"
        explicit = False

    ns = (
        form.get("num_speakers")
        or unquote(cookies.get("ml_num_speakers", ""))
    ).strip()

    num = (
        int(ns)
        if ns.isdigit() and 1 <= int(ns) <= 10
        else None
    )

    if "speaker_names" in form:
        names_raw = form.get("speaker_names", "")
    else:
        names_raw = unquote(
            cookies.get("ml_speaker_names", "")
    )

    names = [
        n.strip()
        for n in names_raw.split(",")
        if n.strip()
    ][:10]

    return enabled, explicit, num, names


def actions_by_turn(turns, base):
    """
    Detect action items speaker by speaker.
    Assign the speaking person as owner when the rule
    detector returns the generic owner 'Speaker'.
    """

    items = []
    seen = set()

    for t in turns:
        for it in extract_action_items(t["text"], base):

            if it["owner"] == "Speaker":
                it["owner"] = t["speaker"]

            key = (
                it["owner"].lower(),
                it["task"].lower()
            )

            if key not in seen:
                seen.add(key)
                items.append(it)

    return items


# ---------- summary ----------

def summarize_both(text, segs=None):

    doc = nlp(text)
    sents = list(doc.sents)

    if not sents:
        return [], []

    freq = Counter(
        t.text.lower()
        for t in doc
        if not t.is_stop
        and not t.is_punct
        and t.text.strip()
    )

    top = max(freq.values()) if freq else 1

    score = {
        s: sum(
            freq.get(t.text.lower(), 0) / top
            for t in s
        )
        for s in sents
    }

    offsets = [c for c, _ in segs] if segs else []

    def make_summary(n):

        if len(sents) <= n:
            chosen = sents
        else:
            chosen = sorted(
                nlargest(n, score, key=score.get),
                key=lambda s: s.start
            )

        out = []

        for s in chosen:

            t = None

            if segs:
                idx = max(
                    bisect_right(offsets, s.start_char) - 1,
                    0
                )
                t = segs[idx][1]

            out.append({
                "text": s.text.strip(),
                "time": t,
                "label": fmt_time(t) if t is not None else None
            })

        return out

    return make_summary(2), make_summary(6)


DECISION = (
    "decided",
    "agreed",
    "finalized",
    "approved",
    "settled on",
    "we will go with"
)

ASSIGN = (
    "assignment",
    "homework",
    "submit",
    "due",
    "exam",
    "quiz",
    "project",
    "test",
    "lab"
)


def decisions(text):

    return [
        s.text.strip()
        for s in nlp(text).sents
        if any(c in s.text.lower() for c in DECISION)
    ]


def concepts(text, n=8):

    counts = Counter(
        c.text.lower().strip()
        for c in nlp(text).noun_chunks
        if not c.root.is_stop
        and c.root.pos_ in ("NOUN", "PROPN")
        and len(c.text) > 3
    )

    return [
        c for c, _ in counts.most_common(n)
    ]


def lecture_deadlines(text, base):

    out = []

    for sent in nlp(text).sents:

        if not any(c in sent.text.lower() for c in ASSIGN):
            continue

        for e in sent.ents:

            if e.label_ in ("DATE", "TIME"):

                d = dateparser.parse(
                    e.text,
                    settings={
                        "PREFER_DATES_FROM": "future",
                        "RELATIVE_BASE": base
                    }
                )

                if d:
                    iso = d.strftime("%Y-%m-%d")

                    out.append({
                        "task": sent.text.strip(),
                        "owner": "Students",
                        "deadline": d.strftime("%a, %b %d, %Y"),
                        "deadline_iso": iso,
                        "priority": detect_priority(
                            sent.text, iso, base
                        ),
                        "confidence": "Medium"
                    })

                    break

    return out


# ---------- TXT export ----------

def report_text(r):

    L = [
        "MEETING / LECTURE REPORT",
        "=" * 40,
        f"Mode: {r['mode']}   Date: {r['meeting_date']}",
        f"Detected language: {r.get('language') or 'Not available'}",
        "",
        "SUMMARY:"
    ]

    L += [
        f"- {'[' + p['label'] + '] ' if p['label'] else ''}{p['text']}"
        for p in r["summary"]
    ]

    L += ["", "DETAILED SUMMARY:"]

    L += [
        f"- {p['text']}"
        for p in r.get("detailed", [])
    ]

    L += [
        "",
        "DECISIONS:" if r["mode"] == "meeting"
        else "KEY CONCEPTS:"
    ]

    L += [
        f"- {x}"
        for x in (
            r.get("decisions")
            or r.get("concepts")
            or ["None detected"]
        )
    ]

    L += ["", "ACTION ITEMS:", "-" * 40]

    for a in r["actions"]:

        L += [
            f"Task: {a['task']}",
            f"Owner: {a['owner']}",
            f"Deadline: {a['deadline']}",
            f"Priority: {a['priority']}",
            ""
        ]

    if not r["actions"]:
        L.append("None.")

    if r.get("turns"):

        L += [
            "",
            "SPEAKER-WISE TRANSCRIPT:",
            "-" * 40
        ]

        L += [
            f"[{t['label']}] {t['speaker']}: {t['text']}"
            for t in r["turns"]
        ]

    if r.get("speaker_note"):
        L += ["", "Speaker note:", r["speaker_note"]]

    return "\n".join(L).encode("utf-8")


# ---------- DOCX export ----------

def make_docx(r):

    from docx import Document

    d = Document()

    d.add_heading(
        "Minutes of Meeting"
        if r["mode"] == "meeting"
        else "Lecture Notes",
        0
    )

    d.add_paragraph(f"Date: {r['meeting_date']}")

    d.add_paragraph(
        f"Detected language: {r.get('language') or 'Not available'}"
    )

    d.add_heading("Summary", 1)

    for p in r["summary"]:
        d.add_paragraph(
            p["text"],
            style="List Bullet"
        )

    d.add_heading("Detailed summary", 1)

    for p in r.get("detailed", []):
        d.add_paragraph(
            p["text"],
            style="List Bullet"
        )

    d.add_heading(
        "Decisions"
        if r["mode"] == "meeting"
        else "Key concepts",
        1
    )

    for x in (
        r.get("decisions")
        or r.get("concepts")
        or ["None detected."]
    ):
        d.add_paragraph(
            x,
            style="List Bullet"
        )

    d.add_heading("Action items", 1)

    if r["actions"]:

        t = d.add_table(rows=1, cols=4)
        t.style = "Table Grid"

        for c, h in zip(
            t.rows[0].cells,
            ("Task", "Owner", "Deadline", "Priority")
        ):
            c.text = h

        for a in r["actions"]:

            cells = t.add_row().cells

            for c, v in zip(
                cells,
                (
                    a["task"],
                    a["owner"],
                    a["deadline"],
                    a["priority"]
                )
            ):
                c.text = str(v)

    else:
        d.add_paragraph("None detected.")

    if r.get("turns"):

        d.add_heading("Speaker-wise Transcript", 1)

        for t in r["turns"]:
            d.add_paragraph(
                f"[{t['label']}] {t['speaker']}: {t['text']}"
            )

    if r.get("speaker_note"):
        d.add_paragraph(
            f"Speaker identification note: {r['speaker_note']}"
        )

    buf = BytesIO()
    d.save(buf)

    return buf.getvalue()


# ---------- PDF export ----------

def make_pdf(r):

    from fpdf import FPDF

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    def write_text(text, size=11, bold=False, gap=0):

        if gap:
            pdf.ln(gap)

        pdf.set_font(
            "Helvetica",
            "B" if bold else "",
            size
        )

        safe_text = (
            str(text)
            .encode("latin-1", "replace")
            .decode("latin-1")
        )

        pdf.multi_cell(
            0,
            6,
            safe_text,
            new_x="LMARGIN",
            new_y="NEXT"
        )

    write_text(
        "Minutes of Meeting"
        if r["mode"] == "meeting"
        else "Lecture Notes",
        18,
        True
    )

    write_text(f"Date: {r['meeting_date']}")

    write_text(
        f"Detected language: {r.get('language') or 'Not available'}"
    )

    write_text("Summary", 13, True, 4)

    for p in r["summary"]:
        write_text(f"- {p['text']}")

    write_text("Detailed summary", 13, True, 4)

    for p in r.get("detailed", []):
        write_text(f"- {p['text']}")

    write_text(
        "Decisions"
        if r["mode"] == "meeting"
        else "Key concepts",
        13,
        True,
        4
    )

    for x in (
        r.get("decisions")
        or r.get("concepts")
        or ["None detected."]
    ):
        write_text(f"- {x}")

    write_text("Action items", 13, True, 4)

    if r["actions"]:

        for i, a in enumerate(r["actions"], 1):

            write_text(
                f"{i}. {a['task']}",
                bold=True
            )

            write_text(
                f"Owner: {a['owner']} | "
                f"Deadline: {a['deadline']} | "
                f"Priority: {a['priority']}"
            )

    else:
        write_text("None detected.")

    if r.get("turns"):

        write_text(
            "Speaker-wise Transcript",
            13,
            True,
            4
        )

        for t in r["turns"]:

            write_text(
                f"[{t['label']}] {t['speaker']}: {t['text']}"
            )

    if r.get("speaker_note"):

        write_text(
            f"Speaker identification note: {r['speaker_note']}",
            10,
            False,
            3
        )

    output = pdf.output()

    if isinstance(output, str):
        return output.encode("latin-1")

    return bytes(output)


# ---------- ICS calendar export ----------

def make_ics(items):

    def esc(t):

        return (
            t.replace("\\", "\\\\")
            .replace(",", "\\,")
            .replace(";", "\\;")
            .replace("\n", "\\n")
        )

    def fold(line):

        return "\r\n ".join(
            line[i:i + 70]
            for i in range(0, len(line), 70)
        )

    stamp = datetime.utcnow().strftime(
        "%Y%m%dT%H%M%SZ"
    )

    L = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//MeetLens//EN",
        "CALSCALE:GREGORIAN"
    ]

    for a in items:

        iso = a.get("deadline_iso")

        if not iso:
            continue

        end = (
            datetime.strptime(iso, "%Y-%m-%d")
            + timedelta(days=1)
        ).strftime("%Y%m%d")

        uid = hashlib.sha1(
            f"{a['owner']}|{a['task']}|{iso}".lower().encode()
        ).hexdigest()

        L += [
            "BEGIN:VEVENT",
            f"UID:{uid}@meetlens",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{iso.replace('-', '')}",
            f"DTEND;VALUE=DATE:{end}",
            fold(
                "SUMMARY:" +
                esc(
                    f"[{a['priority']}] "
                    f"{a['owner']}: {a['task']}"
                )
            ),
            "BEGIN:VALARM",
            "ACTION:DISPLAY",
            "DESCRIPTION:Deadline",
            "TRIGGER:-P1D",
            "END:VALARM",
            "END:VEVENT"
        ]

    L.append("END:VCALENDAR")

    return "\r\n".join(L).encode("utf-8")


# ---------- routes ----------

def fail(msg):

    state["r"] = {"error": msg}

    return redirect(url_for("home"))


@app.get("/")
def home():
    """
    Display the MeetLens home page.
    ---
    tags:
      - Home
    responses:
      200:
        description: Home page displayed successfully
    """

    return render_template(
        "index.html",
        r=state["r"]
    )


@app.post("/process")
def process():
    """
    Process a meeting or lecture recording or transcript.
    ---
    tags:
      - Processing
    consumes:
      - multipart/form-data
    parameters:
      - name: mode
        in: formData
        type: string
        enum: [meeting, lecture]
        required: false
      - name: meeting_date
        in: formData
        type: string
        required: false
        description: Date in YYYY-MM-DD format
      - name: transcript
        in: formData
        type: string
        required: false
      - name: media_file
        in: formData
        type: file
        required: false
      - name: speakers
        in: formData
        type: boolean
        required: false
      - name: num_speakers
        in: formData
        type: integer
        required: false
      - name: speaker_names
        in: formData
        type: string
        required: false
    responses:
      302:
        description: Redirects to the home page after processing
    """

    mode = (
        "lecture"
        if request.form.get("mode") == "lecture"
        else "meeting"
    )

    ds = (
        request.form.get("meeting_date")
        or datetime.now().strftime("%Y-%m-%d")
    )

    try:
        base = datetime.strptime(ds, "%Y-%m-%d")

    except ValueError:
        return fail("Enter the date as year-month-day.")

    (
        want_speakers,
        explicit,
        num_speakers,
        speaker_names
    ) = speaker_options(
        request.form,
        request.cookies
    )
    print(
    "Speaker settings:",
    want_speakers,
    num_speakers,
    speaker_names,
    flush=True
    )
    pasted = request.form.get(
        "transcript", ""
    ).strip()

    f = request.files.get("media_file")

    segs = None
    media = None
    raw = None
    audio_path = None
    language = None
    language_probability = None

    try:

        if pasted:

            text = clean(pasted)

        elif f and f.filename:

            if os.path.splitext(f.filename)[1].lower() not in ALLOWED:

                return fail(
                    "Unsupported file type. "
                    "Use mp3, wav, m4a, mp4, mkv, webm, ogg or flac."
                )

            media = (
                f"{uuid.uuid4().hex[:8]}_"
                f"{secure_filename(f.filename)}"
            )

            audio_path = os.path.join(
                UPLOADS,
                media
            )

            f.save(audio_path)

            (
                text,
                segs,
                raw,
                language,
                language_probability
            ) = transcribe(audio_path)

        else:

            return fail(
                "Upload a recording or paste a transcript."
            )

    except Exception as e:

        return fail(
            f"Processing failed: {e}. "
            "If the speech model could not be loaded, "
            "run \"python download_models.py\" once while online."
        )

    if not text:
        return fail("No speech was found in that recording.")

    summary, detailed = summarize_both(
        text,
        segs
    )

    r = {
        "mode": mode,
        "meeting_date": ds,
        "transcript": text,
        "media": media,
        "summary": summary,
        "detailed": detailed,
        "language": language,
        "language_probability": language_probability
    }

    # ---------- optional speaker identification ----------

    turns = None
    speaker_note = None

    if want_speakers:

        if not raw:

            if explicit:
                speaker_note = (
                    "Speaker identification needs an uploaded "
                    "recording, so it was skipped."
                )

        else:
            try:
                import diarize
                import time

                start_time = time.perf_counter()

                found = diarize.diarize(
                    audio_path,
                    num_speakers
                )

                print(
                    f"Speaker identification took "
                    f"{time.perf_counter() - start_time:.2f} seconds"
                )

                turns = diarize.rename(
                     diarize.merge_turns(
                     diarize.assign_speakers(raw, found)
                     ),
                     speaker_names
                 )
           

                for t in turns:
                    t["label"] = fmt_time(t["start"])

            except Exception as e:

                speaker_note = (
                    f"Speaker identification was skipped: {e}"
                )

    r["turns"] = turns
    r["speaker_note"] = speaker_note

    # ---------- meeting mode ----------

    if mode == "meeting":

        r["decisions"] = decisions(text)

        if turns:
            r["actions"] = actions_by_turn(
                turns,
                base
            )
        else:
            r["actions"] = extract_action_items(
                text,
                base
            )

    # ---------- lecture mode ----------

    else:

        r["concepts"] = concepts(text)

        r["actions"] = lecture_deadlines(
            text,
            base
        )

        sents = [
            s.text.strip()
            for s in nlp(text).sents
        ]

        pool = concepts(text, 15)

        r["flashcards"] = study.flashcards(
            sents,
            pool
        )

        r["quiz"] = study.quiz(
            r["flashcards"],
            pool
        )
    try:
        save_history(r)
    except Exception as e:
        print(f"History save failed: {e}", flush=True)

    state["r"] = r

    return redirect(url_for("home"))      

@app.get("/api/history")
def get_history():
    search = request.args.get("search", "").strip()
    mode = request.args.get("mode", "").strip()

    query = """
        SELECT id, title, mode, meeting_date, created_at
        FROM history
        WHERE 1=1
    """
    params = []

    if search:
        query += " AND search_text LIKE ?"
        params.append(f"%{search}%")

    if mode in ("meeting", "lecture"):
        query += " AND mode = ?"
        params.append(mode)

    query += " ORDER BY id DESC"

    with get_history_connection() as conn:
        rows = conn.execute(query, params).fetchall()

    return {
        "history": [dict(row) for row in rows]
    }


@app.get("/api/history/<int:history_id>")
def open_history(history_id):
    with get_history_connection() as conn:
        row = conn.execute(
            "SELECT result_json FROM history WHERE id = ?",
            (history_id,)
        ).fetchone()

    if row is None:
        return {"error": "History record not found"}, 404

    result = json.loads(row["result_json"])
    state["r"] = result

    return {"result": result}


@app.delete("/api/history/<int:history_id>")
def delete_history(history_id):
    with get_history_connection() as conn:
        cursor = conn.execute(
            "DELETE FROM history WHERE id = ?",
            (history_id,)
        )

    if cursor.rowcount == 0:
        return {"error": "History record not found"}, 404

    return {"message": "History record deleted"}


@app.delete("/api/history")
def clear_history():
    with get_history_connection() as conn:
        conn.execute("DELETE FROM history")

    return {"message": "History cleared"}
   

@app.get("/export/<kind>")
def export(kind):
    """
    Export the generated meeting or lecture report.
    ---
    tags:
      - Export
    parameters:
      - name: kind
        in: path
        type: string
        required: true
        enum: [txt, ics, cards, docx, pdf]
    responses:
      200:
        description: Export file generated successfully
      400:
        description: Generate a summary first
      404:
        description: Unknown export type
    """

    r = state["r"]

    if not r or "error" in r:
        return "Generate a summary first.", 400

    try:

        if kind == "txt":

            return Response(
                report_text(r),
                mimetype="text/plain",
                headers={
                    "Content-Disposition":
                    "attachment; filename=report.txt"
                }
            )

        if kind == "ics":

            return Response(
                make_ics(r["actions"]),
                mimetype="text/calendar",
                headers={
                    "Content-Disposition":
                    "attachment; filename=deadlines.ics"
                }
            )

        if kind == "cards":

            buf = StringIO()
            w = csv.writer(buf)

            for c in r.get("flashcards", []):

                w.writerow([
                    c["front"],
                    f"{c['back']} | {c['source']}"
                ])

            return Response(
                buf.getvalue().encode("utf-8"),
                mimetype="text/csv",
                headers={
                    "Content-Disposition":
                    "attachment; filename=flashcards.csv"
                }
            )

        if kind == "docx":

            return Response(
                make_docx(r),
                headers={
                    "Content-Type":
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    "Content-Disposition":
                    "attachment; filename=minutes.docx"
                }
            )

        if kind == "pdf":

            return Response(
                make_pdf(r),
                mimetype="application/pdf",
                headers={
                    "Content-Disposition":
                    "attachment; filename=minutes.pdf"
                }
            )

    except ImportError as e:

        return (
            f"Missing library: {e}. "
            "Run pip install -r requirements.txt",
            500
        )

    return "Unknown export type.", 404


@app.get("/media/<path:name>")
def media(name):
    """
    Retrieve an uploaded media file.
    ---
    tags:
      - Media
    parameters:
      - name: name
        in: path
        type: string
        required: true
    responses:
      200:
        description: Media file returned successfully
      404:
        description: File not found
    """

    return send_from_directory(
        UPLOADS,
        name
    )


if __name__ == "__main__":

    app.run(debug=True)
