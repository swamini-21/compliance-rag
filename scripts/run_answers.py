import csv, json, sys
from pathlib import Path
from retrieve import DenseRetriever, BM25Retriever, HybridRetriever, RerankRetriever
from answer import answer

split = json.load(open("data/eval/split.json"))
dev = set(split["dev"])
with open("data/eval/questions.csv", encoding="utf-8-sig") as f:
    rows = [r for r in csv.DictReader(f) if r["qid"] in dev]

name = sys.argv[1] if len(sys.argv) > 1 else "dense"
retriever = {"dense": DenseRetriever, "bm25": BM25Retriever, "hybrid": HybridRetriever, "rerank": RerankRetriever, "hybrid_et": lambda: HybridRetriever(index="embedtext"),
"rerank_et": lambda: RerankRetriever(index="embedtext")}[name]()

Path("results").mkdir(exist_ok=True)
tokens_in = tokens_out = 0
with open(f"results/answers_{name}_dev.jsonl", "w", encoding="utf-8") as out:
    for row in rows:
        
        ids = [cid for cid, _ in retriever.search(row["question"], k=5)]
        text, usage, stop = answer(row["question"], ids)
        tokens_in += usage.input_tokens
        tokens_out += usage.output_tokens
        out.write(json.dumps({"qid": row["qid"], "category": row["category"],
                              "question": row["question"], "retrieved": ids,
                              "answer": text, "stop_reason": stop}) + "\n")
        print(row["qid"], stop, "|", text[:90].replace("\n", " "))

cost = tokens_in * 0.10 / 1e6 + tokens_out * 0.50 / 1e6
print(f"tokens in {tokens_in}, out {tokens_out}, approx cost ${cost:.4f}")
