"""check_data.py: checks your labeled CSV files before training.

Files (header line: text,label; label 1 = action item, 0 = not):
  data/train_real.csv   your labeled training sentences
  data/test_real.csv    your labeled TEST sentences (never used for training)
  data/train_synthetic.csv   made by make_seed_data.py (optional)

Run:  python check_data.py"""
import csv
import os
import re
import sys

FILES = [("train_synthetic", os.path.join("data", "train_synthetic.csv")),
         ("train_real", os.path.join("data", "train_real.csv")),
         ("test_real", os.path.join("data", "test_real.csv"))]
TARGET = {"train_real": 100, "test_real": 100}


def norm(text):
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", text.lower())).strip()


def load(path):
    rows, bad = [], []
    with open(path, newline="", encoding="utf-8") as f:
        for n, row in enumerate(csv.DictReader(f), start=2):
            text, label = (row.get("text") or "").strip(), (row.get("label") or "").strip()
            if not text or label not in ("0", "1"):
                bad.append(n)
            else:
                rows.append((text, int(label)))
    return rows, bad


def main():
    data, errors, warnings = {}, [], []
    for name, path in FILES:
        if not os.path.exists(path):
            print(f"{name}: file not found ({path})")
            continue
        rows, bad = load(path)
        data[name] = rows
        pos = sum(y for _, y in rows)
        print(f"{name}: {len(rows)} sentences ({pos} action, {len(rows) - pos} not action)")
        if bad:
            errors.append(f"{name}: bad rows at line(s) {bad[:10]} (need text and a label of 0 or 1)")
        seen, dup = set(), 0
        for t, _ in rows:
            k = norm(t)
            dup += k in seen
            seen.add(k)
        if dup:
            warnings.append(f"{name}: {dup} duplicate sentence(s)")
        if name in TARGET and len(rows) < TARGET[name]:
            warnings.append(f"{name}: {len(rows)} sentences, aim for {TARGET[name]} or more")
        if rows and name != "train_synthetic" and not (0.3 <= pos / len(rows) <= 0.7):
            warnings.append(f"{name}: labels are unbalanced ({pos} action of {len(rows)}); aim for 30% to 70%")

    if "test_real" in data:
        test_keys = {norm(t) for t, _ in data["test_real"]}
        for name in ("train_real", "train_synthetic"):
            if name in data:
                leaked = [t for t, _ in data[name] if norm(t) in test_keys]
                if leaked:
                    errors.append(f"LEAK: {len(leaked)} sentence(s) in {name} also appear in the test set, e.g. {leaked[0]!r}. "
                                  "Remove them from training, or the test score is meaningless.")

    print()
    for w in warnings:
        print("WARNING:", w)
    for e in errors:
        print("ERROR:", e)
    if not warnings and not errors:
        print("Data looks good.")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()