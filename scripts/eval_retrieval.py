import csv, json, sys
from collections import defaultdict
from pathlib import Path
from retrieve import DenseRetriever, BM25Retriever, HybridRetriever, RerankRetriever

split = json.load(open("data/eval/split.json"))
dev = set(split["dev"])
with open("data/eval/questions.csv", encoding="utf-8-sig") as f:
    rows = [r for r in csv.DictReader(f)
            if r["qid"] in dev and r["expected_chunk_ids"] != "NONE"]

name = sys.argv[1] if len(sys.argv) > 1 else "dense"
retriever = {"dense": DenseRetriever, "bm25": BM25Retriever, "hybrid": HybridRetriever, "rerank": RerankRetriever, "hybrid_et": lambda: HybridRetriever(index="embedtext"),
"rerank_et": lambda: RerankRetriever(index="embedtext")}[name]()

results = []
for row in rows:
    expected = set(row["expected_chunk_ids"].split(";"))
    got = [cid for cid, _ in retriever.search(row["question"], k=10)]
    rank = next((i + 1 for i, cid in enumerate(got) if cid in expected), None)
    exp_docs = {e.rsplit("-", 1)[0] for e in expected}
    doc_rank = next((i + 1 for i, cid in enumerate(got) if cid.rsplit("-", 1)[0] in exp_docs), None)
    results.append({"qid": row["qid"], "category": row["category"], "rank": rank, "doc_rank": doc_rank, 
                    "expected": sorted(expected), "top5": got[:5]})

n = len(results)
for k in (1, 5, 10):
    hits = sum(1 for r in results if r["rank"] and r["rank"] <= k)
    print(f"hit@{k}: {hits}/{n} = {hits / n:.2f}")
print(f"MRR@10: {sum(1 / r['rank'] for r in results if r['rank']) / n:.3f}")

by_cat = defaultdict(list)
for r in results:
    by_cat[r["category"]].append(r["rank"] is not None and r["rank"] <= 5)
for cat, v in sorted(by_cat.items()):
    print(f"  {cat}: hit@5 {sum(v)}/{len(v)}")

traps = [r for r in results if r["category"] == "trap"]
print(f"  trap (document-level): hit@5 {sum(1 for r in traps if r['doc_rank'] and r['doc_rank'] <= 5)}/{len(traps)}")

print("\nMisses (not in top 5):")
for r in results:
    if not r["rank"] or r["rank"] > 5:
        print(f"  {r['qid']} rank={r['rank']} expected={r['expected']} got={r['top5'][:3]}")

Path("results").mkdir(exist_ok=True)
json.dump(results, open(f"results/retrieval_{name}_dev.json", "w"), indent=2)