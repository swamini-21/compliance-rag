"""Does the status fix change answers when the dead regulation text IS retrieved?

On the normal runs, search often returns the rule document (always labelled vacated/nullified)
instead of the regulation passage, so those runs say little about the fix itself. This check
removes search from the picture: each dead-rule trap question gets exactly its expected passages
("oracle retrieval"), answered twice:
  v1 labels: the passages as version 1 saw them (status "current", no NOT IN EFFECT markers)
  v2 labels: the passages with the passage-level status fix
Counts how often each answer starts with WARNING. Usage: python scripts/oracle_status_check.py 3
"""
import copy
import csv
import json
import sys
import answer as A

runs = int(sys.argv[1]) if len(sys.argv) > 1 else 3
chunks = A.load_chunks()
with open("data/eval/questions.csv", encoding="utf-8-sig") as f:
    qs = [r for r in csv.DictReader(f) if r["category"] == "trap"]

def touched(c):
    return c.get("not_in_effect") or c.get("status_scope", "document") != "document"

targets = [q for q in qs if any(touched(chunks[c]) for c in q["expected_chunk_ids"].split(";") if c in chunks)]
v2 = dict(chunks)
v1 = {}
for cid, c in chunks.items():
    if touched(c):
        c = copy.deepcopy(c)
        c.pop("not_in_effect", None)
        c.update(status="current", status_date="", status_source="eCFR", status_scope="document")
    v1[cid] = c

results = []
for q in targets:
    ids = [c for c in q["expected_chunk_ids"].split(";") if c in chunks and touched(chunks[c])]  # regulation text only
    row = {"qid": q["qid"], "question": q["question"], "passages": ids}
    for label, view in (("v1", v1), ("v2", v2)):
        A.CHUNKS.clear()
        A.CHUNKS.update(view)
        answers = [A.answer(q["question"], ids)[0] for _ in range(runs)]
        row[label] = answers
        row[label + "_warned"] = sum(a.lstrip("* ").upper().startswith("WARNING") for a in answers)
    results.append(row)
    print(f"{q['qid']}: warned v1 {row['v1_warned']}/{runs}, v2 {row['v2_warned']}/{runs} | {q['question'][:70]}")

n = len(results) * runs
print(f"\nTotal: v1 labels warned {sum(r['v1_warned'] for r in results)}/{n}, "
      f"v2 labels warned {sum(r['v2_warned'] for r in results)}/{n} ({len(results)} questions x {runs} runs)")
json.dump(results, open("results/oracle_status_check.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)
print("Saved results/oracle_status_check.json")
