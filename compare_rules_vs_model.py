
"""Compare rules, ML model and combined action-item classifier."""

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
            t = (row.get("text") or "").strip()
            y = (row.get("label") or "").strip()

            if t and y in ("0", "1"):
                texts.append(t)
                labels.append(int(y))

    return texts, labels


def main():
    path = (
        sys.argv[1]
        if len(sys.argv) > 1
        else "data/test_real.csv"
    )

    if not os.path.exists(path):
        sys.exit(f"Missing test file: {path}")

    if not os.path.exists(nlp_actions.CLASSIFIER_PATH):
        sys.exit(
            "No trained model found. Run: python train_classifier.py"
        )

    texts, labels = load(path)

    if not texts:
        sys.exit("No valid test sentences found.")

    if len(texts) < 100:
        print(
            f"NOTE: only {len(texts)} test sentences. "
            "Results are indicative, not conclusive.\n"
        )

    if len(set(labels)) < 2:
        sys.exit("Test data must contain both label 0 and label 1.")

    nlp_actions.nlp = spacy.load("en_core_web_sm")

    # Load classifier before comparison
    if nlp_actions._load_classifier() is None:
        sys.exit("Unable to load the trained classifier.")

    def rules_only(s):
        nlp_actions.USE_CLASSIFIER = False
        return int(
            len(nlp_actions.extract_action_items(s, BASE)) > 0
        )

    def model_only(s):
        probability = nlp_actions._clf_prob(s)
        return int(
            probability is not None and probability >= 0.5
        )

    def combined(s):
        nlp_actions.USE_CLASSIFIER = True
        return int(
            len(nlp_actions.extract_action_items(s, BASE)) > 0
        )

    rows = []

    systems = (
        ("Rules only", rules_only),
        ("Model only", model_only),
        ("Rules + model", combined)
    )

    for name, fn in systems:
        predictions = [fn(s) for s in texts]

        p, r, f, _ = precision_recall_fscore_support(
            labels,
            predictions,
            average="binary",
            zero_division=0
        )

        errors = [
            (t, y, q)
            for t, y, q in zip(texts, labels, predictions)
            if y != q
        ]

        rows.append((name, p, r, f, errors))

    output = [
        "| System | Precision | Recall | F1 |",
        "|---|---:|---:|---:|"
    ]

    output += [
        f"| {name} | {p:.3f} | {r:.3f} | {f:.3f} |"
        for name, p, r, f, _ in rows
    ]

    output += [
        "",
        f"Test sentences: {len(texts)}",
        ""
    ]

    for name, _, _, _, errors in rows:
        output.append(
            f"{name}: {len(errors)} mistakes. First few:"
        )

        for text, expected, predicted in errors[:5]:
            output.append(
                f"  expected {expected}, got {predicted}: {text}"
            )

        output.append("")

    os.makedirs("reports", exist_ok=True)

    report_path = os.path.join(
        "reports",
        "model_comparison.md"
    )

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(output))

    print("\n".join(output))
    print(f"\nSaved {report_path}")


if __name__ == "__main__":
    main()
