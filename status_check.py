"""status_check.py: shows what is ready, what is missing, and the next command to run.
Run from the project folder:  python status_check.py"""
import csv
import importlib
import os
import sys

SCRIPTS = ["app.py", "nlp_actions.py", "study.py", "prepare_labels.py", "check_data.py",
           "train_classifier.py", "compare_rules_vs_model.py"]
PACKAGES = [("flask", "flask"), ("spacy", "spacy"), ("dateparser", "dateparser"),
            ("faster_whisper", "faster-whisper"), ("sklearn", "scikit-learn"), ("joblib", "joblib"),
            ("docx", "python-docx"), ("fpdf", "fpdf2")]


def rows(path):
    """Returns (labeled, unlabeled) counts, or None if the file is missing."""
    if not os.path.exists(path):
        return None
    labeled = unlabeled = 0
    with open(path, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if not (r.get("text") or "").strip():
                continue
            if (r.get("label") or "").strip() in ("0", "1"):
                labeled += 1
            else:
                unlabeled += 1
    return labeled, unlabeled


def line(ok, text):
    print(f"  [{'OK' if ok else 'MISSING'}] {text}")
    return ok


def main():
    nxt = None
    print(f"Folder: {os.getcwd()}")
    if not os.path.exists("app.py"):
        print("  WARNING: app.py is not in this folder. Open a terminal inside your project folder first.")
        nxt = "cd into your project folder (the one that contains app.py), then run this again"

    print("\nPython packages")
    missing_pkgs = []
    for mod, pip_name in PACKAGES:
        try:
            importlib.import_module(mod)
            line(True, pip_name)
        except Exception:
            line(False, f"{pip_name}  (pip install {pip_name})")
            missing_pkgs.append(pip_name)
    try:
        import spacy
        spacy.load("en_core_web_sm")
        line(True, "spaCy English model")
    except Exception:
        line(False, "spaCy English model  (python -m spacy download en_core_web_sm)")
        nxt = nxt or "python -m spacy download en_core_web_sm"
    if missing_pkgs and not nxt:
        nxt = "pip install -r requirements.txt"

    print("\nScripts")
    missing_scripts = [s for s in SCRIPTS if not line(os.path.exists(s), s)]
    if missing_scripts and not nxt:
        nxt = f"add the missing file(s) to this folder: {', '.join(missing_scripts)}"

    print("\nModels")
    whisper_ok = os.path.exists(os.path.join("models", "faster-whisper-small", "model.bin"))
    line(whisper_ok, os.path.join("models", "faster-whisper-small", "model.bin") + "  (speech model, needs download_models.py)")
    clf_ok = os.path.exists(os.path.join("models", "action_clf.joblib"))
    line(clf_ok, os.path.join("models", "action_clf.joblib") + "  (trained classifier, needs train_classifier.py)")

    print("\nData")
    tl = rows(os.path.join("data", "to_label.csv"))
    tr = rows(os.path.join("data", "train_real.csv"))
    te = rows(os.path.join("data", "test_real.csv"))
    line(tl is not None, "data/to_label.csv" + (f"  ({tl[0]} labeled, {tl[1]} still need a label)" if tl else ""))
    line(tr is not None, "data/train_real.csv" + (f"  ({tr[0]} sentences)" if tr else ""))
    line(te is not None, "data/test_real.csv" + (f"  ({te[0]} sentences)" if te else ""))
    line(os.path.exists(os.path.join("data", "labeling_examples.csv")), "data/labeling_examples.csv")

    if not nxt:
        if not whisper_ok:
            nxt = "python download_models.py   (needs internet)"
        elif tl is None:
            nxt = "python prepare_labels.py import data/chatgpt/batch_1.txt --set train   then   python prepare_labels.py collect data/raw_text"
        elif tl[0] < 20:
            nxt = f"only {tl[0]} rows are labeled: type 1 or 0 in the label column of data/to_label.csv ({tl[1]} rows are waiting)"
        elif tr is None or te is None:
            nxt = "python prepare_labels.py split   then   python check_data.py"
        elif not clf_ok:
            nxt = "python train_classifier.py"
        elif te[0] < 100:
            nxt = f"works, but the test set has only {te[0]} sentences. Add more labeled real sentences for a trustworthy score"
        else:
            nxt = "everything is in place: python compare_rules_vs_model.py, then python app.py"

    print(f"\nNEXT STEP: {nxt}")


if __name__ == "__main__":
    sys.exit(main())