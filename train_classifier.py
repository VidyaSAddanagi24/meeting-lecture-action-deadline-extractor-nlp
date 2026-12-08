"""train_classifier.py: trains a sentence classifier (action item vs not) with scikit-learn.

Data (CSV with header text,label; label 1 = action item, 0 = not):
  data/train_synthetic.csv   made by make_seed_data.py (bootstrap only)
  data/train_real.csv        sentences YOU labeled (recommended)
  data/test_real.csv         separate real sentences, never used for training (the honest score)

Run:  python train_classifier.py
Output: models/action_clf.joblib and reports/classifier_report.txt"""
import csv
import os
import random
import re
import sys

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support
from sklearn.model_selection import train_test_split
from sklearn.pipeline import FeatureUnion, Pipeline


def prepare(text):
    """Normalize whitespace before vectorizing."""
    return re.sub(r"\s+", " ", text).strip()

MODEL_PATH = os.path.join("models", "action_clf.joblib")
REPORT_PATH = os.path.join("reports", "classifier_report.txt")


def load(path):
    if not os.path.exists(path):
        return [], []
    texts, labels = [], []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            t, y = (row.get("text") or "").strip(), (row.get("label") or "").strip()
            if t and y in ("0", "1"):
                texts.append(prepare(t))
                labels.append(int(y))
    return texts, labels


def make_model():
    features = FeatureUnion([
        ("word", TfidfVectorizer(ngram_range=(1, 2), lowercase=True, sublinear_tf=True)),
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), lowercase=True, sublinear_tf=True)),
    ])
    return Pipeline([("features", features),
                     ("clf", LogisticRegression(C=3.0, max_iter=2000, class_weight="balanced"))])


def score(model, texts, labels, title, lines):
    pred = model.predict(texts)
    p, r, f, _ = precision_recall_fscore_support(labels, pred, average="binary", zero_division=0)
    tn, fp, fn, tp = confusion_matrix(labels, pred, labels=[0, 1]).ravel()
    lines += [f"{title}  (n={len(labels)})",
              f"  precision {p:.3f}   recall {r:.3f}   F1 {f:.3f}",
              f"  confusion: TP {tp}  FP {fp}  FN {fn}  TN {tn}", ""]
    return p, r, f


def main():
    syn_x, syn_y = load("data/train_synthetic.csv")
    real_x, real_y = load("data/train_real.csv")
    test_x, test_y = load("data/test_real.csv")
    train_x, train_y = syn_x + real_x, syn_y + real_y
    if len(set(train_y)) < 2:
        sys.exit("Need both labels in the training data. Run python make_seed_data.py first.")

    lines = ["ACTION-ITEM CLASSIFIER REPORT", "=" * 40,
             f"Training sentences: {len(train_x)} (synthetic {len(syn_x)}, real {len(real_x)})", ""]

    # sanity hold-out from the training pool (optimistic when the data is template-generated)
    a_x, b_x, a_y, b_y = train_test_split(train_x, train_y, test_size=0.2, random_state=1, stratify=train_y)
    probe = make_model().fit(a_x, a_y)
    score(probe, b_x, b_y, "Hold-out from training data (OPTIMISTIC: template sentences repeat patterns)", lines)

    if test_x:
        score(probe, test_x, test_y, "REAL test set with the probe model (use this number in the report)", lines)
    else:
        lines += ["No data/test_real.csv found. Add 100+ real labeled sentences to get an honest score.", ""]

    final = make_model().fit(train_x, train_y)          # final model uses all training data
    os.makedirs("models", exist_ok=True)
    joblib.dump(final, MODEL_PATH)
    if test_x:
        score(final, test_x, test_y, "REAL test set with the FINAL model", lines)
    lines.append(f"Model saved to {MODEL_PATH}")

    os.makedirs("reports", exist_ok=True)
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))
    print(f"\nReport saved to {REPORT_PATH}")


if __name__ == "__main__":
    random.seed(1)
    main()