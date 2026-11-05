from flask import (Flask, render_template, Response, request,
                   redirect, url_for, send_from_directory, jsonify)
from werkzeug.utils import secure_filename
from bisect import bisect_right
from collections import Counter
from datetime import datetime
from heapq import nlargest
from io import BytesIO
import os
import re
import warnings

import dateparser
import spacy
import whisper

warnings.filterwarnings("ignore", category=UserWarning)

app = Flask(__name__)
nlp = spacy.load("en_core_web_sm")

UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

state = {"result": None}   # latest result, used by the page and downloads
_model = {"m": None}       # Whisper model, loaded once

PRIORITIES = ("High", "Medium", "Low")


# ---------- TRANSCRIPTION ----------
def clean_transcript(text):
    return re.sub(r"\s+", " ", text).strip()


def transcribe(path):
    """Returns (transcript_text, segments). Segments map text offsets to audio time."""
    if _model["m"] is None:
        _model["m"] = whisper.load_model("small")
    result = _model["m"].transcribe(path, language="en")

    parts, segments, pos = [], [], 0
    for seg in result["segments"]:
        text = clean_transcript(seg["text"])
        if not text:
            continue
        segments.append({"char_start": pos, "start": seg["start"]})
        parts.append(text)
        pos += len(text) + 1
    return " ".join(parts), segments


def fmt_time(sec):
    sec = int(sec)
    return f"{sec // 60}:{sec % 60:02d}"


def time_for_offset(segments, offset):
    starts = [s["char_start"] for s in segments]
    i = bisect_right(starts, offset) - 1
    return segments[max(i, 0)]["start"]


# ---------- SUMMARIZATION ----------
def summarize_points(text, num_sentences, segments=None):
    doc = nlp(text)
    sentences = list(doc.sents)

    if len(sentences) <= num_sentences:
        chosen = sentences
    else:
        freq = Counter(t.text.lower() for t in doc
                       if not t.is_stop and not t.is_punct and t.text.strip())
        top = max(freq.values()) if freq else 1
        scores = {s: sum(freq.get(t.text.lower(), 0) / top for t in s)
                  for s in sentences}
        chosen = sorted(nlargest(num_sentences, scores, key=scores.get),
                        key=lambda s: s.start)

    points = []
    for s in chosen:
        t = time_for_offset(segments, s.start_char) if segments else None
        points.append({
            "text": s.text.strip(),
            "time": t,
            "label": fmt_time(t) if t is not None else None,
        })
    return points


def point_line(p):
    return f"[{p['label']}] {p['text']}" if p["label"] else p["text"]


# ---------- PRIORITY ----------
URGENT_RE = re.compile(
    r"\b(urgent|urgently|asap|immediately|critical|right away|today|tonight|tomorrow|eod|end of day)\b",
    re.IGNORECASE)
LOW_RE = re.compile(
    r"\b(whenever|eventually|sometime|when you can|if possible|optional|no rush|low priority)\b",
    re.IGNORECASE)


def detect_priority(text, deadline_iso, meeting_date):
    """Keyword cues first, then how close the deadline is to the meeting date."""
    if URGENT_RE.search(text):
        return "High"
    if LOW_RE.search(text):
        return "Low"
    if deadline_iso:
        days = (datetime.strptime(deadline_iso, "%Y-%m-%d") - meeting_date).days
        if days <= 2:
            return "High"
        if days > 14:
            return "Low"
    return "Medium"


# ---------- MEETING MODE ----------
ACTION_CUES = ("will", "should", "need", "must", "going to",
               "has to", "please", "can you")
DECISION_CUES = ("decided", "agreed", "finalized", "approved",
                 "we will go with", "settled on")


def clean_task_text(sentence, owner):
    task = sentence.strip()
    if owner:
        task = re.sub(rf"^{re.escape(owner)}\s*", "", task, flags=re.IGNORECASE)
    for phrase in ("will ", "needs to ", "should ", "has to ",
                   "is going to ", "must "):
        if task.lower().startswith(phrase):
            task = task[len(phrase):]
            break
    return task[0].upper() + task[1:] if task else task


def resolve_date(phrase, meeting_date):
    return dateparser.parse(
        phrase,
        settings={"PREFER_DATES_FROM": "future", "RELATIVE_BASE": meeting_date},
    )


def extract_action_items(text, meeting_date):
    doc = nlp(text)
    items = []
    for sent in doc.sents:
        s = nlp(sent.text)
        owner = next((e.text for e in s.ents if e.label_ == "PERSON"), None)
        if not owner:
            continue
        if not any(cue in sent.text.lower() for cue in ACTION_CUES):
            continue

        deadline_iso, deadline_show = None, "Not specified"
        for e in s.ents:
            if e.label_ in ("DATE", "TIME"):
                parsed = resolve_date(e.text, meeting_date)
                if parsed:
                    deadline_iso = parsed.strftime("%Y-%m-%d")
                    deadline_show = parsed.strftime("%a, %b %d, %Y")
                    break

        items.append({
            "task": clean_task_text(sent.text, owner),
            "owner": owner,
            "deadline": deadline_show,
            "deadline_iso": deadline_iso,
            "priority": detect_priority(sent.text, deadline_iso, meeting_date),
        })
    return items


def extract_decisions(text):
    doc = nlp(text)
    return [s.text.strip() for s in doc.sents
            if any(c in s.text.lower() for c in DECISION_CUES)]


# ---------- LECTURE MODE ----------
ASSIGNMENT_CUES = ("assignment", "homework", "submit", "due",
                   "exam", "quiz", "project", "test")


def extract_key_concepts(text, n=8):
    doc = nlp(text)
    counts = Counter(
        chunk.text.lower().strip()
        for chunk in doc.noun_chunks
        if not chunk.root.is_stop
        and chunk.root.pos_ in ("NOUN", "PROPN")
        and len(chunk.text) > 3
    )
    return [c for c, _ in counts.most_common(n)]


def extract_assignment_deadlines(text, meeting_date):
    doc = nlp(text)
    out = []
    for sent in doc.sents:
        if not any(c in sent.text.lower() for c in ASSIGNMENT_CUES):
            continue
        s = nlp(sent.text)
        for e in s.ents:
            if e.label_ in ("DATE", "TIME"):
                parsed = resolve_date(e.text, meeting_date)
                if parsed:
                    iso = parsed.strftime("%Y-%m-%d")
                    out.append({
                        "task": sent.text.strip(),
                        "owner": "Students",
                        "deadline": parsed.strftime("%a, %b %d, %Y"),
                        "deadline_iso": iso,
                        "priority": detect_priority(sent.text, iso, meeting_date),
                    })
                    break
    return out


# ---------- EXPORTS ----------
def generate_report_text(r):
    lines = ["MEETING/LECTURE REPORT", "=" * 40,
             f"Mode: {r['mode']}   Date: {r['meeting_date']}", "",
             "SHORT SUMMARY:"]
    lines += [f"- {point_line(p)}" for p in r["short_summary"]]
    lines += ["", "DETAILED SUMMARY:"]
    lines += [f"- {point_line(p)}" for p in r["detailed_summary"]]
    lines.append("")

    if r["mode"] == "meeting":
        lines.append("DECISIONS:")
        lines += [f"- {d}" for d in r["decisions"]] or ["- None detected"]
    else:
        lines += ["KEY CONCEPTS:", ", ".join(r["concepts"]) or "None detected"]

    lines += ["", "ACTION ITEMS / DEADLINES:", "-" * 40]
    for it in r["items"]:
        lines += [f"Task: {it['task']}", f"Owner: {it['owner']}",
                  f"Deadline: {it['deadline']}", f"Priority: {it['priority']}", ""]
    if not r["items"]:
        lines.append("None detected.")
    return "\n".join(lines)


def build_docx(r):
    from docx import Document
    doc = Document()
    title = "Minutes of Meeting" if r["mode"] == "meeting" else "Lecture Notes"
    doc.add_heading(title, 0)
    doc.add_paragraph(f"Date: {r['meeting_date']}")

    doc.add_heading("Summary", 1)
    for p in r["short_summary"]:
        doc.add_paragraph(point_line(p), style="List Bullet")

    doc.add_heading("Detailed summary", 1)
    for p in r["detailed_summary"]:
        doc.add_paragraph(point_line(p), style="List Bullet")

    if r["mode"] == "meeting":
        doc.add_heading("Decisions", 1)
        if r["decisions"]:
            for d in r["decisions"]:
                doc.add_paragraph(d, style="List Bullet")
        else:
            doc.add_paragraph("None detected.")
    else:
        doc.add_heading("Key concepts", 1)
        doc.add_paragraph(", ".join(r["concepts"]) or "None detected.")

    doc.add_heading("Action items" if r["mode"] == "meeting" else "Assignment deadlines", 1)
    if r["items"]:
        table = doc.add_table(rows=1, cols=4)
        table.style = "Table Grid"
        for cell, label in zip(table.rows[0].cells, ("Task", "Owner", "Deadline", "Priority")):
            cell.text = label
            for run in cell.paragraphs[0].runs:
                run.bold = True
        for it in r["items"]:
            cells = table.add_row().cells
            cells[0].text = it["task"]
            cells[1].text = it["owner"]
            cells[2].text = it["deadline"]
            cells[3].text = it["priority"]
    else:
        doc.add_paragraph("None detected.")

    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def pdf_safe(text):
    # built-in PDF fonts only support Latin-1, so replace anything else
    return str(text).encode("latin-1", "replace").decode("latin-1")


def build_pdf(r):
    from fpdf import FPDF
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    def write(text, size=11, bold=False, color=(0, 0, 0), gap=0):
        pdf.set_font("Helvetica", "B" if bold else "", size)
        pdf.set_text_color(*color)
        if gap:
            pdf.ln(gap)
        pdf.multi_cell(0, 6 if size <= 12 else 9, pdf_safe(text),
                       new_x="LMARGIN", new_y="NEXT")

    navy = (30, 58, 138)
    title = "Minutes of Meeting" if r["mode"] == "meeting" else "Lecture Notes"
    write(title, size=20, bold=True, color=navy)
    write(f"Date: {r['meeting_date']}", color=(90, 100, 120))

    write("Summary", size=13, bold=True, color=navy, gap=4)
    for p in r["short_summary"]:
        write(f"- {point_line(p)}")

    write("Detailed summary", size=13, bold=True, color=navy, gap=4)
    for p in r["detailed_summary"]:
        write(f"- {point_line(p)}")

    if r["mode"] == "meeting":
        write("Decisions", size=13, bold=True, color=navy, gap=4)
        for d in r["decisions"] or ["None detected."]:
            write(f"- {d}")
    else:
        write("Key concepts", size=13, bold=True, color=navy, gap=4)
        write(", ".join(r["concepts"]) or "None detected.")

    write("Action items" if r["mode"] == "meeting" else "Assignment deadlines",
          size=13, bold=True, color=navy, gap=4)
    if r["items"]:
        for i, it in enumerate(r["items"], 1):
            write(f"{i}. {it['task']}", bold=True)
            write(f"    Owner: {it['owner']}   |   Deadline: {it['deadline']}   |   Priority: {it['priority']}",
                  color=(90, 100, 120))
    else:
        write("None detected.")

    return bytes(pdf.output())


def generate_ics(items):
    def esc(t):
        return t.replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;")

    ics_priority = {"High": 1, "Medium": 5, "Low": 9}
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//MeetingSummarizer//EN"]
    stamp = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    for i, it in enumerate(items):
        if not it["deadline_iso"]:
            continue
        d = it["deadline_iso"].replace("-", "")
        lines += ["BEGIN:VEVENT",
                  f"UID:{i}-{d}@meetingsummarizer",
                  f"DTSTAMP:{stamp}",
                  f"DTSTART;VALUE=DATE:{d}",
                  f"SUMMARY:{esc(it['owner'] + ': ' + it['task'])}",
                  f"PRIORITY:{ics_priority.get(it['priority'], 5)}",
                  "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines)


# ---------- ROUTES ----------
def ready_result():
    r = state["result"]
    return r if r and "error" not in r else None


@app.route("/")
def home():
    return render_template("index.html", r=state["result"])


@app.route("/process", methods=["POST"])
def process():
    mode = request.form.get("mode", "meeting")
    date_str = request.form.get("meeting_date") or datetime.now().strftime("%Y-%m-%d")
    meeting_date = datetime.strptime(date_str, "%Y-%m-%d")

    pasted = request.form.get("transcript", "").strip()
    file = request.files.get("media_file")
    segments, media = None, None

    try:
        if pasted:
            transcript = clean_transcript(pasted)
        elif file and file.filename:
            media = secure_filename(file.filename)
            path = os.path.join(UPLOAD_FOLDER, media)
            file.save(path)
            transcript, segments = transcribe(path)
        else:
            state["result"] = {"error": "Please upload a file or paste a transcript."}
            return redirect(url_for("home"))
    except Exception as e:
        state["result"] = {"error": f"Processing failed: {e}"}
        return redirect(url_for("home"))

    result = {
        "mode": mode,
        "meeting_date": date_str,
        "transcript": transcript,
        "media": media,
        "short_summary": summarize_points(transcript, 2, segments),
        "detailed_summary": summarize_points(transcript, 6, segments),
    }
    if mode == "meeting":
        result["decisions"] = extract_decisions(transcript)
        result["items"] = extract_action_items(transcript, meeting_date)
    else:
        result["concepts"] = extract_key_concepts(transcript)
        result["items"] = extract_assignment_deadlines(transcript, meeting_date)

    state["result"] = result
    return redirect(url_for("home"))


@app.route("/items", methods=["POST"])
def update_items():
    """Receives the edited action-item table and replaces the stored items."""
    r = ready_result()
    data = request.get_json(silent=True)
    if r is None or not isinstance(data, list):
        return jsonify(ok=False), 400

    cleaned = []
    for row in data[:200]:
        if not isinstance(row, dict):
            continue
        task = str(row.get("task") or "").strip()[:500]
        if not task:
            continue
        owner = str(row.get("owner") or "").strip()[:80] or "Unassigned"

        iso = str(row.get("deadline_iso") or "").strip()
        try:
            d = datetime.strptime(iso, "%Y-%m-%d")
            show = d.strftime("%a, %b %d, %Y")
        except ValueError:
            iso, show = None, "Not specified"

        priority = row.get("priority")
        if priority not in PRIORITIES:
            priority = "Medium"

        cleaned.append({"task": task, "owner": owner, "deadline": show,
                        "deadline_iso": iso, "priority": priority})

    r["items"] = cleaned
    return jsonify(ok=True, count=len(cleaned))


@app.route("/download")
def download_txt():
    r = ready_result()
    if not r:
        return "Nothing to download yet.", 400
    return Response(generate_report_text(r), mimetype="text/plain",
                    headers={"Content-Disposition": "attachment; filename=report.txt"})


@app.route("/download/docx")
def download_docx():
    r = ready_result()
    if not r:
        return "Nothing to download yet.", 400
    try:
        data = build_docx(r)
    except ImportError:
        return "Missing library. Run: pip install python-docx", 500
    return Response(
        data,
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": "attachment; filename=minutes.docx"})


@app.route("/download/pdf")
def download_pdf():
    r = ready_result()
    if not r:
        return "Nothing to download yet.", 400
    try:
        data = build_pdf(r)
    except ImportError:
        return "Missing library. Run: pip install fpdf2", 500
    return Response(data, mimetype="application/pdf",
                    headers={"Content-Disposition": "attachment; filename=minutes.pdf"})


@app.route("/calendar")
def calendar():
    r = ready_result()
    if not r:
        return "Nothing to export yet.", 400
    return Response(generate_ics(r["items"]), mimetype="text/calendar",
                    headers={"Content-Disposition": "attachment; filename=action_items.ics"})


@app.route("/media/<path:filename>")
def media(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)


if __name__ == "__main__":
    app.run(debug=True)