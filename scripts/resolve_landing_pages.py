import csv
import html
import json
import re
import time
from pathlib import Path
from urllib.parse import urljoin

import requests

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "data" / "raw" / "cfpb" / "docs"
MANIFEST = ROOT / "data" / "manifest.csv"
PDF_LINK = re.compile(r'href="([^"]+?\.pdf)"', re.IGNORECASE)
PDF_OVERRIDES = {
    # CFPB PDF deleted and not archived; GPO permanent copy found manually
    "OG-37": "https://www.govinfo.gov/content/pkg/GOVPUB-FR-PURL-gpo73671/pdf/GOVPUB-FR-PURL-gpo73671.pdf",
}


def find_pdf_links(page_html, base_url):
    links = []
    for href in PDF_LINK.findall(page_html):
        url = urljoin(base_url, html.unescape(href))
        if url not in links:
            links.append(url)
    return links


def download_pdf(url):
    """Try the live file, then the Wayback Machine; return (response, archived)."""
    response = requests.get(url, timeout=60)
    if response.status_code == 404:
        response = requests.get(f"https://web.archive.org/web/2025id_/{url}", timeout=60)
        return response, True
    return response, False


if __name__ == "__main__":
    with open(MANIFEST, encoding="utf-8") as f:
        landing = [r for r in csv.DictReader(f)
                   if r["file_type"] == ".htm" and "title not found" in r["check"]]
    print(f"{len(landing)} landing pages to resolve")
    for row in landing:
        doc_id = row["doc_id"]
        if (DOCS / f"{doc_id}.pdf").exists():
            print(f"SKIP  {doc_id}")
            continue
        meta_path = DOCS / f"{doc_id}.json"
        meta = json.loads(meta_path.read_text())
        page = (DOCS / f"{doc_id}.htm").read_text(encoding="utf-8", errors="replace")
        links = find_pdf_links(page, meta.get("final_url") or row["source_url"])
        if doc_id in PDF_OVERRIDES:
            links = [PDF_OVERRIDES[doc_id]]        
        if not links:
            print(f"NO PDF LINK  {doc_id}")
            continue
        response, archived = download_pdf(links[0])
        if response.status_code != 200:
            print(f"FAILED {response.status_code}  {doc_id}  {links[0]}")
            continue
        (DOCS / f"{doc_id}.pdf").write_bytes(response.content)
        meta.update(landing_page_url=meta.get("final_url"), pdf_url=links[0],
                    pdf_archived_copy=archived)
        meta_path.write_text(json.dumps(meta, indent=2))
        extra = f"  (+{len(links) - 1} other PDF links)" if len(links) > 1 else ""
        print(f"OK  {doc_id}  {len(response.content):,} bytes  {links[0]}{extra}")
        time.sleep(1)