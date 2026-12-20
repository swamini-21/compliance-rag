import json
import sys
from pathlib import Path

CORPUS = Path(__file__).resolve().parent.parent / "data" / "corpus.jsonl"
terms = [t.lower() for t in sys.argv[1:]]

with open(CORPUS, encoding="utf-8") as f:
    for line in f:
        c = json.loads(line)
        text = c["text"].lower()
        if all(t in text for t in terms):
            pos = text.find(terms[0])
            snippet = c["text"][max(0, pos - 150): pos + 250].replace("\n", " ")
            print(f"{c['chunk_id']} | {c['status']} | {c['citation']} | {c['heading'][:50]}")
            print(f"    ...{snippet}...\n")