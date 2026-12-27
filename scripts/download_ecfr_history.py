"""Download Reg E and Reg Z as they stood the day before each dead rule took effect.

Two 2024 rules were written into the eCFR on their effective dates but never had legal force:
  CU-25 credit card late fee rule, effective 2024-05-14, vacated by a court on 2025-04-15
  CU-26 overdraft rule, effective 2025-10-01, nullified by Congress (Pub. L. 119-10) on 2025-05-09
The current eCFR text (our corpus) still contains their wording. Comparing it with the text from
the day before each rule took effect shows exactly which sentences the dead rules added.
Files go to data/raw/ecfr_history/ so chunk_regulations.py does not pick them up.
"""
import json
from pathlib import Path
import requests

BASE = "https://www.ecfr.gov/api/versioner/v1"
OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "raw" / "ecfr_history"
DATES = {"2024-05-13": "day before CU-25 late fee rule took effect",
         "2025-09-30": "day before CU-26 overdraft rule took effect"}
PARTS = [1005, 1026]

if __name__ == "__main__":
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for date, why in DATES.items():
        for part in PARTS:
            r = requests.get(f"{BASE}/full/{date}/title-12.xml", params={"part": part}, timeout=120)
            r.raise_for_status()
            path = OUT_DIR / f"title-12_part-{part}_{date}.xml"
            path.write_bytes(r.content)
            (OUT_DIR / f"title-12_part-{part}_{date}.json").write_text(json.dumps(
                {"part": part, "version_date": date, "why": why, "source_url": r.url}, indent=2))
            print(f"part {part} as of {date}: {len(r.content):,} bytes -> {path.name}")
