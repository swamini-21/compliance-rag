import json, sys                                                    # NEW: sys
from pathlib import Path
import numpy as np
from sentence_transformers import SentenceTransformer

MODEL = "BAAI/bge-base-en-v1.5"
OUT = Path("data/index")
OUT.mkdir(parents=True, exist_ok=True)

name = sys.argv[1] if len(sys.argv) > 1 else "baseline"             # NEW
field = "embed_text" if name == "embedtext" else "text"             # NEW

chunks = [json.loads(line) for line in open("data/corpus.jsonl", encoding="utf-8")]
print(f"{len(chunks)} chunks, embedding field: {field}")

model = SentenceTransformer(MODEL, device="cuda")
texts = [c[field] for c in chunks]                                  # CHANGED
vectors = model.encode(texts, batch_size=64, normalize_embeddings=True,
                       show_progress_bar=True).astype(np.float32)

np.save(OUT / f"{name}_vectors.npy", vectors)                       # CHANGED
ids = [c["chunk_id"] for c in chunks]
(OUT / f"{name}_ids.json").write_text(json.dumps(ids))              # CHANGED
print("saved", name, vectors.shape)