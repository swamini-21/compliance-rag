import json
import re
import statistics
import xml.etree.ElementTree as ET
from pathlib import Path
from chunking import split_chunk

ROOT = Path(__file__).resolve().parent.parent
ECFR = ROOT / "data" / "raw" / "ecfr"
OUT_DIR = ROOT / "data" / "chunks"
SKIP_TAGS = {"HEAD", "CITA"}     # heading is stored separately; CITA is amendment history
LEVEL = {"HD1": 1, "HD2": 2, "HD3": 3}   # split at every heading; number = depth


def clean(text):
    return re.sub(r"\s+", " ", text).strip()


def element_text(el):
    return clean("".join(el.itertext())) if el is not None else ""


def make_chunk(doc_id, citation, heading, parts):
    return {"doc_id": doc_id, "citation": citation, "heading": heading,
            "text": "\n".join(p for p in parts if p)}


def section_chunks(root, doc_id):
    chunks = []
    for div in root.iter("DIV8"):
        if div.attrib.get("TYPE") != "SECTION":
            continue
        parts = [element_text(child) for child in div if child.tag not in SKIP_TAGS]
        if any(parts):
            chunks.append(make_chunk(doc_id, f"§ {div.attrib['N']}",element_text(div.find("HEAD")), parts))
    return chunks


def appendix_chunks(root, doc_id):
    chunks = []
    for div in root.iter("DIV9"):
        title = element_text(div.find("HEAD"))
        groups, path, current = [], [], None
        for child in div:
            if child.tag in SKIP_TAGS:
                continue
            if child.tag in LEVEL:
                level = LEVEL[child.tag]
                path = [p for p in path if p[0] < level] + [(level, element_text(child))]
                current = {"heading": " > ".join(text for _, text in path), "parts": []}
                groups.append(current)
            else:
                if current is None:                  # text before the first heading
                    current = {"heading": title, "parts": []}
                    groups.append(current)
                current["parts"].append(element_text(child))
        for g in groups:
            if any(g["parts"]):                      # skip headings with no text under them
                chunks.append(make_chunk(doc_id, title, g["heading"], g["parts"]))
    return chunks


if __name__ == "__main__":
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for meta_path in sorted(ECFR.glob("*.json")):
        meta = json.loads(meta_path.read_text())
        doc_id = f"REG-{meta['part']}"
        root = ET.parse(meta_path.with_suffix(".xml")).getroot()

        sections = section_chunks(root, doc_id)
        appendices = appendix_chunks(root, doc_id)
        chunks = [piece for c in sections + appendices for piece in split_chunk(c)]
        for i, chunk in enumerate(chunks):
            chunk["chunk_id"] = f"{doc_id}-{i:04d}"

        with open(OUT_DIR / f"{doc_id}.jsonl", "w", encoding="utf-8") as f:
            for chunk in chunks:
                f.write(json.dumps(chunk, ensure_ascii=False) + "\n")

        sizes = [len(c["text"]) for c in chunks]
        coverage = sum(sizes) / len(element_text(root))
        print(f"\n{doc_id} ({meta['name']}): {len(sections)} section chunks + "
              f"{len(appendices)} appendix chunks = {len(chunks)}")
        print(f"  chars per chunk: min {min(sizes)}, median {int(statistics.median(sizes))}, max {max(sizes)}")
        print(f"  text coverage: {coverage:.1%}")
        for c in sorted(chunks, key=lambda c: len(c["text"]), reverse=True)[:3]:
            print(f"  largest: {len(c['text']):>7,}  {c['citation']} | {c['heading'][:60]}")