from flask import Flask, render_template, Response, request, redirect, url_for
import whisper
import spacy
import dateparser
from datetime import datetime
import re
import warnings
from collections import Counter
from heapq import nlargest
import os

warnings.filterwarnings("ignore", category=UserWarning)

app = Flask(__name__)
nlp = spacy.load("en_core_web_sm")

UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

TRANSCRIPT_CACHE_FILE = "transcript_cache.txt"

# ---------- TRANSCRIPTION ----------
def clean_transcript(text):
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

def get_transcript(audio_path, model_size="small"):
    model = whisper.load_model(model_size)
    result = model.transcribe(audio_path, language="en")
    transcript = clean_transcript(result["text"])

    with open(TRANSCRIPT_CACHE_FILE, "w", encoding="utf-8") as f:
        f.write(transcript)

    return transcript


# ---------- SUMMARIZATION ----------
def summarize_text(text, num_sentences=3):
    doc = nlp(text)
    sentences = list(doc.sents)

    if len(sentences) <= num_sentences:
        return text

    word_freq = Counter()
    for token in doc:
        if not token.is_stop and not token.is_punct and token.text.strip():
            word_freq[token.text.lower()] += 1

    if not word_freq:
        return text

    max_freq = max(word_freq.values())
    for word in word_freq:
        word_freq[word] /= max_freq

    sent_scores = {}
    for sent in sentences:
        score = sum(word_freq.get(token.text.lower(), 0) for token in sent)
        sent_scores[sent] = score

    top_sentences = nlargest(num_sentences, sent_scores, key=sent_scores.get)
    top_sentences = sorted(top_sentences, key=lambda s: s.start)

    return " ".join(sent.text.strip() for sent in top_sentences)


# ---------- ACTION ITEMS ----------
def clean_task_text(sentence_text, owner):
    task = sentence_text.strip()
    if owner and owner != "Unknown":
        task = re.sub(rf"^{re.escape(owner)}\s*", "", task, flags=re.IGNORECASE)
    lead_ins = ["will ", "needs to ", "should ", "has to ", "is going to ", "must "]
    for phrase in lead_ins:
        if task.lower().startswith(phrase):
            task = task[len(phrase):]
            break
    return task[0].upper() + task[1:] if task else task

def extract_action_items(text):
    doc = nlp(text)
    results = []

    for sent in doc.sents:
        sent_doc = nlp(sent.text)

        owner = None
        for ent in sent_doc.ents:
            if ent.label_ == "PERSON":
                owner = ent.text
                break

        deadline = None
        for ent in sent_doc.ents:
            if ent.label_ in ("DATE", "TIME"):
                parsed = dateparser.parse(
                    ent.text,
                    settings={"PREFER_DATES_FROM": "future", "RELATIVE_BASE": datetime.now()}
                )
                if parsed:
                    deadline = parsed.strftime("%b %d, %Y")
                break

        if owner and deadline:
            clean_task = clean_task_text(sent.text, owner)
            results.append({
                "task": clean_task,
                "owner": owner,
                "deadline": deadline
            })

    return results


# ---------- REPORT ----------
def generate_report_text(summary, action_items):
    lines = []
    lines.append("MEETING/LECTURE SUMMARY REPORT")
    lines.append("=" * 40)
    lines.append("")
    lines.append("SUMMARY:")
    lines.append(summary)
    lines.append("")
    lines.append("ACTION ITEMS:")
    lines.append("-" * 40)
    if action_items:
        for item in action_items:
            lines.append(f"Task: {item['task']}")
            lines.append(f"Owner: {item['owner']}")
            lines.append(f"Deadline: {item['deadline']}")
            lines.append("")
    else:
        lines.append("No action items detected.")
    return "\n".join(lines)


# ---------- PIPELINE ----------
def run_pipeline(audio_path):
    try:
        transcript = get_transcript(audio_path)
    except Exception as e:
        return f"Error transcribing audio: {e}", []

    summary = summarize_text(transcript, num_sentences=3)
    action_items = extract_action_items(transcript)
    return summary, action_items


# Keeps track of the last uploaded file so /download can reuse it
last_uploaded_path = {"path": None}


@app.route("/", methods=["GET"])
def home():
    if last_uploaded_path["path"] is None:
        return render_template("index.html", summary=None, action_items=None)

    summary, action_items = run_pipeline(last_uploaded_path["path"])
    return render_template("index.html", summary=summary, action_items=action_items)


@app.route("/upload", methods=["POST"])
def upload_audio():
    file = request.files.get("audio_file")
    if file and file.filename:
        filepath = os.path.join(app.config["UPLOAD_FOLDER"], file.filename)
        file.save(filepath)
        last_uploaded_path["path"] = filepath
    return redirect(url_for("home"))


@app.route("/download")
def download_report():
    if last_uploaded_path["path"] is None:
        return "No audio uploaded yet.", 400

    summary, action_items = run_pipeline(last_uploaded_path["path"])
    report_text = generate_report_text(summary, action_items)

    return Response(
        report_text,
        mimetype="text/plain",
        headers={"Content-Disposition": "attachment; filename=meeting_report.txt"}
    )


if __name__ == "__main__":
    app.run(debug=True)