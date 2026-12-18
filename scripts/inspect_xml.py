import sys
from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET

path = Path(sys.argv[1])
root = ET.parse(path).getroot()

tags = Counter(el.tag for el in root.iter())
print("Most common tags:", tags.most_common(15))

print("\nDIV elements with a TYPE attribute (first 12):")
shown = 0
for el in root.iter():
    if el.tag.startswith("DIV") and "TYPE" in el.attrib:
        head = el.find("HEAD")
        head_text = (head.text or "").strip() if head is not None else ""
        print(f"  {el.tag}  TYPE={el.attrib['TYPE']}  N={el.attrib.get('N')}  | {head_text[:70]}")
        shown += 1
        if shown == 12:
            break

types = Counter(el.attrib["TYPE"] for el in root.iter() if "TYPE" in el.attrib)
print("\nCount by TYPE:", dict(types))

print("\nAppendices:")
for div in root.iter("DIV9"):
    head = (div.findtext("HEAD") or "").strip()
    print(f"  {head[:80]}  | paragraphs: {len(div.findall('.//P'))}")

supplements = [d for d in root.iter("DIV9") if "Supplement I" in (d.findtext("HEAD") or "")]
if supplements:
    print("\nFirst 15 headings inside Supplement I:")
    shown = 0
    for el in supplements[0].iter():
        if el.tag in ("HD1", "HD2", "HD3"):
            print(f"  {el.tag}: {''.join(el.itertext()).strip()[:80]}")
            shown += 1
            if shown == 15:
                break