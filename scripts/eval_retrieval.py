import csv, json, sys
from collections import defaultdict
from pathlib import Path
from retrieve import DenseRetriever, BM25Retriever, HybridRetriever, RerankRetriever

name = sys.argv[1] if len(sys.argv) > 1 else "dense"
split_name = sys.argv[2] if len(sys.argv) > 2 else "dev"

split = json.load(open("data/eval/split.json"))
dev = set(split[split_name])
with open("data/eval/questions.csv", encoding="utf-8-sig") as f:
    rows = [r for r in csv.DictReader(f)
            if r["qid"] in dev and r["expected_chunk_ids"] != "NONE"]

retriever = {"dense": DenseRetriever, "bm25": BM25Retriever, "hybrid": HybridRetriever, "rerank": RerankRetriever, "hybrid_et": lambda: HybridRetriever(index="embedtext"),
"rerank_et": lambda: RerankRetriever(index="embedtext"), "v2": RerankRetriever}[name]()

results = []
for row in rows:
    expected = set(row["expected_chunk_ids"].split(";"))
    got = [cid for cid, _ in retriever.search(row["question"], k=10)]
    rank = next((i + 1 for i, cid in enumerate(got) if cid in expected), None)
    exp_docs = {e.rsplit("-", 1)[0] for e in expected}
    doc_rank = next((i + 1 for i, cid in enumerate(got) if cid.rsplit("-", 1)[0] in exp_docs), None)
    results.append({"qid": row["qid"], "category": row["category"], "rank": rank, "doc_rank": doc_rank,
                    "recall@5": len(expected & set(got[:5])) / len(expected),
                    "recall@10": len(expected & set(got)) / len(expected),
                    "expected": sorted(expected), "top10": got})

n = len(results)
for k in (1, 5, 10):
    hits = sum(1 for r in results if r["rank"] and r["rank"] <= k)
    print(f"hit@{k}: {hits}/{n} = {hits / n:.2f}")
print(f"MRR@10: {sum(1 / r['rank'] for r in results if r['rank']) / n:.3f}")

by_cat = defaultdict(list)
for r in results:
    by_cat[r["category"]].append(r)
print("\nBy category: hit@5 (exact passage) | document in top 5 | recall@10 | MRR@10")
for cat, rs in sorted(by_cat.items()):
    hit5 = sum(1 for r in rs if r["rank"] and r["rank"] <= 5)
    doc5 = sum(1 for r in rs if r["doc_rank"] and r["doc_rank"] <= 5)
    rec10 = sum(r["recall@10"] for r in rs) / len(rs)
    mrr = sum(1 / r["rank"] for r in rs if r["rank"]) / len(rs)
    print(f"  {cat:16} {hit5}/{len(rs)} | {doc5}/{len(rs)} | {rec10:.2f} | {mrr:.3f}")

traps = [r for r in results if r["category"] == "trap"]
print(f"  trap (document-level): hit@5 {sum(1 for r in traps if r['doc_rank'] and r['doc_rank'] <= 5)}/{len(traps)}")

print("\nMisses (not in top 5):")
for r in results:
    if not r["rank"] or r["rank"] > 5:
        print(f"  {r['qid']} rank={r['rank']} expected={r['expected']} got={r['top10'][:3]}")

Path("results").mkdir(exist_ok=True)
json.dump(results, open(f"results/retrieval_{name}_{split_name}.json", "w"), indent=2)