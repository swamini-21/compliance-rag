import csv
import html
import json
import re
from collections import Counter
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
DOCS = RAW / "cfpb" / "docs"
LISTS = [RAW / "cfpb" / "cfpb_guidance.csv", RAW / "cfpb" / "cfpb_current.csv"]
OUT = ROOT / "data" / "manifest.csv"
MIN_CHARS = 1500   # less real text than this usually means an empty or broken file
CODE_BLOCKS = re.compile(r"(?is)<(script|style)\b.*?</\1>")


def html_to_text(raw):
    """Visible text only: drop code blocks and tags, collapse whitespace."""
    raw = CODE_BLOCKS.sub(" ", raw)
    text = re.sub(r"<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def extract_text(path):
    if path.suffix == ".pdf":
        return " ".join(page.extract_text() or "" for page in PdfReader(path).pages)
    return html_to_text(path.read_text(encoding="utf-8", errors="replace"))


def find_problems(text, title, suffix):
    problems = []
    if len(text) < MIN_CHARS:
        problems.append(f"short text ({len(text)} chars)")
    if suffix == ".htm":
        key = re.sub(r"\s+", " ", title[:30]).lower()
        if key not in text.lower():
            problems.append("title not found in text")
    return "; ".join(problems)


def regulation_rows():
    rows = []
    for meta_path in sorted((RAW / "ecfr").glob("*.json")):
        meta = json.loads(meta_path.read_text())
        xml_path = meta_path.with_suffix(".xml")
        text = html_to_text(xml_path.read_text(encoding="utf-8"))
        rows.append({
            "doc_id": f"REG-{meta['part']}", "group": "Regulation",
            "title": f"{meta['name']} (12 CFR Part {meta['part']})",
            "status": "current", "status_date": "", "status_source": "eCFR",
            "superseded_by": "", "issued_date": "", "notes": "",
            "version_date": meta["version_date"],
            "source_url": meta["source_url"], "archived_copy": False,
            "file": xml_path.name, "file_type": ".xml", "text_chars": len(text),
            "check": find_problems(text, "", ".xml"),
        })
    return rows


def guidance_rows():
    rows = []
    for list_path in LISTS:
        with open(list_path, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                files = sorted((p for p in DOCS.glob(f"{r['doc_id']}.*") if p.suffix != ".json"),
                        key=lambda p: p.suffix != ".pdf")   # PDFs first
                row = {k: r.get(k, "") for k in ["doc_id", "group", "title", "status",
                       "status_date", "status_source", "superseded_by", "issued_date", "notes"]}
                row["version_date"] = ""
                if not files:
                    row.update(source_url=r["source_url"], archived_copy=False, file="",
                               file_type="", text_chars=0, check="no file")
                    rows.append(row)
                    continue
                path = files[0]
                meta = json.loads((DOCS / f"{r['doc_id']}.json").read_text())
                text = extract_text(path)
                row.update(
                    source_url=meta.get("pdf_url") or meta.get("text_source_url") or meta.get("final_url") or r["source_url"],
                    archived_copy=meta.get("archived_copy", False),
                    file=path.name, file_type=path.suffix, text_chars=len(text),
                    check=find_problems(text, meta.get("title") or r["title"], path.suffix),
                )
                rows.append(row)
    return rows


if __name__ == "__main__":
    rows = regulation_rows() + guidance_rows()
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} documents to {OUT.name}")
    print("By status:   ", dict(Counter(r["status"] for r in rows)))
    print("By file type:", dict(Counter(r["file_type"] for r in rows)))
    flagged = [r for r in rows if r["check"]]
    print(f"Flagged for review: {len(flagged)}")
    for r in flagged:
        print(f"  {r['doc_id']}: {r['check']}  ({r['text_chars']} chars)")