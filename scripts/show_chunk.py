import json
import sys
from pathlib import Path

CORPUS = Path(__file__).resolve().parent.parent / "data" / "corpus.jsonl"
with open(CORPUS, encoding="utf-8") as f:
    for line in f:
        c = json.loads(line)
        if c["chunk_id"] == sys.argv[1]:
            print(f"{c['chunk_id']} | {c['status']} | {c['citation']} | part {c.get('part')}")
            print(f"Heading: {c['heading']}\n")
            print(c["text"])