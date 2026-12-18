import requests
import json
from datetime import datetime, timezone
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "raw" / "ecfr"
PARTS = {1005: "Regulation E", 1026: "Regulation Z"}

BASE = "https://www.ecfr.gov/api/versioner/v1"


def get_title_info(title_number):
    """Ask eCFR for the date info of one CFR title."""
    response = requests.get(f"{BASE}/titles.json", timeout=30)
    response.raise_for_status()  # stop with an error if the request failed
    for title in response.json()["titles"]:
        if title["number"] == title_number:
            return title
    raise ValueError(f"Title {title_number} not found")

def download_part(title_number, part, as_of_date):
    """Download one CFR part as XML for a given date and save it with metadata."""
    url = f"{BASE}/full/{as_of_date}/title-{title_number}.xml"
    response = requests.get(url, params={"part": part}, timeout=120)
    response.raise_for_status()

    stem = f"title-{title_number}_part-{part}_{as_of_date}"
    xml_path = OUT_DIR / f"{stem}.xml"
    xml_path.write_bytes(response.content)

    metadata = {
        "name": PARTS[part],
        "title": title_number,
        "part": part,
        "version_date": as_of_date,
        "source_url": response.url,
        "downloaded_at": datetime.now(timezone.utc).isoformat(),
        "bytes": len(response.content),
    }
    (OUT_DIR / f"{stem}.json").write_text(json.dumps(metadata, indent=2))
    return xml_path, metadata

if __name__ == "__main__":
    info = get_title_info(12)
    as_of = info["up_to_date_as_of"]
    print(f"Title 12 is up to date as of {as_of}")
    for part, name in PARTS.items():
        path, meta = download_part(12, part, as_of)
        print(f"{name}: saved {meta['bytes']:,} bytes to {path.name}")