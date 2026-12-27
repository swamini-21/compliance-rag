"""Compare your blind grades (results/human_review.csv) with the Sonnet judge, and report
supported-claim rate and citation precision from your review.

Usage:  python scripts/judge_agreement.py v2 1
"""
import csv
import json
import sys
from collections import Counter

name = sys.argv[1] if len(sys.argv) > 1 else "v2"
run = sys.argv[2] if len(sys.argv) > 2 else "1"
judge = {}
for split_name in ("dev", "test"):
    for s in json.load(open(f"results/scores_{name}_{split_name}_r{run}.json")):
        judge[s["qid"]] = s["verdict"]

rows = [r for r in csv.DictReader(open("results/human_review.csv", encoding="utf-8-sig")) if r["my_verdict"].strip()]
pairs = [(r["my_verdict"].strip().lower(), judge[r["qid"]]) for r in rows]
agree = sum(h == j for h, j in pairs)
print(f"Judge agreement with your grade: {agree}/{len(pairs)} exact")
strict = sum((h == "correct") == (j == "correct") for h, j in pairs)
print(f"Agreement on correct vs not correct: {strict}/{len(pairs)}")
print("Disagreements (you -> judge):", dict(Counter(f"{h} -> {j}" for h, j in pairs if h != j)) or "none")
for r, (h, j) in zip(rows, pairs):
    if h != j:
        print(f"  {r['qid']}: you {h}, judge {j}  {r['notes']}")

num = lambda k: sum(int(r[k]) for r in rows if r[k].strip())
if num("claims_total"):
    print(f"Supported claims: {num('claims_supported')}/{num('claims_total')}")
if num("citations_total"):
    print(f"Citations that support a claim (citation precision): "
          f"{num('citations_that_support_a_claim')}/{num('citations_total')}")
