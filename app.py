from flask import Flask, render_template
import spacy
import dateparser

from datetime import datetime
import json

def export_to_json(action_items, filename="action_items.json"):
    with open(filename, "w") as f:
        json.dump(action_items, f, indent=2)
    print(f"Exported {len(action_items)} action items to {filename}")
app = Flask(__name__)
nlp = spacy.load("en_core_web_sm")

def extract_action_items(text):
    doc = nlp(text)
    results = []

    # Split into sentences so each action item stays separate
    for sent in doc.sents:
        sent_doc = nlp(sent.text)

        # Find PERSON entities in this sentence
        owner = None
        for ent in sent_doc.ents:
            if ent.label_ == "PERSON":
                owner = ent.text
                break  # take the first person found

        # Find DATE/TIME entities in this sentence
        deadline = None
        for ent in sent_doc.ents:
            if ent.label_ in ("DATE", "TIME"):
                parsed = dateparser.parse(
                    ent.text,
                    settings={"PREFER_DATES_FROM": "future", "RELATIVE_BASE": datetime.now()}
                )
                if parsed:
                    deadline = parsed.strftime("%b %d, %Y")
                break

        # Only count it as an action item if we found at least a person or a deadline
        if owner and  deadline:
            results.append({
                "task": sent.text.strip(),
                "owner": owner if owner else "Unknown",
                "deadline": deadline if deadline else "Not found"
            })

    return results


@app.route("/")
def home():
    sample_text =sample_text = """
So John, can you send over the report by next Friday?
Yeah I'll get that done. Also Sarah needs to review the slides before end of this week.
We should also follow up with the client soon.
I think Mike is going to handle the budget review by October 3rd.
Great meeting everyone, let's catch up next week.
"""

    summary = "This is a placeholder summary."
    action_items = extract_action_items(sample_text)
    export_to_json(action_items)
    return render_template("index.html", summary=summary, action_items=action_items)


if __name__ == "__main__":
    app.run(debug=True)