"""Blind human review of a sample of answers (judge check + citation support).

Usage:  python scripts/make_review_sheet.py v2 1 20
Samples answers from run 1 of the dev and test runs (seed 42, spread over categories, answerable
questions that got an answer). Writes:
  results/human_review_packet.md  question, reference, answer and the cited passages, to read
  results/human_review.csv        one row per answer with empty columns for your grades
The judge's verdict is NOT shown, so your grade is independent. judge_agreement.py compares them later.
"""
import csv
import json
import random
import sys
from collections import defaultdict

name = sys.argv[1] if len(sys.argv) > 1 else "v2"
run = sys.argv[2] if len(sys.argv) > 2 else "1"
n_total = int(sys.argv[3]) if len(sys.argv) > 3 else 20

with open("data/eval/questions.csv", encoding="utf-8-sig") as f:
    qs = {r["qid"]: r for r in csv.DictReader(f)}
chunks = {json.loads(l)["chunk_id"]: json.loads(l) for l in open("data/corpus.jsonl", encoding="utf-8")}

pool = defaultdict(list)
for split_name in ("dev", "test"):
    scores = {s["qid"]: s for s in json.load(open(f"results/scores_{name}_{split_name}_r{run}.json"))}
    for line in open(f"results/answers_{name}_{split_name}_r{run}.jsonl", encoding="utf-8"):
        a = json.loads(line)
        s = scores[a["qid"]]
        if a["category"] != "no_answer" and not s["idk"]:
            pool[a["category"]].append(dict(a, split=split_name, cited=s["cited"]))

rng = random.Random(42)
cats = sorted(pool)
sample = []
for i in range(n_total):                           # round-robin over categories
    cat = cats[i % len(cats)]
    left = [a for a in pool[cat] if a not in sample]
    if left:
        sample.append(rng.choice(left))
rng.shuffle(sample)

with open("results/human_review_packet.md", "w", encoding="utf-8") as md:
    md.write("# Human review packet\n\nFor each answer: grade it against the reference (correct / partial / "
             "incorrect), then check every cited passage. Enter grades in results/human_review.csv.\n")
    for i, a in enumerate(sample, 1):
        q = qs[a["qid"]]
        md.write(f"\n---\n\n## {i}. {a['qid']} ({a['split']}, {a['category']})\n\n**Question:** {q['question']}\n\n"
                 f"**Reference:** {q['expected_answer']}\n\n**Answer:**\n\n{a['answer']}\n\n**Cited passages:**\n")
        for cid in a["cited"]:
            c = chunks.get(cid)
            if c:
                md.write(f"\n- **{cid}** ({c['citation']}, status {c['status']})\n\n  {c['text'][:1500]}\n")

with open("results/human_review.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["item", "qid", "split", "category", "my_verdict", "claims_total", "claims_supported",
                "citations_total", "citations_that_support_a_claim", "notes"])
    for i, a in enumerate(sample, 1):
        w.writerow([i, a["qid"], a["split"], a["category"], "", "", "", len(a["cited"]), "", ""])
print(f"Sampled {len(sample)} answers -> results/human_review_packet.md and results/human_review.csv")
