"""clf_text.py: one shared cleanup step, used both when training the classifier and when predicting.
Whisper adds full stops and curly apostrophes, while hand-typed training sentences often have neither.
Removing these differences stops the model from learning punctuation habits instead of meaning."""
import re


def prepare(text):
    t = str(text).replace("\u2019", "'").replace("\u2018", "'")
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"[.!]+$", "", t).strip()        # keep a final "?" because questions differ from requests
    return t