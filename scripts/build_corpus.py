import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHUNKS_DIR = ROOT / "data" / "chunks"
MANIFEST = ROOT / "data" / "manifest.csv"
OUT = ROOT / "data" / "corpus.jsonl"
DOC_FIELDS = ["group", "status", "status_date", "status_source", "superseded_by",
              "issued_date", "version_date", "source_url", "archived_copy"]

if __name__ == "__main__":
    with open(MANIFEST, encoding="utf-8") as f:
        manifest = {r["doc_id"]: r for r in csv.DictReader(f)}

    corpus, missing = [], []
    for doc_id, doc in manifest.items():
        path = CHUNKS_DIR / f"{doc_id}.jsonl"
        if not path.exists():
            missing.append(doc_id)
            continue
        with open(path, encoding="utf-8") as f:
            for line in f:
                chunk = json.loads(line)
                chunk["doc_title"] = doc["title"]
                chunk.update({k: doc[k] for k in DOC_FIELDS})
                heading = chunk["heading"]
                prefix = doc["title"] if heading == doc["title"] else f"{doc['title']} | {heading}"
                chunk["embed_text"] = f"{prefix}\n{chunk['text']}"
                corpus.append(chunk)

    with open(OUT, "w", encoding="utf-8") as f:
        for chunk in corpus:
            f.write(json.dumps(chunk, ensure_ascii=False) + "\n")

    ids = [c["chunk_id"] for c in corpus]
    by_doc = Counter(c["doc_id"] for c in corpus)
    print(f"Wrote {len(corpus)} chunks from {len(by_doc)} documents to {OUT.name}")
    print("Documents with no chunks:", missing or "none")
    print("Duplicate chunk IDs:", len(ids) - len(set(ids)))
    print("Empty chunks:", sum(1 for c in corpus if not c["text"].strip()))
    print("Longest chunk:", max(len(c["text"]) for c in corpus), "chars")
    print("Chunks by status:", dict(Counter(c["status"] for c in corpus)))
    print("Biggest documents (share of corpus):")
    for doc_id, n in by_doc.most_common(5):
        print(f"  {doc_id}: {n} chunks ({n / len(corpus):.1%})")