import requests
from pathlib import Path

NOTICE_URL = "https://www.govinfo.gov/content/pkg/FR-2025-05-12/html/2025-08286.htm"
OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "raw" / "cfpb"

if __name__ == "__main__":
    response = requests.get(NOTICE_URL, timeout=60)
    response.raise_for_status()
    out_path = OUT_DIR / "withdrawal_notice_2025-08286.htm"
    out_path.write_bytes(response.content)
    print(f"Saved {len(response.content):,} bytes to {out_path.name}")