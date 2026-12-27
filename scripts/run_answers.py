import csv, json, os, sys, time
from pathlib import Path
from retrieve import DenseRetriever, BM25Retriever, HybridRetriever, RerankRetriever
from answer import answer

name = sys.argv[1] if len(sys.argv) > 1 else "dense"
split_name = sys.argv[2] if len(sys.argv) > 2 else "dev"
run = sys.argv[3] if len(sys.argv) > 3 else "1"
tag = f"{name}_{split_name}_r{run}"

BACKUPS = {"backup": "local-only", "openai": "openai-only"}  # run name -> gateway route
if name in BACKUPS:  # the final system, but answered by one of the LLM gateway's backup models
    if not os.environ.get("GATEWAY_URL"):
        sys.exit("Set GATEWAY_URL and GATEWAY_KEY first, or Claude would answer instead of the backup.")
    os.environ["GATEWAY_ROUTE"] = BACKUPS[name]

split = json.load(open("data/eval/split.json"))
dev = set(split[split_name])
with open("data/eval/questions.csv", encoding="utf-8-sig") as f:
    rows = [r for r in csv.DictReader(f) if r["qid"] in dev]


retriever = {"dense": DenseRetriever, "bm25": BM25Retriever, "hybrid": HybridRetriever, "rerank": RerankRetriever, "hybrid_et": lambda: HybridRetriever(index="embedtext"),
"rerank_et": lambda: RerankRetriever(index="embedtext"),
"backup": RerankRetriever, "openai": RerankRetriever,
"v2": RerankRetriever}[name]()  # v2 = final system after the passage-level status fix

Path("results").mkdir(exist_ok=True)
PRICE_IN, PRICE_OUT = 0.10 / 1e6, 0.50 / 1e6     # claude-haiku-5-5, $ per token (prompts under 100K tokens)
tokens_in = tokens_out = 0
with open(f"results/answers_{tag}.jsonl", "w", encoding="utf-8") as out:
    for row in rows:
        t0 = time.perf_counter()
        ids = [cid for cid, _ in retriever.search(row["question"], k=5)]
        t1 = time.perf_counter()
        text, usage, stop = answer(row["question"], ids)
        t2 = time.perf_counter()
        tokens_in += usage.input_tokens
        tokens_out += usage.output_tokens
        out.write(json.dumps({"qid": row["qid"], "category": row["category"],
                              "question": row["question"], "retrieved": ids,
                              "answer": text, "stop_reason": stop,
                              "retrieval_s": round(t1 - t0, 3), "generation_s": round(t2 - t1, 3),
                              "total_s": round(t2 - t0, 3),
                              "input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens,
                              "cost_usd": usage.input_tokens * PRICE_IN + usage.output_tokens * PRICE_OUT}) + "\n")
        print(row["qid"], stop, f"{t2 - t0:.1f}s", "|", text[:80].replace("\n", " "))

cost = tokens_in * PRICE_IN + tokens_out * PRICE_OUT
print(f"{len(rows)} answers: tokens in {tokens_in}, out {tokens_out}, cost ${cost:.4f}")
