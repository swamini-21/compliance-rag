import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHUNKS_DIR = ROOT / "data" / "chunks"
MANIFEST = ROOT / "data" / "manifest.csv"
OUT = ROOT / "data" / "corpus.jsonl"
PASSAGES = ROOT / "data" / "passage_status.json"   # from mark_dead_text.py


def last_checked(doc):
    """Date the source and its status were last downloaded and checked (from the download sidecar)."""
    raw = ROOT / "data" / "raw"
    if doc["doc_id"].startswith("REG-"):
        side = raw / "ecfr" / Path(doc["file"]).with_suffix(".json").name
    else:
        side = raw / "cfpb" / "docs" / f"{doc['doc_id']}.json"
    return json.loads(side.read_text())["downloaded_at"][:10] if side.exists() else ""
DOC_FIELDS = ["group", "status", "status_date", "status_source", "superseded_by",
              "issued_date", "version_date", "source_url", "archived_copy"]

if __name__ == "__main__":
    with open(MANIFEST, encoding="utf-8") as f:
        manifest = {r["doc_id"]: r for r in csv.DictReader(f)}

    # Passage-level status: some regulation text was added by rules that never took effect.
    passages = json.loads(PASSAGES.read_text(encoding="utf-8")) if PASSAGES.exists() else {}

    checked = {doc_id: last_checked(doc) for doc_id, doc in manifest.items()}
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
                chunk["status_scope"] = "document"
                chunk["last_checked"] = checked[doc_id]
                for rule in passages.get(chunk["chunk_id"], {}).get("rules", []):
                    if rule["fully"]:     # the whole passage comes from a dead rule
                        chunk.update({"status": rule["status"], "status_date": rule["status_date"],
                                      "status_source": f"text added by the {rule['title']}; {rule['status_source']}"})
                        chunk["status_scope"] = f"passage ({rule['rule']}, {rule['title']})"
                    else:                 # only some sentences are dead; the rest is in effect
                        chunk.setdefault("not_in_effect", []).append(
                            {k: rule[k] for k in ("rule", "title", "status", "status_date", "sentences", "replaces")})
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
    print("Passage-level fixes: fully dead", sum(c["status_scope"].startswith("passage") for c in corpus),
          "| partly dead", sum(bool(c.get("not_in_effect")) for c in corpus))
    print("Biggest documents (share of corpus):")
    for doc_id, n in by_doc.most_common(5):
        print(f"  {doc_id}: {n} chunks ({n / len(corpus):.1%})")