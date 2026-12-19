import csv, json, random
from collections import defaultdict

SEED = 42
TEST_FRACTION = 0.3

with open("data/eval/questions.csv", encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))

by_cat = defaultdict(list)
for r in rows:
    by_cat[r["category"]].append(r["qid"])

rng = random.Random(SEED)
test = []
for cat in sorted(by_cat):
    qids = sorted(by_cat[cat])
    n_test = max(1, round(len(qids) * TEST_FRACTION))
    picked = rng.sample(qids, n_test)
    test += picked
    print(f"{cat}: {len(qids)} total, {n_test} test")

dev = sorted(q for q in (r["qid"] for r in rows) if q not in test)
split = {"seed": SEED, "dev": dev, "test": sorted(test)}
with open("data/eval/split.json", "w") as f:
    json.dump(split, f, indent=2)
print(f"dev {len(dev)}, test {len(test)}")