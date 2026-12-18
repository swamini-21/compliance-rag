import csv
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
CSV_PATHS = [ROOT / "data" / "raw" / "cfpb" / "cfpb_guidance.csv",
             ROOT / "data" / "raw" / "cfpb" / "cfpb_current.csv"]
OUT_DIR = ROOT / "data" / "raw" / "cfpb" / "docs"
API = "https://www.federalregister.gov/api/v1/documents.json"
FIELDS = ["document_number", "citation", "title", "type",
          "publication_date", "html_url", "raw_text_url"]
LIMIT = None


def find_fr_document(citation, pub_date):
    """Return the CFPB document published on pub_date whose citation matches, or None."""
    params = {
        "conditions[agencies][]": "consumer-financial-protection-bureau",
        "conditions[publication_date][is]": pub_date,
        "fields[]": FIELDS,
        "per_page": 100,
    }
    response = requests.get(API, params=params, timeout=60)
    response.raise_for_status()
    for doc in response.json().get("results", []):
        if doc.get("citation") == citation:
            return doc
    return None


def download_text(doc, doc_id):
    """Save the document's plain text plus a metadata JSON next to it."""
    url = (f"https://www.govinfo.gov/content/pkg/FR-{doc['publication_date']}"
           f"/html/{doc['document_number']}.htm")
    doc["text_source_url"] = url
    response = requests.get(url, timeout=60)
    response.raise_for_status()
    (OUT_DIR / f"{doc_id}.htm").write_bytes(response.content)
    metadata = {**doc, "doc_id": doc_id,
                "downloaded_at": datetime.now(timezone.utc).isoformat()}
    (OUT_DIR / f"{doc_id}.json").write_text(json.dumps(metadata, indent=2))
    return len(response.content)


if __name__ == "__main__":
    OUT_DIR.mkdir(exist_ok=True)
    rows = []
    for path in CSV_PATHS:
        with open(path, encoding="utf-8") as f:
            rows += [r for r in csv.DictReader(f) if r["fr_citation"]]

    for row in rows[:LIMIT]:
        if (OUT_DIR / f"{row['doc_id']}.htm").exists():
            print(f"SKIP  {row['doc_id']}  already downloaded")
            continue
        doc = find_fr_document(row["fr_citation"], row["issued_date"])
        if doc is None:
            print(f"NOT FOUND  {row['doc_id']}  {row['fr_citation']}  {row['issued_date']}")
        else:
            size = download_text(doc, row["doc_id"])
            print(f"OK  {row['doc_id']}  {doc['document_number']}  {size:,} bytes  {doc['title'][:60]}")
        time.sleep(0.5)   # be polite to a free public API