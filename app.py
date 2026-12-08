"""MeetLens: meeting and lecture summarizer. Run with: python app.py"""
import csv
import hashlib
import os
import re
import uuid
import warnings
from bisect import bisect_right
from collections import Counter
from datetime import datetime, timedelta
from heapq import nlargest
from io import BytesIO, StringIO

import dateparser
import spacy
from flask import (Flask, Response, redirect, render_template,
                   request, send_from_directory, url_for)
from werkzeug.utils import secure_filename

import nlp_actions                      # action-item rules (nlp_actions.py)
import study                            # flashcards and quiz (study.py)
from nlp_actions import detect_priority, extract_action_items

warnings.filterwarnings("ignore", category=UserWarning)

app = Flask(__name__)
from flasgger import Swagger

swagger = Swagger(app)
app.config["MAX_CONTENT_LENGTH"] = 200 * 1024 * 1024
nlp = spacy.load("en_core_web_sm")
nlp_actions.nlp = nlp                   # reuse the loaded spaCy model

UPLOADS = "uploads"
os.makedirs(UPLOADS, exist_ok=True)
ALLOWED = {".mp3", ".wav", ".m4a", ".mp4", ".mkv", ".webm", ".ogg", ".flac"}
state = {"r": None}                     # latest result (single user, local app)
_model = {"m": None}


# ---------- speech to text ----------
def clean(text):
    return re.sub(r"\s+", " ", text).strip()


MODEL_DIR = os.path.join("models", "faster-whisper-base")   # filled by download_models.py


def transcribe(path):
    """Returns (text, segments)."""
    from faster_whisper import WhisperModel

    if _model["m"] is None:
        source = MODEL_DIR if os.path.isdir(MODEL_DIR) else "base"
        _model["m"] = WhisperModel(
            source,
            device="cpu",
            compute_type="int8",
            cpu_threads=8,
            num_workers=1
        )

    segments, info = _model["m"].transcribe(
        path,
        language="en",
        beam_size=3,
        vad_filter=True
    )

    detected_language = info.language
    language_probability = info.language_probability

    parts, segs, pos = [], [], 0

    for s in segments:
        t = clean(s.text)
        if t:
            segs.append((pos, s.start))
            parts.append(t)
            pos += len(t) + 1

    return " ".join(parts), segs


def fmt_time(sec):
    return f"{int(sec) // 60}:{int(sec) % 60:02d}"


# ---------- summary ----------

def summarize_both(text, segs=None):
    doc = nlp(text)
    sents = list(doc.sents)

    if not sents:
        return [], []

    freq = Counter(
        t.text.lower() for t in doc
        if not t.is_stop and not t.is_punct and t.text.strip()
    )

    top = max(freq.values()) if freq else 1

    score = {
        s: sum(freq.get(t.text.lower(), 0) / top for t in s)
        for s in sents
    }

    def make_summary(n):
        if len(sents) <= n:
            chosen = sents
        else:
            chosen = sorted(
                nlargest(n, score, key=score.get),
                key=lambda s: s.start
            )

        out = []
        offsets = [c for c, _ in segs] if segs else []

        for s in chosen:
            t = None
            if segs:
                idx = max(bisect_right(offsets, s.start_char) - 1, 0)
                t = segs[idx][1]

            out.append({
                "text": s.text.strip(),
                "time": t,
                "label": fmt_time(t) if t is not None else None
            })

        return out

    return make_summary(2), make_summary(6)



DECISION = ("decided", "agreed", "finalized", "approved", "settled on", "we will go with")
ASSIGN = ("assignment", "homework", "submit", "due", "exam", "quiz", "project", "test", "lab")


def decisions(text):
    return [s.text.strip() for s in nlp(text).sents
            if any(c in s.text.lower() for c in DECISION)]


def concepts(text, n=8):
    counts = Counter(c.text.lower().strip() for c in nlp(text).noun_chunks
                     if not c.root.is_stop and c.root.pos_ in ("NOUN", "PROPN")
                     and len(c.text) > 3)
    return [c for c, _ in counts.most_common(n)]


def lecture_deadlines(text, base):
    out = []
    for sent in nlp(text).sents:
        if not any(c in sent.text.lower() for c in ASSIGN):
            continue
        for e in sent.ents:
            if e.label_ in ("DATE", "TIME"):
                d = dateparser.parse(e.text, settings={"PREFER_DATES_FROM": "future",
                                                       "RELATIVE_BASE": base})
                if d:
                    iso = d.strftime("%Y-%m-%d")
                    out.append({"task": sent.text.strip(), "owner": "Students",
                                "deadline": d.strftime("%a, %b %d, %Y"),
                                "deadline_iso": iso,
                                "priority": detect_priority(sent.text, iso, base),
                                "confidence": "Medium"})
                    break
    return out


# ---------- exports ----------
def report_text(r):
    L = ["MEETING / LECTURE REPORT", "=" * 40, f"Mode: {r['mode']}   Date: {r['meeting_date']}",
         "", "SUMMARY:"]
    L += [f"- {'[' + p['label'] + '] ' if p['label'] else ''}{p['text']}" for p in r["summary"]]
    L += ["", "DETAILED SUMMARY:"]
    L += [f"- {p['text']}" for p in r.get("detailed", [])]
    L += ["", "DECISIONS:" if r["mode"] == "meeting" else "KEY CONCEPTS:"]
    L += [f"- {x}" for x in (r.get("decisions") or r.get("concepts") or ["None detected"])]
    L += ["", "ACTION ITEMS:", "-" * 40]
    for a in r["actions"]:
        L += [f"Task: {a['task']}", f"Owner: {a['owner']}",
              f"Deadline: {a['deadline']}", f"Priority: {a['priority']}", ""]
    if not r["actions"]:
        L.append("None.")
    return "\n".join(L).encode("utf-8")


def make_docx(r):
    from docx import Document
    d = Document()
    d.add_heading("Minutes of Meeting" if r["mode"] == "meeting" else "Lecture Notes", 0)
    d.add_paragraph(f"Date: {r['meeting_date']}")
    d.add_heading("Summary", 1)
    for p in r["summary"]:
        d.add_paragraph(p["text"], style="List Bullet")
    d.add_heading("Detailed summary", 1)
    for p in r.get("detailed", []):
        d.add_paragraph(p["text"], style="List Bullet")
    d.add_heading("Decisions" if r["mode"] == "meeting" else "Key concepts", 1)
    for x in (r.get("decisions") or r.get("concepts") or ["None detected."]):
        d.add_paragraph(x, style="List Bullet")
    d.add_heading("Action items", 1)
    if r["actions"]:
        t = d.add_table(rows=1, cols=4)
        t.style = "Table Grid"
        for c, h in zip(t.rows[0].cells, ("Task", "Owner", "Deadline", "Priority")):
            c.text = h
        for a in r["actions"]:
            cells = t.add_row().cells
            for c, v in zip(cells, (a["task"], a["owner"], a["deadline"], a["priority"])):
                c.text = v
    buf = BytesIO()
    d.save(buf)
    return buf.getvalue()


def make_pdf(r):
    from fpdf import FPDF
    pdf = FPDF()
    pdf.add_page()

    def w(text, size=11, bold=False, gap=0):
        pdf.set_font("Helvetica", "B" if bold else "", size)
        if gap:
            pdf.ln(gap)
        pdf.multi_cell(0, 6, str(text).encode("latin-1", "replace").decode("latin-1"),
                       new_x="LMARGIN", new_y="NEXT")

    w("Minutes of Meeting" if r["mode"] == "meeting" else "Lecture Notes", 18, True)
    w(f"Date: {r['meeting_date']}")
    w("Summary", 13, True, 4)
    for p in r["summary"]:
        w(f"- {p['text']}")
    w("Detailed summary", 13, True, 4)
    for p in r.get("detailed", []):
        w(f"- {p['text']}")
    w("Decisions" if r["mode"] == "meeting" else "Key concepts", 13, True, 4)
    for x in (r.get("decisions") or r.get("concepts") or ["None detected."]):
        w(f"- {x}")
    w("Action items", 13, True, 4)
    for i, a in enumerate(r["actions"], 1):
        w(f"{i}. {a['task']}", bold=True)
        w(f"    {a['owner']}  |  {a['deadline']}  |  {a['priority']}")
    return bytes(pdf.output())


def make_ics(items):
    def esc(t):
        return t.replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace("\n", "\\n")

    def fold(line):
        return "\r\n ".join(line[i:i + 70] for i in range(0, len(line), 70))

    stamp = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    L = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//MeetLens//EN", "CALSCALE:GREGORIAN"]
    for a in items:
        iso = a.get("deadline_iso")
        if not iso:
            continue
        end = (datetime.strptime(iso, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y%m%d")
        uid = hashlib.sha1(f"{a['owner']}|{a['task']}|{iso}".lower().encode()).hexdigest()
        L += ["BEGIN:VEVENT", f"UID:{uid}@meetlens", f"DTSTAMP:{stamp}",
              f"DTSTART;VALUE=DATE:{iso.replace('-', '')}", f"DTEND;VALUE=DATE:{end}",
              fold("SUMMARY:" + esc(f"[{a['priority']}] {a['owner']}: {a['task']}")),
              "BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:Deadline", "TRIGGER:-P1D", "END:VALARM",
              "END:VEVENT"]
    L.append("END:VCALENDAR")
    return "\r\n".join(L).encode("utf-8")


# ---------- routes ----------
def fail(msg):
    state["r"] = {"error": msg}
    return redirect(url_for("home"))

@app.get("/")
def home():
    """
    Display the home page.
    ---
    tags:
      - Home
    responses:
      200:
        description: Home page displayed successfully
    """
    return render_template("index.html", r=state["r"])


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
        description: Pasted transcript text
      - name: media_file
        in: formData
        type: file
        required: false
        description: Audio recording
    responses:
      302:
        description: Redirects to the home page after processing
    """

    mode = "lecture" if request.form.get("mode") == "lecture" else "meeting"
    ds = request.form.get("meeting_date") or datetime.now().strftime("%Y-%m-%d")

    mode = "lecture" if request.form.get("mode") == "lecture" else "meeting"
    ds = request.form.get("meeting_date") or datetime.now().strftime("%Y-%m-%d")
    try:
        base = datetime.strptime(ds, "%Y-%m-%d")
    except ValueError:
        return fail("Enter the date as year-month-day.")

    pasted = request.form.get("transcript", "").strip()
    f = request.files.get("media_file")
    segs, media = None, None
    try:
        if pasted:
            text = clean(pasted)
        elif f and f.filename:
            if os.path.splitext(f.filename)[1].lower() not in ALLOWED:
                return fail("Unsupported file type. Use mp3, wav, m4a, mp4, mkv, webm, ogg or flac.")
            media = f"{uuid.uuid4().hex[:8]}_{secure_filename(f.filename)}"
            path = os.path.join(UPLOADS, media)
            f.save(path)
            text, segs = transcribe(path)
        else:
            return fail("Upload a recording or paste a transcript.")
    except Exception as e:  # noqa: BLE001 (show a friendly message, e.g. ffmpeg missing)
        return fail(f"Processing failed: {e}. If the speech model could not be loaded, run \"python download_models.py\" once while online.")
    if not text:
        return fail("No speech was found in that recording.")
    summary, detailed = summarize_both(text, segs)

    r = {
        "mode": mode,
        "meeting_date": ds,
        "transcript": text,
        "media": media,
        "summary": summary,
        "detailed": detailed,
    }
    if mode == "meeting":
        r["decisions"] = decisions(text)
        r["actions"] = extract_action_items(text, base)
    else:
        r["concepts"] = concepts(text)
        r["actions"] = lecture_deadlines(text, base)
        sents = [s.text.strip() for s in nlp(text).sents]
        pool = concepts(text, 15)
        r["flashcards"] = study.flashcards(sents, pool)
        r["quiz"] = study.quiz(r["flashcards"], pool)
    state["r"] = r
    return redirect(url_for("home"))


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
        description: Export format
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
            return Response(report_text(r), mimetype="text/plain",
                            headers={"Content-Disposition": "attachment; filename=report.txt"})
        if kind == "ics":
            return Response(make_ics(r["actions"]), mimetype="text/calendar",
                            headers={"Content-Disposition": "attachment; filename=deadlines.ics"})
        if kind == "cards":
            buf = StringIO()
            w = csv.writer(buf)
            for c in r.get("flashcards", []):
                w.writerow([c["front"], f"{c['back']} | {c['source']}"])
            return Response(buf.getvalue().encode("utf-8"), mimetype="text/csv",
                            headers={"Content-Disposition": "attachment; filename=flashcards.csv"})
        if kind == "docx":
            return Response(make_docx(r), headers={
                "Content-Type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "Content-Disposition": "attachment; filename=minutes.docx"})
        if kind == "pdf":
            return Response(make_pdf(r), mimetype="application/pdf",
                            headers={"Content-Disposition": "attachment; filename=minutes.pdf"})
    except ImportError as e:
        return f"Missing library: {e}. Run pip install -r requirements.txt", 500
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
        description: Uploaded media filename
    responses:
      200:
        description: Media file returned successfully
      404:
        description: File not found
    """
    return send_from_directory(UPLOADS, name)





if __name__ == "__main__":
    app.run(debug=True)