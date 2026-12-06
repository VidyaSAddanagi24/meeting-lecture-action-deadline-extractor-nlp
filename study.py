"""study.py: flashcards and a multiple-choice quiz from lecture text.
Pure Python (no spaCy): app.py passes in the sentences and key concepts."""
import random
import re

DET = {"the", "a", "an", "this", "that", "these", "those", "our", "your", "its",
       "their", "my", "his", "her"}
GENERIC = {"today", "student", "students", "class", "lecture", "assignment", "quiz",
           "exam", "test", "homework", "chapter", "week", "day", "time", "way",
           "thing", "things", "everyone", "one", "lot", "lab", "project"}
DEADLINE_RE = re.compile(r"\b(due|submit|deadline|assignment|homework|quiz|exam|please)\b", re.I)


def clean_concepts(concepts):
    """Strip leading determiners, drop generic or duplicate terms."""
    out, seen = [], set()
    for c in concepts:
        words = c.lower().split()
        while words and words[0] in DET:
            words = words[1:]
        term = " ".join(words)
        if len(term) < 4 or all(w in GENERIC for w in words) or term in seen:
            continue
        seen.add(term)
        out.append(term)
    return out


def _blank(sentence, term):
    pat = re.compile(r"\b" + re.escape(term) + r"\b", re.I)
    return pat.sub("_____", sentence, count=1) if pat.search(sentence) else None


def flashcards(sentences, concepts, limit=10):
    """Fill-in-the-blank cards: front = sentence with the term blanked out."""
    cards, used = [], set()
    for term in clean_concepts(concepts):
        for i, s in enumerate(sentences):
            n = len(s.split())
            if i in used or n < 6 or n > 40 or DEADLINE_RE.search(s):
                continue
            front = _blank(s, term)
            if front:
                used.add(i)
                cards.append({"front": front, "back": term, "source": s})
                break
        if len(cards) >= limit:
            break
    return cards


def quiz(cards, concepts, n=5, seed=7):
    """Multiple choice: one correct term plus three other lecture terms."""
    pool = clean_concepts(concepts)
    rng = random.Random(seed)
    questions = []
    for c in cards:
        right = c["back"]
        src = c["source"].lower()
        # leave out terms already in the sentence, so only one option fits the blank
        wrong = [t for t in pool if t != right and t not in right and right not in t
                 and t not in src]
        if len(wrong) < 3:
            continue
        rng.shuffle(wrong)
        wrong.sort(key=lambda t: abs(len(t.split()) - len(right.split())))
        options = wrong[:3] + [right]
        rng.shuffle(options)
        questions.append({"question": c["front"], "options": options,
                          "answer": options.index(right), "explanation": c["source"]})
        if len(questions) >= n:
            break
    return questions