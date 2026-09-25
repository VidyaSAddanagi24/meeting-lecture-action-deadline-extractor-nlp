import spacy
import dateparser
from datetime import datetime

# Load the pretrained model
nlp = spacy.load("en_core_web_sm")

def extract_dates(text):
    """
    Takes raw text, finds DATE/TIME entities via spaCy,
    then converts them to actual datetime objects using dateparser.
    """
    doc = nlp(text)
    results = []

    for ent in doc.ents:
        if ent.label_ in ("DATE", "TIME"):
            parsed = dateparser.parse(
                ent.text,
                settings={
                    "PREFER_DATES_FROM": "future",  # deadlines are almost always future
                    "RELATIVE_BASE": datetime.now()
                }
            )
            results.append({
                "raw_text": ent.text,
                "parsed_date": parsed.isoformat() if parsed else None
            })

    return results


# --- Test sentences ---
test_sentences = [
    "John will send the report by next Friday.",
    "We need this finished before EOD Monday.",
    "The deadline is September 30th.",
    "Please submit it by 5pm tomorrow.",
    "Sarah needs to review the slides by the end of this week.",
    "The client meeting is scheduled for October 3, 2026.",
    "Can you finish this in the next two days?",
    "The task is due next Wednesday at noon.",
    "Let's wrap this up by the 15th.",
    "This needs to be done ASAP, ideally by tonight.",
]

for sentence in test_sentences:
    print(f"\nInput: {sentence}")
    dates = extract_dates(sentence)
    if dates:
        for d in dates:
            print(f"  → Found: '{d['raw_text']}' → {d['parsed_date']}")
    else:
        print("  → No date entities found")