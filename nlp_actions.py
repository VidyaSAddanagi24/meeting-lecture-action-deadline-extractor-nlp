
"""nlp_actions.py: rule-based and ML action-item extraction."""

import calendar
import os
import re
from datetime import datetime, timedelta

import dateparser
import joblib

CLASSIFIER_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "models",
    "action_clf.joblib"
)

USE_CLASSIFIER = True
MODEL_THRESHOLD = 0.5

_classifier = None
nlp = None


# ---------- classifier ----------
def _load_classifier():
    global _classifier

    if _classifier is None:
        if not os.path.exists(CLASSIFIER_PATH):
            return None
        _classifier = joblib.load(CLASSIFIER_PATH)

    return _classifier


def _clf_prob(text):
    model = _load_classifier()

    if model is None:
        return None

    probabilities = model.predict_proba([text])[0]
    classes = list(model.classes_)

    if 1 not in classes:
        return 0.0

    return float(probabilities[classes.index(1)])


# ---------- NLP ----------
def _get_nlp():
    global nlp

    if nlp is None:
        import spacy
        nlp = spacy.load("en_core_web_sm")

    return nlp


# ---------- patterns ----------
CUE_RE = re.compile(
    r"(?:\b(?:will|shall|should|must|need(?:s)? to|has to|have to|is going to|are going to|ought to)\b|['’]ll\b)",
    re.I
)

REQUEST_RE = re.compile(
    r"(?:\b(?P<n1>[A-Za-z][\w'’-]*)\s*,\s*)?"
    r"\b(?:(?:can|could|would|will)\s+you|please)\s+"
    r"(?P<task>.+?)"
    r"(?:\s*,\s*(?P<n2>[A-Za-z][\w'’-]*))?"
    r"\s*[?.!]*\s*$",
    re.I
)

SPEAKER_RE = re.compile(
    r"\bI(?:['’]ll|\s+will|['’]m going to|\s+am going to|['’]m gonna)\s+(?P<task>.+)",
    re.I
)

LETS_RE = re.compile(
    r"\b(?:let['’]s|let us)\s+(?P<task>.+)",
    re.I
)

WE_RE = re.compile(
    r"\bwe\s+(?:should|need to|must|have to|ought to)\s+(?:also\s+)?(?P<task>.+)",
    re.I
)

SOCIAL_RE = re.compile(
    r"^(?:catch up|wrap up|get started|get going|move on|begin|start|call it a day|end here|stop here|talk|chat)\b",
    re.I
)

SPLIT_RE = re.compile(
    r"\s*;\s*|\s*,?\s+(?:and|but)\s+(?=[A-Z][\w'’-]*\s+"
    r"(?:will|should|must|needs?\s+to|has\s+to|have\s+to|is\s+going\s+to|shall)\b)"
)

DURATION_RE = re.compile(
    r"(?:\d+|a|an|one|two|three|four|five|six|seven|eight|nine|ten|couple of|few)\s+"
    r"(?:day|days|week|weeks|month|months)",
    re.I
)

MONTHS = [m.lower() for m in calendar.month_name if m]
DAYS = [d.lower() for d in calendar.day_name]

NOT_NAMES = set(MONTHS + DAYS + [
    "today", "tomorrow", "please", "yes", "okay", "ok",
    "thanks", "hello", "hi", "everyone", "team", "guys",
    "all", "sir"
])

URGENT_RE = re.compile(
    r"\b(urgent|urgently|asap|immediately|critical|right away|today|tonight|tomorrow|eod|end of day)\b",
    re.I
)

LOW_RE = re.compile(
    r"\b(whenever|eventually|sometime|when you can|if possible|optional|no rush|low priority)\b",
    re.I
)


# ---------- priority ----------
def detect_priority(text, deadline_iso, meeting_date):
    if URGENT_RE.search(text):
        return "High"

    if LOW_RE.search(text):
        return "Low"

    if deadline_iso:
        days = (
            datetime.strptime(deadline_iso, "%Y-%m-%d")
            - meeting_date
        ).days

        if days <= 2:
            return "High"

        if days > 14:
            return "Low"

    return "Medium"


# ---------- helpers ----------
def _name_ok(n):
    return bool(n) and n[0].isupper() and n.lower() not in NOT_NAMES


def _tidy(task):
    t = re.sub(r"\s+", " ", task).strip()
    prev = None

    while prev != t:
        prev = t
        t = re.sub(
            r"^(?:to|also|then|just|please|really|definitely|actually)\b[\s,]*",
            "",
            t,
            flags=re.I
        )

    t = t.strip(" ,;:-?!.")
    return (t[0].upper() + t[1:] + ".") if t else ""


def _clause_spans(sent_text, base):
    spans = []
    last = 0

    for m in SPLIT_RE.finditer(sent_text):
        sep = m.group(0).strip()

        if sep == ";" or CUE_RE.search(sent_text[last:m.start()]):
            spans.append((last, m.start()))
            last = m.end()

    spans.append((last, len(sent_text)))

    return [
        (s + base, e + base)
        for s, e in spans
        if e > s
    ]


def _owner_before(text, c_persons, cue_abs_start):
    before = [
        p for p in c_persons
        if p.end_char <= cue_abs_start
    ]

    if not before:
        return None

    last = before[-1]

    if not re.fullmatch(
        r"\s*,?\s*(?:also|then|both|just|all)?\s*",
        text[last.end_char:cue_abs_start],
        re.I
    ):
        return None

    owners = [last.text]

    for prev in reversed(before[:-1]):
        if re.fullmatch(
            r"\s*(?:,|and|&|,\s*and)\s*",
            text[prev.end_char:last.start_char],
            re.I
        ):
            owners.insert(0, prev.text)
            last = prev
        else:
            break

    return " & ".join(owners)


def _parse_clause(text, c_start, c_end, c_persons, last_person):
    ctext = text[c_start:c_end]
    person_texts = {p.text for p in c_persons}

    # Requests
    m = REQUEST_RE.search(ctext)

    if m:
        task = m.group("task")
        owner = None

        for g in ("n1", "n2"):
            n = m.group(g)

            if n and (n in person_texts or _name_ok(n)):
                owner = n
                break

        n2 = m.group("n2")

        if n2 and owner != n2:
            task = f"{task}, {n2}"

        return (owner or "Unassigned"), task

    # Speaker commitments
    m = SPEAKER_RE.search(ctext)

    if m:
        return "Speaker", m.group("task")

    # Named subject and modal
    cue = CUE_RE.search(ctext)

    if cue:
        owner = _owner_before(
            text,
            c_persons,
            c_start + cue.start()
        )

        if not owner and last_person and re.match(
            r"^\W*(?:he|she)\b",
            ctext,
            re.I
        ):
            owner = last_person

        if owner:
            return owner, ctext[cue.end():]

    # Team commitments
    m = LETS_RE.search(ctext)

    if m:
        return "Team", m.group("task")

    m = WE_RE.search(ctext)

    if m:
        return "Team", m.group("task")

    return None


# ---------- deadline ----------
def _resolve_deadline(ctext, c_dates, base):
    low = ctext.lower()

    if re.search(r"\b(eod|end of (?:the |this )?day|tonight|today)\b", low):
        return base

    if re.search(r"\bend of (?:the |this )?week\b", low):
        return base + timedelta(days=(4 - base.weekday()) % 7)

    if re.search(r"\bend of (?:the |this )?month\b", low):
        return base.replace(
            day=calendar.monthrange(base.year, base.month)[1]
        )

    ordered = (
        [e for e in c_dates if e.label_ == "DATE"]
        + [e for e in c_dates if e.label_ == "TIME"]
    )

    for e in ordered:
        phrase = e.text.strip()

        if (
            re.search(rf"\bwithin\s+{re.escape(phrase)}", ctext, re.I)
            or DURATION_RE.fullmatch(phrase)
        ):
            phrase = "in " + phrase

        d = dateparser.parse(
            phrase,
            settings={
                "PREFER_DATES_FROM": "future",
                "RELATIVE_BASE": base
            }
        )

        if d:
            return d.replace(
                hour=0,
                minute=0,
                second=0,
                microsecond=0
            )

    return None


# ---------- main extraction ----------
def extract_action_items(text, meeting_date=None, *args, **kwargs):
    base = (
        meeting_date or datetime.now()
    ).replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0
    )

    doc = _get_nlp()(text)

    items = []
    seen = set()
    last_person = None

    for sent in doc.sents:
        persons = [
            e for e in sent.ents
            if e.label_ == "PERSON"
        ]

        dates = [
            e for e in sent.ents
            if e.label_ in ("DATE", "TIME")
        ]

        for c_start, c_end in _clause_spans(
            sent.text,
            sent.start_char
        ):
            c_persons = [
                e for e in persons
                if e.start_char >= c_start and e.end_char <= c_end
            ]

            c_dates = [
                e for e in dates
                if e.start_char >= c_start and e.end_char <= c_end
            ]

            parsed = _parse_clause(
                text,
                c_start,
                c_end,
                c_persons,
                last_person
            )

            if not parsed:
                continue

            owner, raw_task = parsed
            task = _tidy(raw_task)

            if len(task.split()) < 2 or SOCIAL_RE.match(task):
                continue

            # ML classifier filters rule-based candidates
            if USE_CLASSIFIER:
                probability = _clf_prob(text[c_start:c_end])

                if probability is not None and probability < MODEL_THRESHOLD:
                    continue

            key = (owner.lower(), task.lower())

            if key in seen:
                continue

            seen.add(key)

            ctext = text[c_start:c_end]

            d = _resolve_deadline(
                ctext,
                c_dates,
                base
            )

            iso = d.strftime("%Y-%m-%d") if d else None

            specific = owner not in (
                "Speaker",
                "Team",
                "Unassigned"
            )

            score = int(specific) + int(bool(d))

            items.append({
                "task": task,
                "owner": owner,
                "deadline": (
                    d.strftime("%a, %b %d, %Y")
                    if d else "Not specified"
                ),
                "deadline_iso": iso,
                "priority": detect_priority(ctext, iso, base),
                "confidence": ("Low", "Medium", "High")[score],
            })

        if persons:
            last_person = persons[-1].text

    return items
