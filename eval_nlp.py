"""eval_nlp.py: evaluates action-item extraction and summaries against a hand-labeled gold file.

Usage:  python eval_nlp.py [path to gold json]      (default: data/nlp_gold.json)

Gold file format:
{"samples": [{"id": "s1", "mode": "meeting" or "lecture", "meeting_date": "YYYY-MM-DD",
              "transcript": "...", "reference_summary": "... (optional)",
              "action_items": [{"task": "...", "owner": "...",
                                "deadline_iso": "YYYY-MM-DD" or null,
                                "priority": "High" or "Medium" or "Low"}]}]}

Outputs: printed results, reports/nlp_eval.md and reports/nlp_eval.csv"""
import csv
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime
from difflib import SequenceMatcher

MATCH_THRESHOLD = 0.70   # text similarity needed to count a task as matched
PRIORITIES = ("High", "Medium", "Low")


# ---- ADAPTER: edit these two functions if your code lives elsewhere ----
def predict_items(transcript, mode, date_str):
    d = datetime.strptime(date_str, "%Y-%m-%d")
    if mode == "meeting":
        from nlp_actions import extract_action_items
        return extract_action_items(transcript, d)
    from app import lecture_deadlines
    return lecture_deadlines(transcript, d)


def predict_summary(transcript):
    from app import summarize
    return " ".join(p["text"] for p in summarize(transcript, 2))
# -------------------------------------------------------------------------


def validate(data):
    """Returns a list of readable problems with the gold file (empty list = fine)."""
    errors = []
    if not isinstance(data, dict) or not isinstance(data.get("samples"), list) or not data["samples"]:
        return ['The file must be a JSON object with a non-empty "samples" list.']
    for i, s in enumerate(data["samples"], 1):
        tag = f"sample {i} ({s.get('id', '?') if isinstance(s, dict) else '?'})"
        if not isinstance(s, dict):
            errors.append(f"{tag}: must be an object")
            continue
        for key in ("id", "mode", "meeting_date", "transcript", "action_items"):
            if key not in s:
                errors.append(f"{tag}: missing \"{key}\"")
        if s.get("mode") not in ("meeting", "lecture"):
            errors.append(f"{tag}: mode must be \"meeting\" or \"lecture\"")
        try:
            datetime.strptime(str(s.get("meeting_date")), "%Y-%m-%d")
        except ValueError:
            errors.append(f"{tag}: meeting_date must look like 2026-11-16")
        items = s.get("action_items")
        if not isinstance(items, list):
            errors.append(f"{tag}: action_items must be a list")
            continue
        for j, it in enumerate(items, 1):
            if not isinstance(it, dict) or not it.get("task") or not it.get("owner"):
                errors.append(f"{tag}, item {j}: needs \"task\" and \"owner\"")
                continue
            if it.get("priority") not in PRIORITIES:
                errors.append(f"{tag}, item {j}: priority must be High, Medium or Low")
            iso = it.get("deadline_iso")
            if iso is not None:
                try:
                    datetime.strptime(str(iso), "%Y-%m-%d")
                except ValueError:
                    errors.append(f"{tag}, item {j}: deadline_iso must be null or like 2026-11-30")
    return errors


def norm(text, owner=""):
    """Lowercase, drop punctuation and the owner's name, so wording differences matter less."""
    text = re.sub(r"[^\w\s]", " ", str(text).lower())
    if owner:
        text = re.sub(rf"\b{re.escape(str(owner).lower())}\b", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def similarity(a, b):
    return SequenceMatcher(None, a, b).ratio()


def match_items(gold, pred):
    """One-to-one greedy matching, best similarity first. Returns (matched, missed, extra)."""
    pairs = []
    for gi, g in enumerate(gold):
        for pi, p in enumerate(pred):
            sim = similarity(norm(g["task"], g["owner"]), norm(p.get("task", ""), p.get("owner", "")))
            if sim >= MATCH_THRESHOLD:
                pairs.append((sim, gi, pi))
    pairs.sort(reverse=True)
    used_g, used_p, matched = set(), set(), []
    for _sim, gi, pi in pairs:
        if gi in used_g or pi in used_p:
            continue
        used_g.add(gi)
        used_p.add(pi)
        matched.append((gold[gi], pred[pi]))
    missed = [g for i, g in enumerate(gold) if i not in used_g]
    extra = [p for i, p in enumerate(pred) if i not in used_p]
    return matched, missed, extra


def main(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    problems = validate(data)
    if problems:
        print("The gold file has problems:")
        for p in problems:
            print("  -", p)
        sys.exit(1)

    samples = data["samples"]
    if data.get("note"):
        print(f"NOTE in file: {data['note']}\n")
    if len(samples) < 10:
        print(f"NOTE: only {len(samples)} gold samples. Results are indicative, not conclusive.\n")

    try:
        from rouge_score import rouge_scorer
        scorer = rouge_scorer.RougeScorer(["rouge1", "rouge2", "rougeL"], use_stemmer=True)
    except ImportError:
        scorer = None
        print("rouge-score is not installed, so summaries will be skipped (pip install rouge-score).\n")

    tp = fn = fp = 0
    owner_ok = date_ok = prio_ok = matched_total = 0
    confusion = Counter()
    rouge_rows, per_sample = [], []
    detail_lines = []

    for s in samples:
        pred = predict_items(s["transcript"], s["mode"], s["meeting_date"])
        matched, missed, extra = match_items(s["action_items"], pred)

        tp += len(matched)
        fn += len(missed)
        fp += len(extra)
        for g, p in matched:
            matched_total += 1
            owner_ok += str(g["owner"]).strip().lower() == str(p.get("owner", "")).strip().lower()
            date_ok += (g.get("deadline_iso") or None) == (p.get("deadline_iso") or None)
            prio_ok += g["priority"] == p.get("priority")
            confusion[(g["priority"], p.get("priority"))] += 1

        line = f"{s['id']}: matched {len(matched)}, missed {len(missed)}, extra {len(extra)}"
        print(line)
        detail_lines.append(line)
        for g in missed:
            m = f"    MISSED: {g['owner']}: {g['task']}"
            print(m)
            detail_lines.append(m)
        for p in extra:
            m = f"    EXTRA : {p.get('owner')}: {p.get('task')}"
            print(m)
            detail_lines.append(m)

        row = {"id": s["id"], "mode": s["mode"], "gold": len(s["action_items"]), "predicted": len(pred),
               "matched": len(matched), "missed": len(missed), "extra": len(extra)}
        if scorer and s.get("reference_summary"):
            sc = scorer.score(s["reference_summary"], predict_summary(s["transcript"]))
            scores = {k: v.fmeasure for k, v in sc.items()}
            rouge_rows.append(scores)
            row.update({k: round(v, 3) for k, v in scores.items()})
        per_sample.append(row)

    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0

    md = ["# NLP evaluation", "", f"Samples: {len(samples)}   Match threshold: {MATCH_THRESHOLD}", "",
          "## Action items", "", "| Metric | Value |", "|---|---|",
          f"| Precision | {precision:.3f} |", f"| Recall | {recall:.3f} |", f"| F1 | {f1:.3f} |"]
    print("\n=== ACTION ITEMS ===")
    print(f"Precision {precision:.3f}   Recall {recall:.3f}   F1 {f1:.3f}")
    if matched_total:
        o, d, p = owner_ok / matched_total, date_ok / matched_total, prio_ok / matched_total
        print(f"Owner accuracy    {o:.3f}  (on matched items)")
        print(f"Deadline accuracy {d:.3f}  (exact date)")
        print(f"Priority accuracy {p:.3f}")
        md += [f"| Owner accuracy (matched items) | {o:.3f} |", f"| Deadline accuracy (exact date) | {d:.3f} |",
               f"| Priority accuracy | {p:.3f} |", "", "### Priority confusion (gold to predicted)", "",
               "| Gold | Predicted | Count |", "|---|---|---|"]
        print("Priority confusion (gold -> predicted):")
        for (g, p_), n in sorted(confusion.items(), key=lambda x: (str(x[0][0]), str(x[0][1]))):
            print(f"    {g} -> {p_}: {n}")
            md.append(f"| {g} | {p_} | {n} |")

    if rouge_rows:
        md += ["", "## Summaries (ROUGE F1, mean)", "", "| Metric | Score |", "|---|---|"]
        print("\n=== SUMMARY (ROUGE F1, mean) ===")
        for k in ("rouge1", "rouge2", "rougeL"):
            mean = sum(r[k] for r in rouge_rows) / len(rouge_rows)
            print(f"{k}: {mean:.3f}")
            md.append(f"| {k} | {mean:.3f} |")

    md += ["", "## Missed and extra items", "", "```"] + detail_lines + ["```"]

    os.makedirs("reports", exist_ok=True)
    with open(os.path.join("reports", "nlp_eval.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    fields = sorted({k for r in per_sample for k in r}, key=lambda k: list(per_sample[0]).index(k)
                    if k in per_sample[0] else 99)
    with open(os.path.join("reports", "nlp_eval.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(per_sample)
    print("\nSaved reports/nlp_eval.md and reports/nlp_eval.csv")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join("data", "nlp_gold.json"))