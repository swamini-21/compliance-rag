import csv, json
from retrieve import DenseRetriever, ChromaRetriever

split = json.load(open("data/eval/split.json"))
with open("data/eval/questions.csv", encoding="utf-8-sig") as f:
    rows = [r for r in csv.DictReader(f) if r["qid"] in set(split["dev"])]

exact, chroma = DenseRetriever(), ChromaRetriever()
same10, overlaps = 0, []
for r in rows:
    a = [c for c, _ in exact.search(r["question"], k=50)]
    b = [c for c, _ in chroma.search(r["question"], k=50)]
    overlaps.append(len(set(a) & set(b)) / 50)
    same10 += a[:10] == b[:10]
print(f"dev questions: {len(rows)}")
print(f"identical top-10 (same order): {same10}/{len(rows)}")
print(f"top-50 overlap: mean {sum(overlaps)/len(overlaps):.3f}, min {min(overlaps):.2f}")