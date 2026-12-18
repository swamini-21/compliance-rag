import csv
import html
import json
import re
import statistics
from pathlib import Path

from chunking import split_chunk

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "data" / "raw" / "cfpb" / "docs"
OUT_DIR = ROOT / "data" / "chunks"
MANIFEST = ROOT / "data" / "manifest.csv"
PAGE_MARKER = re.compile(r"^\[\[Page \d+\]\]$")
HEADING = re.compile(r"^(?:[IVX]+|[A-Z]|\d+)\.\s+[A-Z][^.]{2,90}$")   # "I. Background", "B. Scope"


def fr_paragraphs(raw_html):
    """Body text between 'AGENCY:' and '[FR Doc', as a list of paragraphs."""
    text = re.sub(r"<[^>]+>", "", html.unescape(raw_html))
    lines = text.splitlines()
    start = next((i for i, l in enumerate(lines) if l.strip().startswith("AGENCY:")), None)
    paragraphs, current = [], []
    for line in lines[start or 0:]:
        s = line.strip()
        if s.startswith("[FR Doc") or s.startswith("BILLING CODE"):
            break
        if PAGE_MARKER.match(s):
            continue
        if not s:                                  # blank line ends a paragraph
            if current:
                paragraphs.append(" ".join(current))
                current = []
            continue
        current.append(s)
    if current:
        paragraphs.append(" ".join(current))
    return paragraphs, start is not None


def doc_chunks(doc_id, title, citation, paragraphs):
    sections, current = [], {"heading": title, "parts": []}
    for p in paragraphs:
        if HEADING.match(p):                        # a section heading starts a new group
            if current["parts"]:
                sections.append(current)
            current = {"heading": p, "parts": []}
        else:
            current["parts"].append(p)
    if current["parts"]:
        sections.append(current)
    chunks = []
    for s in sections:
        chunks.extend(split_chunk({"doc_id": doc_id, "citation": citation,
                                   "heading": s["heading"], "text": "\n".join(s["parts"])}))
    return chunks


if __name__ == "__main__":
    with open(MANIFEST, encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["file_type"] == ".htm"]
    counts, no_start = {}, []
    for row in rows:
        meta = json.loads((DOCS / f"{row['doc_id']}.json").read_text())
        if "document_number" not in meta:          # not a Federal Register document
            continue
        raw = (DOCS / row["file"]).read_text(encoding="utf-8", errors="replace")
        paragraphs, found = fr_paragraphs(raw)
        if not found:
            no_start.append(row["doc_id"])
        chunks = doc_chunks(row["doc_id"], meta["title"], meta["citation"], paragraphs)
        for i, chunk in enumerate(chunks):
            chunk["chunk_id"] = f"{row['doc_id']}-{i:04d}"
        with open(OUT_DIR / f"{row['doc_id']}.jsonl", "w", encoding="utf-8") as f:
            for chunk in chunks:
                f.write(json.dumps(chunk, ensure_ascii=False) + "\n")
        counts[row["doc_id"]] = len(chunks)

    print(f"Federal Register documents chunked: {len(counts)}")
    print(f"Total chunks: {sum(counts.values())}, median per doc: {statistics.median(counts.values())}")
    print("Fewest chunks:", sorted(counts.items(), key=lambda kv: kv[1])[:4])
    print("Most chunks:  ", sorted(counts.items(), key=lambda kv: kv[1])[-4:])
    print("No 'AGENCY:' line found:", no_start or "none")