"""
MeetLens - NLP Evaluation CLI.
Evaluates extraction of action items, decisions, concepts, and summaries against gold standards.
"""

import csv
from datetime import datetime
import difflib
import json
import os
from pathlib import Path
import re
import string
import sys

# Import NLP extraction functions from app.py
from app import (
    extract_action_items,
    extract_assignment_deadlines,
    extract_decisions,
    extract_key_concepts,
    summarize_points,
    detect_priority
)


def normalize_task_for_matching(task: str, owner: str = "") -> str:
    """
    Normalizes task string for fuzzy SequenceMatcher comparison:
    - Lowercase
    - Strip owner name
    - Strip punctuation
    - Collapse whitespace
    """
    if not task:
        return ""
    text = task.lower()
    if owner:
        text = re.sub(rf"\b{re.escape(owner.lower())}\b", "", text)
    text = text.translate(str.maketrans("", "", string.punctuation))
    text = re.sub(r"\s+", " ", text).strip()
    return text


def match_action_items(pred_items, gold_items, threshold=0.70):
    """
    Greedy best-first one-to-one matching between predicted and gold action items.
    Matching criteria: difflib.SequenceMatcher.ratio() >= threshold on normalized task text.

    Returns:
        matched_pairs: list of tuples (pred_dict, gold_dict, similarity_score)
        unmatched_preds: list of pred_dicts with no gold match
        unmatched_golds: list of gold_dicts with no pred match
    """
    candidates = []
    for p_idx, p in enumerate(pred_items):
        norm_p = normalize_task_for_matching(p.get("task", ""), p.get("owner", ""))
        for g_idx, g in enumerate(gold_items):
            norm_g = normalize_task_for_matching(g.get("task", ""), g.get("owner", ""))
            score = difflib.SequenceMatcher(None, norm_p, norm_g).ratio()
            if score >= threshold:
                candidates.append((score, p_idx, g_idx))

    # Best first
    candidates.sort(key=lambda x: x[0], reverse=True)

    matched_pairs = []
    matched_p_idx = set()
    matched_g_idx = set()

    for score, p_idx, g_idx in candidates:
        if p_idx not in matched_p_idx and g_idx not in matched_g_idx:
            matched_p_idx.add(p_idx)
            matched_g_idx.add(g_idx)
            matched_pairs.append((pred_items[p_idx], gold_items[g_idx], score))

    unmatched_preds = [p for i, p in enumerate(pred_items) if i not in matched_p_idx]
    unmatched_golds = [g for j, g in enumerate(gold_items) if j not in matched_g_idx]

    return matched_pairs, unmatched_golds, unmatched_preds


def validate_gold_data(data, filepath):
    """
    Validates gold JSON structure and schema, printing friendly errors.
    """
    errors = []
    if not isinstance(data, dict):
        errors.append(f"Root object must be a JSON object (dict), got {type(data).__name__}.")
        return errors

    samples = data.get("samples")
    if not isinstance(samples, list):
        errors.append("Field 'samples' is missing or not a JSON list.")
        return errors

    for idx, s in enumerate(samples):
        prefix = f"Sample #{idx + 1}"
        if not isinstance(s, dict):
            errors.append(f"{prefix}: Item must be a JSON object.")
            continue

        s_id = s.get("id")
        if not s_id or not isinstance(s_id, str):
            errors.append(f"{prefix}: Missing or invalid 'id'.")

        mode = s.get("mode")
        if mode not in ("meeting", "lecture"):
            errors.append(f"{prefix} (id: {s_id}): 'mode' must be 'meeting' or 'lecture', got '{mode}'.")

        mdate = s.get("meeting_date")
        if not mdate or not isinstance(mdate, str):
            errors.append(f"{prefix} (id: {s_id}): Missing 'meeting_date'.")
        else:
            try:
                datetime.strptime(mdate, "%Y-%m-%d")
            except ValueError:
                errors.append(f"{prefix} (id: {s_id}): 'meeting_date' must be 'YYYY-MM-DD', got '{mdate}'.")

        transcript = s.get("transcript")
        if not transcript or not isinstance(transcript, str):
            errors.append(f"{prefix} (id: {s_id}): Missing or empty 'transcript'.")

        items = s.get("action_items")
        if not isinstance(items, list):
            errors.append(f"{prefix} (id: {s_id}): 'action_items' must be a list.")
        else:
            for item_idx, it in enumerate(items):
                item_pref = f"{prefix} (id: {s_id}) item #{item_idx + 1}"
                if not isinstance(it, dict):
                    errors.append(f"{item_pref}: Must be an object.")
                    continue
                if not it.get("task"):
                    errors.append(f"{item_pref}: Missing 'task'.")
                if "owner" not in it:
                    errors.append(f"{item_pref}: Missing 'owner'.")
                dl = it.get("deadline_iso")
                if dl is not None:
                    try:
                        datetime.strptime(dl, "%Y-%m-%d")
                    except ValueError:
                        errors.append(f"{item_pref}: 'deadline_iso' must be YYYY-MM-DD or null, got '{dl}'.")
                prio = it.get("priority")
                if prio not in ("High", "Medium", "Low"):
                    errors.append(f"{item_pref}: 'priority' must be High, Medium, or Low, got '{prio}'.")

    return errors


def main():
    gold_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/nlp_gold.json")

    if not gold_path.exists():
        print(f"Error: Gold file not found at '{gold_path}'.", file=sys.stderr)
        sys.exit(1)

    try:
        with open(gold_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        print(f"Error parsing JSON in '{gold_path}': {e}", file=sys.stderr)
        sys.exit(1)

    validation_errors = validate_gold_data(data, gold_path)
    if validation_errors:
        print(f"\nValidation failed for '{gold_path}' with {len(validation_errors)} error(s):", file=sys.stderr)
        for err in validation_errors:
            print(f"  - {err}", file=sys.stderr)
        sys.exit(1)

    samples = data["samples"]
    if len(samples) < 10:
        print(f"[WARN] Only {len(samples)} sample(s) loaded (< 10). Metrics are illustrative and not statistically significant.\n")

    # Optional ROUGE scorer
    rouge_scorer_instance = None
    try:
        from rouge_score import rouge_scorer
        rouge_scorer_instance = rouge_scorer.RougeScorer(["rouge1", "rouge2", "rougeL"], use_stemmer=True)
    except ImportError:
        print("[INFO] 'rouge-score' not installed. Skipping ROUGE metric calculation.\n")

    total_gold_items = 0
    total_pred_items = 0
    total_matched = 0

    owner_correct_count = 0
    deadline_correct_count = 0
    priority_correct_count = 0

    confusion_matrix = {
        "High": {"High": 0, "Medium": 0, "Low": 0},
        "Medium": {"High": 0, "Medium": 0, "Low": 0},
        "Low": {"High": 0, "Medium": 0, "Low": 0},
    }

    sample_reports = []
    all_rouge1, all_rouge2, all_rougeL = [], [], []

    print("=" * 80)
    print("NLP EXTRACTION EVALUATION")
    print("=" * 80)

    for s in samples:
        s_id = s["id"]
        s_title = s.get("title", s_id)
        mode = s["mode"]
        dt = datetime.strptime(s["meeting_date"], "%Y-%m-%d")
        transcript = s["transcript"]
        gold_items = s.get("action_items", [])

        # Run model extraction
        if mode == "meeting":
            pred_items = extract_action_items(transcript, dt)
        else:
            pred_items = extract_assignment_deadlines(transcript, dt)

        matched, missed, extra = match_action_items(pred_items, gold_items)

        total_gold_items += len(gold_items)
        total_pred_items += len(pred_items)
        total_matched += len(matched)

        sample_owner_correct = 0
        sample_deadline_correct = 0
        sample_priority_correct = 0

        for pred_item, gold_item, score in matched:
            # Owner accuracy
            p_owner = pred_item.get("owner", "").strip().lower()
            g_owner = gold_item.get("owner", "").strip().lower()
            if p_owner == g_owner:
                sample_owner_correct += 1

            # Exact-date deadline accuracy: null gold matches missing/null prediction
            g_dl = gold_item.get("deadline_iso")
            p_dl = pred_item.get("deadline_iso")
            if g_dl is None or g_dl == "" or g_dl == "null":
                if p_dl is None or p_dl == "" or p_dl == "Not specified":
                    sample_deadline_correct += 1
            else:
                if p_dl == g_dl:
                    sample_deadline_correct += 1

            # Priority accuracy & confusion
            p_prio = pred_item.get("priority", "Medium")
            g_prio = gold_item.get("priority", "Medium")
            if p_prio in confusion_matrix and g_prio in confusion_matrix:
                confusion_matrix[g_prio][p_prio] += 1
            if p_prio == g_prio:
                sample_priority_correct += 1

        owner_correct_count += sample_owner_correct
        deadline_correct_count += sample_deadline_correct
        priority_correct_count += sample_priority_correct

        # ROUGE evaluation on summary
        r1, r2, rl = None, None, None
        ref_summary = s.get("reference_summary")
        if ref_summary and rouge_scorer_instance:
            short_pts = summarize_points(transcript, num_sentences=3)
            pred_summary = " ".join(pt["text"] for pt in short_pts)
            rouge_scores = rouge_scorer_instance.score(ref_summary, pred_summary)
            r1 = rouge_scores["rouge1"].fmeasure
            r2 = rouge_scores["rouge2"].fmeasure
            rl = rouge_scores["rougeL"].fmeasure
            all_rouge1.append(r1)
            all_rouge2.append(r2)
            all_rougeL.append(rl)

        sample_reports.append({
            "id": s_id,
            "title": s_title,
            "mode": mode,
            "gold_count": len(gold_items),
            "pred_count": len(pred_items),
            "matched_count": len(matched),
            "missed_count": len(missed),
            "extra_count": len(extra),
            "rouge1": r1,
            "rouge2": r2,
            "rougeL": rl,
            "missed_items": missed,
            "extra_items": extra,
        })

        # Console print per sample
        print(f"\n[{s_id}] {s_title} ({mode})")
        print(f"  Gold Items: {len(gold_items)} | Predicted: {len(pred_items)} | Matched: {len(matched)}")
        if missed:
            print("  MISSED Items:")
            for m in missed:
                print(f"    - Task: '{m.get('task')}' | Owner: {m.get('owner')} | Deadline: {m.get('deadline_iso')} | Priority: {m.get('priority')}")
        else:
            print("  MISSED Items: None")

        if extra:
            print("  EXTRA Items:")
            for ex in extra:
                print(f"    - Task: '{ex.get('task')}' | Owner: {ex.get('owner')} | Deadline: {ex.get('deadline_iso')} | Priority: {ex.get('priority')}")
        else:
            print("  EXTRA Items: None")

        if r1 is not None:
            print(f"  ROUGE F1 -> R-1: {r1:.3f}, R-2: {r2:.3f}, R-L: {rl:.3f}")

    # Summary Metrics
    precision = (total_matched / total_pred_items) if total_pred_items > 0 else 0.0
    recall = (total_matched / total_gold_items) if total_gold_items > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

    owner_acc = (owner_correct_count / total_matched) if total_matched > 0 else 0.0
    deadline_acc = (deadline_correct_count / total_matched) if total_matched > 0 else 0.0
    priority_acc = (priority_correct_count / total_matched) if total_matched > 0 else 0.0

    mean_r1 = (sum(all_rouge1) / len(all_rouge1)) if all_rouge1 else None
    mean_r2 = (sum(all_rouge2) / len(all_rouge2)) if all_rouge2 else None
    mean_rl = (sum(all_rougeL) / len(all_rougeL)) if all_rougeL else None

    print("\n" + "=" * 80)
    print("OVERALL PERFORMANCE SUMMARY")
    print("=" * 80)
    print(f"Task Detection Precision : {precision:.4f} ({total_matched}/{total_pred_items})")
    print(f"Task Detection Recall    : {recall:.4f} ({total_matched}/{total_gold_items})")
    print(f"Task Detection F1        : {f1:.4f}")
    print("-" * 80)
    print(f"Matched Items Owner Accuracy   : {owner_acc:.4f} ({owner_correct_count}/{total_matched})")
    print(f"Matched Items Deadline Accuracy: {deadline_acc:.4f} ({deadline_correct_count}/{total_matched})")
    print(f"Matched Items Priority Accuracy: {priority_acc:.4f} ({priority_correct_count}/{total_matched})")
    if mean_r1 is not None:
        print(f"Mean Summary ROUGE-1 F1        : {mean_r1:.4f}")
        print(f"Mean Summary ROUGE-2 F1        : {mean_r2:.4f}")
        print(f"Mean Summary ROUGE-L F1        : {mean_rl:.4f}")
    print("-" * 80)
    print("Priority Confusion Table (Rows: Gold, Columns: Predicted):")
    print(f"{'Gold \\ Pred':<12} {'High':<8} {'Medium':<8} {'Low':<8}")
    for gold_cat in ("High", "Medium", "Low"):
        row = confusion_matrix[gold_cat]
        print(f"{gold_cat:<12} {row['High']:<8} {row['Medium']:<8} {row['Low']:<8}")
    print("=" * 80)

    # Save Markdown report
    reports_dir = Path("reports")
    reports_dir.mkdir(parents=True, exist_ok=True)
    md_path = reports_dir / "nlp_eval.md"
    csv_path = reports_dir / "nlp_eval.csv"

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("# MeetLens NLP Evaluation Report\n\n")
        f.write(f"- **Gold Dataset:** `{gold_path}`\n")
        f.write(f"- **Evaluated Samples:** {len(samples)}\n")
        f.write(f"- **Evaluation Timestamp:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")

        f.write("## Overall Metrics\n\n")
        f.write("| Metric | Value | Details |\n")
        f.write("|---|---|---|\n")
        f.write(f"| **Task Precision** | `{precision:.4f}` | {total_matched} / {total_pred_items} predicted |\n")
        f.write(f"| **Task Recall** | `{recall:.4f}` | {total_matched} / {total_gold_items} gold |\n")
        f.write(f"| **Task F1 Score** | `{f1:.4f}` | Harmonic mean |\n")
        f.write(f"| **Owner Accuracy** | `{owner_acc:.4f}` | {owner_correct_count} / {total_matched} matched |\n")
        f.write(f"| **Deadline Accuracy** | `{deadline_acc:.4f}` | {deadline_correct_count} / {total_matched} matched |\n")
        f.write(f"| **Priority Accuracy** | `{priority_acc:.4f}` | {priority_correct_count} / {total_matched} matched |\n")
        if mean_r1 is not None:
            f.write(f"| **ROUGE-1 F1** | `{mean_r1:.4f}` | Summary unigram overlap |\n")
            f.write(f"| **ROUGE-2 F1** | `{mean_r2:.4f}` | Summary bigram overlap |\n")
            f.write(f"| **ROUGE-L F1** | `{mean_rl:.4f}` | Longest common subsequence |\n")
        f.write("\n")

        f.write("## Priority Confusion Table\n\n")
        f.write("| Gold \\ Predicted | High | Medium | Low |\n")
        f.write("|---|---|---|---|\n")
        for g_prio in ("High", "Medium", "Low"):
            row = confusion_matrix[g_prio]
            f.write(f"| **{g_prio}** | {row['High']} | {row['Medium']} | {row['Low']} |\n")
        f.write("\n")

        f.write("## Per-Sample Breakdown\n\n")
        f.write("| Sample ID | Title | Mode | Gold | Pred | Matched | Missed | Extra | ROUGE-1 | ROUGE-L |\n")
        f.write("|---|---|---|---|---|---|---|---|---|---|\n")
        for sr in sample_reports:
            r1_str = f"{sr['rouge1']:.3f}" if sr['rouge1'] is not None else "N/A"
            rl_str = f"{sr['rougeL']:.3f}" if sr['rougeL'] is not None else "N/A"
            f.write(f"| `{sr['id']}` | {sr['title']} | {sr['mode']} | {sr['gold_count']} | {sr['pred_count']} | {sr['matched_count']} | {sr['missed_count']} | {sr['extra_count']} | {r1_str} | {rl_str} |\n")
        f.write("\n")

        f.write("## Extraction Diagnostics (Missed & Extra Items)\n\n")
        for sr in sample_reports:
            f.write(f"### {sr['id']}: {sr['title']}\n")
            if sr['missed_items']:
                f.write("**Missed Gold Items:**\n")
                for it in sr['missed_items']:
                    f.write(f"- `{it.get('task')}` (Owner: {it.get('owner')}, Deadline: {it.get('deadline_iso')}, Priority: {it.get('priority')})\n")
            else:
                f.write("- *No missed items.*\n")

            if sr['extra_items']:
                f.write("**Extra Predicted Items:**\n")
                for it in sr['extra_items']:
                    f.write(f"- `{it.get('task')}` (Owner: {it.get('owner')}, Deadline: {it.get('deadline_iso')}, Priority: {it.get('priority')})\n")
            else:
                f.write("- *No extra items.*\n")
            f.write("\n")

    # Save CSV report
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "sample_id", "title", "mode", "gold_count", "pred_count",
            "matched_count", "missed_count", "extra_count",
            "rouge1", "rouge2", "rougeL"
        ])
        writer.writeheader()
        for sr in sample_reports:
            writer.writerow({
                "sample_id": sr["id"],
                "title": sr["title"],
                "mode": sr["mode"],
                "gold_count": sr["gold_count"],
                "pred_count": sr["pred_count"],
                "matched_count": sr["matched_count"],
                "missed_count": sr["missed_count"],
                "extra_count": sr["extra_count"],
                "rouge1": round(sr["rouge1"], 4) if sr["rouge1"] is not None else "",
                "rouge2": round(sr["rouge2"], 4) if sr["rouge2"] is not None else "",
                "rougeL": round(sr["rougeL"], 4) if sr["rougeL"] is not None else "",
            })

    print(f"Reports saved to:\n  - {md_path}\n  - {csv_path}\n")


if __name__ == "__main__":
    main()
