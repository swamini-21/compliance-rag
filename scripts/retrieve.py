import json
import numpy as np
from sentence_transformers import SentenceTransformer

MODEL = "BAAI/bge-base-en-v1.5"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

class DenseRetriever:
    def __init__(self, name="baseline"):
        self.vectors = np.load(f"data/index/{name}_vectors.npy")
        self.ids = json.load(open(f"data/index/{name}_ids.json"))
        self.model = SentenceTransformer(MODEL, device="cuda")

    def search(self, query, k=5):
        q = self.model.encode([QUERY_PREFIX + query], normalize_embeddings=True)[0]
        scores = self.vectors @ q              # cosine similarity with every chunk
        top = np.argsort(-scores)[:k]
        return [(self.ids[i], float(scores[i])) for i in top]