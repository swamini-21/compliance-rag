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


def already_downloaded(doc_id):
    return any(OUT_DIR.glob(f"{doc_id}.*"))


def download_url(row):
    """Download one link-only document; return a short status string."""
    response = requests.get(row["source_url"], timeout=60)
    archived = False
    if response.status_code == 404:
        # page removed: try the Wayback Machine snapshot closest to early 2025
        archive_url = f"https://web.archive.org/web/2025id_/{row['source_url']}"
        response = requests.get(archive_url, timeout=60)
        archived = True
    if response.status_code != 200:
        return f"FAILED {response.status_code}"

    content_type = response.headers.get("Content-Type", "")
    ext = ".pdf" if "pdf" in content_type.lower() else ".htm"
    (OUT_DIR / f"{row['doc_id']}{ext}").write_bytes(response.content)

    metadata = {
        "doc_id": row["doc_id"],
        "title": row["title"],
        "source_url": row["source_url"],
        "final_url": response.url,              # differs if we were redirected
        "redirected": bool(response.history),
        "content_type": content_type,
        "bytes": len(response.content),
        "downloaded_at": datetime.now(timezone.utc).isoformat(),
        "archived_copy": archived,
    }
    (OUT_DIR / f"{row['doc_id']}.json").write_text(json.dumps(metadata, indent=2))
    note = "  ARCHIVED COPY" if archived else ""
    if response.history and not archived:
        note = f"  REDIRECTED to {response.url}"
    return f"OK {ext} {len(response.content):,} bytes{note}"


if __name__ == "__main__":
    rows = []
    for path in CSV_PATHS:
        with open(path, encoding="utf-8") as f:
            rows += [r for r in csv.DictReader(f) if r["source_url"] and not r["fr_citation"]]
    print(f"{len(rows)} link-only documents")
    for row in rows:
        if already_downloaded(row["doc_id"]):
            print(f"SKIP  {row['doc_id']}")
            continue
        try:
            status = download_url(row)
        except requests.RequestException as error:
            status = f"ERROR {type(error).__name__}"
        print(f"{row['doc_id']}  {status}  {row['title'][:50]}")
        time.sleep(0.5)