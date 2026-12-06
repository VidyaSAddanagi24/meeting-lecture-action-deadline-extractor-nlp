"""make_seed_data.py: builds data/train_synthetic.csv (text,label).
label 1 = action item, 0 = not an action item.

IMPORTANT: this data is generated from templates. It only bootstraps the model.
Real accuracy must be measured on sentences YOU wrote or collected (data/test_real.csv)."""
import csv
import os
import random

rng = random.Random(42)

NAMES = ["John", "Sarah", "Mike", "Priya", "Arjun", "Kavya", "Rahul", "Anita", "David", "Lisa",
         "Meera", "Karthik", "Divya", "Imran", "Sneha", "Rohan"]
TASKS = ["send the report", "review the slides", "update the budget", "contact the vendor",
         "finalize the design", "prepare the poster", "schedule the interviews", "fix the login bug",
         "test the new version", "submit the invoice", "book the meeting room", "share the notes",
         "write the summary", "check the server logs", "order the equipment", "call the client",
         "update the documentation", "deploy the staging build", "collect the feedback", "draft the proposal"]
WHEN = ["tomorrow", "today", "by Friday", "by next Monday", "before Thursday", "by the end of the week",
        "by November 30th", "by December 18th", "next week", "within two days", "by Wednesday",
        "before the next meeting", "by the fifteenth", "by tonight", "by Tuesday afternoon"]
OBJECTS = ["report", "budget", "design", "campaign", "release", "proposal", "survey", "prototype",
           "schedule", "contract", "presentation", "migration"]
PAST = ["yesterday", "last week", "on Monday", "earlier today", "last month", "last Friday"]
MONTHS = ["November", "December", "January", "March"]

POS = [
    "{n} will {t} {w}.", "{n} should {t} {w}.", "{n} must {t} {w}.", "{n} needs to {t} {w}.",
    "{n} has to {t} {w}.", "{n} is going to {t} {w}.", "{n} will {t}.", "{n} needs to {t}.",
    "Can you {t} {w}, {n}?", "Could you {t} {w}?", "{n}, please {t} {w}.", "Please {t} {w}.",
    "I'll {t} {w}.", "I will {t} {w}.", "Let's {t} {w}.", "We need to {t} {w}.",
    "We should {t} {w}.", "{n} and {m} will {t} {w}.", "{n}, can you {t}?",
    "{t} {w}, {n}.", "Make sure to {t} {w}.", "{n} agreed to {t} {w}.",
]
NEG = [
    "{n} sent the {o} {p}.", "The {o} was completed {p}.", "We discussed the {o} in detail.",
    "Great meeting everyone.", "How was the {o}?", "The {o} looks good so far.",
    "I think the {o} is fine.", "Thanks {n} for the update.", "The weather has been nice this week.",
    "{n} mentioned that the {o} is delayed.", "We decided to launch in {mo}.",
    "Last quarter the team finished the {o}.", "Good morning everyone.", "Let me share my screen.",
    "Can everyone hear me?", "The {o} was approved {p}.", "{n} joined the call late.",
    "That is a good question.", "I agree with {n} on the {o}.", "The {o} had some issues {p}.",
    "We reviewed the {o} {p}.", "Is the {o} ready?", "The meeting started at ten.",
    "Our team grew a lot this year.", "{n} did a great job on the {o}.",
    "The server will restart automatically.", "That should be enough for now.",
    "It will probably rain tomorrow.", "The budget should be around ten thousand.",
    "The new office will have more space.", "Everything will be fine.",
    "The {o} needs more work, in my opinion.", "Next week is going to be busy for everyone.",
    "Let's catch up next week.", "Let's wrap up here.",
]


def fill(tpl):
    n, m = rng.sample(NAMES, 2)
    return tpl.format(n=n, m=m, t=rng.choice(TASKS), w=rng.choice(WHEN), o=rng.choice(OBJECTS),
                      p=rng.choice(PAST), mo=rng.choice(MONTHS))


def build(count_each=200):
    rows = set()
    for tpl_list, label in ((POS, 1), (NEG, 0)):
        tries = 0
        n = 0
        while n < count_each and tries < 5000:
            tries += 1
            text = fill(rng.choice(tpl_list))
            if (text, label) not in rows:
                rows.add((text, label))
                n += 1
    rows = sorted(rows, key=lambda r: rng.random())
    return rows


if __name__ == "__main__":
    os.makedirs("data", exist_ok=True)
    rows = build()
    with open(os.path.join("data", "train_synthetic.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["text", "label"])
        w.writerows(rows)
    pos = sum(r[1] for r in rows)
    print(f"Wrote data/train_synthetic.csv: {len(rows)} rows ({pos} action, {len(rows) - pos} not action)")
    print("Reminder: add your OWN labeled sentences in data/train_real.csv and data/test_real.csv.")