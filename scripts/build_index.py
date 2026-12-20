import json
from pathlib import Path
import numpy as np
from sentence_transformers import SentenceTransformer

MODEL = "BAAI/bge-base-en-v1.5"
OUT = Path("data/index")
OUT.mkdir(parents=True, exist_ok=True)

chunks = [json.loads(line) for line in open("data/corpus.jsonl", encoding="utf-8")]
print(f"{len(chunks)} chunks")

model = SentenceTransformer(MODEL, device="cuda")
texts = [c["text"] for c in chunks]          # baseline: plain text
vectors = model.encode(texts, batch_size=64, normalize_embeddings=True,
                       show_progress_bar=True).astype(np.float32)

np.save(OUT / "baseline_vectors.npy", vectors)
ids = [c["chunk_id"] for c in chunks]
(OUT / "baseline_ids.json").write_text(json.dumps(ids))
print("saved", vectors.shape)