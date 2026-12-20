import json
import re
from rank_bm25 import BM25Okapi
import numpy as np
from sentence_transformers import SentenceTransformer, CrossEncoder
import torch
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

MODEL = "BAAI/bge-base-en-v1.5"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

class DenseRetriever:
    def __init__(self, name="baseline"):
        self.vectors = np.load(f"data/index/{name}_vectors.npy")
        self.ids = json.load(open(f"data/index/{name}_ids.json"))
        self.model = SentenceTransformer(MODEL, device=DEVICE)

    def search(self, query, k=5):
        q = self.model.encode([QUERY_PREFIX + query], normalize_embeddings=True)[0]
        scores = self.vectors @ q              # cosine similarity with every chunk
        top = np.argsort(-scores)[:k]
        return [(self.ids[i], float(scores[i])) for i in top]

STOP = {"the", "a", "an", "of", "to", "and", "or", "in", "on", "for", "is", "are", "be",
        "does", "do", "what", "how", "can", "must", "it", "its", "that", "this", "with",
        "by", "if", "when", "which", "their", "they"}

def tokenize(text):
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP]

class BM25Retriever:
    def __init__(self):
        self.ids, docs = [], []
        for line in open("data/corpus.jsonl", encoding="utf-8"):
            c = json.loads(line)
            self.ids.append(c["chunk_id"])
            docs.append(tokenize(c["text"]))
        self.bm25 = BM25Okapi(docs)

    def search(self, query, k=5):
        scores = self.bm25.get_scores(tokenize(query))
        top = np.argsort(-scores)[:k]
        return [(self.ids[i], float(scores[i])) for i in top]

class HybridRetriever:
    def __init__(self, rrf_k=60, depth=50, index="baseline"):
        self.dense = DenseRetriever(index)
        self.bm25 = BM25Retriever()
        self.rrf_k, self.depth = rrf_k, depth

    def search(self, query, k=5):
        fused = {}
        for retriever in (self.dense, self.bm25):
            for rank, (cid, _) in enumerate(retriever.search(query, k=self.depth), start=1):
                fused[cid] = fused.get(cid, 0) + 1 / (self.rrf_k + rank)
        return sorted(fused.items(), key=lambda x: -x[1])[:k]

class RerankRetriever:
    def __init__(self, candidates=30, index="baseline"):
        self.first = HybridRetriever(index=index)
        self.reranker = CrossEncoder("BAAI/bge-reranker-base", max_length=512, device=DEVICE)
        self.candidates = candidates
        self.text = {}
        for line in open("data/corpus.jsonl", encoding="utf-8"):
            c = json.loads(line)
            self.text[c["chunk_id"]] = c["text"]

    def search(self, query, k=5):
        cands = [cid for cid, _ in self.first.search(query, k=self.candidates)]
        scores = self.reranker.predict([(query, self.text[c]) for c in cands])
        order = np.argsort(-scores)[:k]
        return [(cands[i], float(scores[i])) for i in order]