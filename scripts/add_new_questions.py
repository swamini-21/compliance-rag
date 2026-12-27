"""Check the new test questions in data/eval/questions_new_swamini.csv and add them to the eval set.

They go into questions.csv and into a separate split, "test_new", so the original locked test
split stays exactly as it was. Run once, after every row is written and verified.
"""
import csv
import io
import json

NEW = "data/eval/questions_new_swamini.csv"
ALL = "data/eval/questions.csv"
CATEGORIES = {"lookup_reg_e", "lookup_reg_z", "lookup_guidance", "trap", "no_answer"}

with open(NEW, encoding="utf-8-sig") as f:
    new = [r for r in csv.DictReader(f) if r["qid"].strip()]
raw = open(ALL, encoding="utf-8-sig", newline="").read()
old = list(csv.DictReader(io.StringIO(raw)))
ids = {json.loads(l)["chunk_id"] for l in open("data/corpus.jsonl", encoding="utf-8")}

problems = []
seen = {r["qid"] for r in old}
for r in new:
    q = r["qid"]
    if q in seen:
        problems.append(f"{q}: qid already used")
    seen.add(q)
    if r["category"] not in CATEGORIES:
        problems.append(f"{q}: category must be one of {sorted(CATEGORIES)}")
    if not r["question"].strip() or not r["expected_answer"].strip():
        problems.append(f"{q}: question and expected_answer are required")
    if r["category"] == "no_answer":
        if r["expected_chunk_ids"] != "NONE":
            problems.append(f"{q}: no_answer rows need expected_chunk_ids = NONE")
    else:
        for cid in r["expected_chunk_ids"].split(";"):
            if cid.strip() not in ids:
                problems.append(f"{q}: chunk {cid!r} is not in the corpus")
    if r["category"] == "trap" and not r["expected_warning"].strip():
        problems.append(f"{q}: trap rows need expected_warning")
if problems:
    print("Not added. Fix these first:")
    print("\n".join("  " + p for p in problems))
    raise SystemExit(1)

nl = "\r\n" if "\r\n" in raw else "\n"
out = io.StringIO()
w = csv.DictWriter(out, fieldnames=list(old[0].keys()), lineterminator=nl)
w.writeheader()
w.writerows(old + [{k: r.get(k, "") for k in old[0]} for r in new])
open(ALL, "w", encoding="utf-8-sig", newline="").write(out.getvalue())

split = json.load(open("data/eval/split.json"))
split["test_new"] = sorted(r["qid"] for r in new)
json.dump(split, open("data/eval/split.json", "w"), indent=2)
cats = {}
for r in new:
    cats[r["category"]] = cats.get(r["category"], 0) + 1
print(f"Added {len(new)} questions to questions.csv and split 'test_new': {cats}")
