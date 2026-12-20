import csv, json, random
from collections import defaultdict

SEED = 42
TEST_FRACTION = 0.3

split = json.load(open("data/eval/split.json"))
already = set(split["dev"]) | set(split["test"])
with open("data/eval/questions.csv", encoding="utf-8-sig") as f:
    new = [r for r in csv.DictReader(f) if r["qid"] not in already]

by_cat = defaultdict(list)
for r in new:
    by_cat[r["category"]].append(r["qid"])

rng = random.Random(SEED)
new_test = []
for cat in sorted(by_cat):
    qids = sorted(by_cat[cat])
    n_test = max(1, round(len(qids) * TEST_FRACTION))
    new_test += rng.sample(qids, n_test)
    print(f"{cat}: {len(qids)} new, {n_test} test")

new_dev = [r["qid"] for r in new if r["qid"] not in new_test]
split["dev"] = sorted(split["dev"] + new_dev)
split["test"] = sorted(split["test"] + new_test)
split["batch2"] = {"dev": sorted(new_dev), "test": sorted(new_test)}
json.dump(split, open("data/eval/split.json", "w"), indent=2)
print(f"total dev {len(split['dev'])}, test {len(split['test'])}")