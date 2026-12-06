"""compare_rules_vs_model.py: sentence-level comparison on YOUR real labeled sentences.

Systems compared (does the sentence contain an action item?):
  1. Rules only
  2. Trained model only (probability >= 0.5)
  3. Rules + trained model (the combination used inside nlp_actions.py)

Needs data/test_real.csv (text,label) and models/action_clf.joblib (run train_classifier.py first).
Output: printed table and reports/model_comparison.md"""
import csv
import os
import sys
from datetime import datetime

import spacy
from sklearn.metrics import precision_recall_fscore_support

import nlp_actions

BASE = datetime(2026, 11, 16)


def load(path):
    texts, labels = [], []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            t, y = (row.get("text") or "").strip(), (row.get("label") or "").strip()
            if t and y in ("0", "1"):
                texts.append(t)
                labels.append(int(y))
    return texts, labels


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "data/test_real.csv"
    if not os.path.exists(path):
        sys.exit(f"Missing {path}. Add 100+ real labeled sentences (text,label).")
    if not os.path.exists(nlp_actions.CLASSIFIER_PATH):
        sys.exit("No trained model found. Run: python train_classifier.py")

    texts, labels = load(path)
    if len(texts) < 100:
        print(f"NOTE: only {len(texts)} test sentences. Results are indicative, not conclusive.\n")

    nlp_actions.nlp = spacy.load("en_core_web_sm")

    def rules_only(s):
        nlp_actions.USE_CLASSIFIER = False
        return int(len(nlp_actions.extract_action_items(s, BASE)) > 0)

    def model_only(s):
        nlp_actions.USE_CLASSIFIER = True
        return int((nlp_actions._clf_prob(s) or 0) >= 0.5)

    def combined(s):
        nlp_actions.USE_CLASSIFIER = True
        return int(len(nlp_actions.extract_action_items(s, BASE)) > 0)

    rows = []
    for name, fn in (("Rules only", rules_only), ("Model only", model_only), ("Rules + model", combined)):
        pred = [fn(s) for s in texts]
        p, r, f, _ = precision_recall_fscore_support(labels, pred, average="binary", zero_division=0)
        errors = [(t, y, q) for t, y, q in zip(texts, labels, pred) if y != q]
        rows.append((name, p, r, f, errors))

    out = ["| System | Precision | Recall | F1 |", "|---|---|---|---|"]
    out += [f"| {n} | {p:.3f} | {r:.3f} | {f:.3f} |" for n, p, r, f, _ in rows]
    out += ["", f"Test sentences: {len(texts)}", ""]
    for n, _, _, _, errs in rows:
        out.append(f"{n}: {len(errs)} mistakes. First few:")
        for t, y, q in errs[:5]:
            out.append(f"  expected {y}, got {q}: {t}")
        out.append("")

    os.makedirs("reports", exist_ok=True)
    with open(os.path.join("reports", "model_comparison.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print("\n".join(out))
    print("Saved reports/model_comparison.md")


if __name__ == "__main__":
    main()