import csv
import html
import json
import re
from collections import Counter
from pathlib import Path

from pypdf import PdfReader

from build_manifest import CODE_BLOCKS
from chunking import split_chunk

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "data" / "raw" / "cfpb" / "docs"
OUT_DIR = ROOT / "data" / "chunks"
MANIFEST = ROOT / "data" / "manifest.csv"
MAIN = re.compile(r"(?is)<main\b.*?</main>")
HEADING_SPLIT = re.compile(r"(?is)<h[23][^>]*>(.*?)</h[23]>")
BLOCK_END = re.compile(r"(?i)<br\s*/?>|</(?:p|li|div|tr)>")


def tags_to_text(fragment):
    text = html.unescape(re.sub(r"<[^>]+>", " ", BLOCK_END.sub("\n", fragment)))
    lines = (re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines())
    return "\n".join(line for line in lines if line)


def pdf_chunks(path, doc_id, title):
    chunks = []
    for page_number, page in enumerate(PdfReader(path).pages, start=1):
        text = re.sub(r"\s+", " ", page.extract_text() or "").strip()
        if text:
            base = {"doc_id": doc_id, "citation": f"{title}, p. {page_number}",
                    "heading": title, "page": page_number, "text": text}
            chunks.extend(split_chunk(base))
    return chunks


def html_chunks(path, doc_id, title):
    raw = path.read_text(encoding="utf-8", errors="replace")
    match = MAIN.search(raw)
    body = CODE_BLOCKS.sub(" ", match.group(0) if match else raw)
    pieces = HEADING_SPLIT.split(body)          # [intro, heading1, body1, heading2, body2, ...]
    sections = [(title, pieces[0])] + list(zip(pieces[1::2], pieces[2::2]))
    chunks = []
    for heading_html, section_html in sections:
        text = tags_to_text(section_html)
        if text:
            heading = tags_to_text(heading_html) or title
            chunks.extend(split_chunk({"doc_id": doc_id, "citation": title,
                                       "heading": heading, "text": text}))
    return chunks


if __name__ == "__main__":
    with open(MANIFEST, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    counts, kinds = {}, Counter()
    for row in rows:
        if row["file_type"] not in (".pdf", ".htm"):
            continue
        meta = json.loads((DOCS / f"{row['doc_id']}.json").read_text())
        if row["file_type"] == ".htm" and "document_number" in meta:
            continue                                # Federal Register docs: done in step 3
        path = DOCS / row["file"]
        if row["file_type"] == ".pdf":
            chunks = pdf_chunks(path, row["doc_id"], row["title"])
        else:
            chunks = html_chunks(path, row["doc_id"], row["title"])
        for i, chunk in enumerate(chunks):
            chunk["chunk_id"] = f"{row['doc_id']}-{i:04d}"
        with open(OUT_DIR / f"{row['doc_id']}.jsonl", "w", encoding="utf-8") as f:
            for chunk in chunks:
                f.write(json.dumps(chunk, ensure_ascii=False) + "\n")
        counts[row["doc_id"]] = len(chunks)
        kinds[row["file_type"]] += 1

    print(f"Documents chunked: {len(counts)}  {dict(kinds)}")
    print(f"Total chunks: {sum(counts.values())}")
    print("Fewest chunks:", sorted(counts.items(), key=lambda kv: kv[1])[:5])
    print("Most chunks:  ", sorted(counts.items(), key=lambda kv: kv[1])[-4:])
    print("Zero chunks:  ", [d for d, n in counts.items() if n == 0] or "none")