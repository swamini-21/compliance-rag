import html
import re
import csv
from pathlib import Path
from datetime import datetime

RAW = (Path(__file__).resolve().parent.parent
       / "data" / "raw" / "cfpb" / "withdrawal_notice_2025-08286.htm")
GROUPS = ["Policy Statements", "Interpretive Rules", "Advisory Opinions", "Other Guidance"]
EXPECTED = {"Policy Statements": 8, "Interpretive Rules": 7,
            "Advisory Opinions": 13, "Other Guidance": 39}

ENTRY_START = re.compile(r"^\s+(\d+)\.\s+(.*)")   # "    3. Title..."
PAGE_MARKER = re.compile(r"^\[\[Page \d+\]\]$")   # "[[Page 20086]]"
ENDS_WITH_URL = re.compile(r"https?://\S+\.$")    # "...file.pdf."
FR_CITE = re.compile(r"(\d+)\s+FR\s+(\d+)")                 # "90 FR 1970"
DATE = re.compile(r"\(([A-Z][a-z]+\.? \d{1,2}, \d{4})\)")  # "(Jan. 10, 2025)"
URL = re.compile(r"https?://\S+")
TITLE_END = re.compile(r",\s+\d+\s+FR\s+\d+|\s+\([A-Z][a-z]+\.? \d{1,2}, \d{4}\)|,\s+https?://")

OUT_CSV = RAW.parent / "cfpb_guidance.csv"
PREFIX = {"Policy Statements": "PS", "Interpretive Rules": "IR",
          "Advisory Opinions": "AO", "Other Guidance": "OG"}
OVERRIDES = {
    "OG-37": {
        "source_url": "https://www.consumerfinance.gov/compliance/supervisory-guidance/bulletin-lending-discrimination/",
        "issued_date": "2012-04-18",
        "notes": "No link in notice. URL found manually on consumerfinance.gov. "
                 "Date from NCLC listing; confirm against document text.",
    },
    "IR-03": {
        "superseded_by": "FR Doc. 2025-19671 (Oct. 28, 2025)",
        "notes": "Oct 2025 interpretive rule confirms the withdrawal and replaces "
                 "this rule with a broader reading of FCRA preemption.",
    },
    "OG-02": {
        "fr_citation": "89 FR 80075",
        "notes": "Notice prints '89 FR 8007', which looks like a typo. Corrected to "
                 "89 FR 80075 (FR Doc. 2024-22551), matched by title and date.",
    },
        "OG-39": {
        "source_url": "https://consumerfinance.gov/compliance/supervisory-guidance/bulletin-interstate-land-sales-full-disclosure-act",
        "issued_date": "2011-07-21",
        "notes": "Notice link 404 and not archived. Alternate CFPB URL found manually. "
                 "Date from NCLC listing.",
    },
}


def clean_lines(raw_html):
    """Turn HTML entities back into characters and strip tags."""
    text = html.unescape(raw_html)          # &#39; -> '
    text = re.sub(r"<[^>]+>", "", text)     # remove <a ...> and </a>, keep the link text
    return [line.rstrip() for line in text.splitlines()]


def is_complete(entry_text):
    """An entry is finished when it ends with ')." or a URL plus '.'."""
    return entry_text.endswith(").") or bool(ENDS_WITH_URL.search(entry_text))


def split_entries(lines):
    entries, group, current = [], None, None
    for line in lines:
        stripped = line.strip()
        if group is not None and stripped.startswith("[FR Doc"):  # end, but only after the list started        # end of the notice body
            break
        if stripped in GROUPS:                      # a group heading
            group, current = stripped, None
            continue
        if group is None or stripped == "" or PAGE_MARKER.match(stripped):
            continue
        match = ENTRY_START.match(line)
        if match:                                   # a new numbered entry
            current = {"group": group, "number": int(match.group(1)),
                       "text": match.group(2).strip()}
            entries.append(current)
        elif current is not None and not is_complete(current["text"]):
            current["text"] += " " + stripped       # a wrapped continuation line
    return entries

def parse_date(text):
    """'Jan. 10, 2025' or 'June 22, 2012' -> '2025-01-10'. Returns '' if it can't."""
    text = text.replace("Sept.", "Sep.")
    for fmt in ("%b. %d, %Y", "%B %d, %Y"):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            pass
    return ""


def to_row(entry):
    text = entry["text"]
    cite = FR_CITE.search(text)
    dates = DATE.findall(text)
    urls = URL.findall(text)
    return {
        "doc_id": f"{PREFIX[entry['group']]}-{entry['number']:02d}",
        "group": entry["group"],
        "title": TITLE_END.split(text, maxsplit=1)[0].strip().rstrip(",."),
        "fr_citation": f"{cite.group(1)} FR {cite.group(2)}" if cite else "",
        "issued_date": parse_date(dates[-1]) if dates else "",
        "source_url": urls[-1].rstrip(".,") if urls else "",
        "status": "withdrawn",
        "status_date": "2025-05-12",
        "status_source": "90 FR 20084 (FR Doc. 2025-08286)",
        "superseded_by": "",
        "notes": "",
        "raw_text": text,
    }

if __name__ == "__main__":
    lines = clean_lines(RAW.read_text(encoding="utf-8"))
    entries = split_entries(lines)
    for group in GROUPS:
        found = [e for e in entries if e["group"] == group]
        status = "OK" if len(found) == EXPECTED[group] else "MISMATCH"
        print(f"{group}: {len(found)} (expected {EXPECTED[group]}) {status}")
        if found:
            print("   first:", found[0]["text"][:100])
            print("   last: ", found[-1]["text"][:100])
    print("Total:", len(entries))
    rows = [to_row(e) for e in entries]
    for r in rows:
        r.update(OVERRIDES.get(r["doc_id"], {}))
    with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nWrote {len(rows)} rows to {OUT_CSV.name}")
    print("With FR citation:", sum(1 for r in rows if r["fr_citation"]))
    print("With URL only:   ", sum(1 for r in rows if r["source_url"] and not r["fr_citation"]))
    for r in rows:
        if not r["issued_date"] or not (r["fr_citation"] or r["source_url"]):
            print("CHECK:", r["doc_id"], "| date:", r["issued_date"] or "-", "|", r["title"][:70])