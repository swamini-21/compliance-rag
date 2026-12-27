"""Find sentences in Reg E / Reg Z that were added by rules that never had legal force.

For each dead rule we compare three texts:
  1. the current eCFR chunks (data/chunks/REG-*.jsonl, what the app retrieves)
  2. the same regulation the day before the rule took effect (data/raw/ecfr_history/)
  3. the rule's own amendment text (the "List of Subjects" part of the rule document)
A sentence is dead if it is NOT in the old regulation and IS in the rule's amendment text.
If a dead sentence is a changed version of an old sentence (for example $41 became $43), the old
sentence is kept as "replaces": it is the wording from before the rule, which is what stayed in effect.
If the only change is filler words ("of this section"), the sentence is not marked at all.
A chunk is fully dead if almost all of its words are dead (for example § 1026.62), otherwise partly dead.

Writes data/passage_status.json (used by build_corpus.py) and data/passage_status_review.csv
(one row per affected chunk, for a person to check).
"""
import csv
import difflib
import html
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HISTORY = ROOT / "data" / "raw" / "ecfr_history"
DOCS = ROOT / "data" / "raw" / "cfpb" / "docs"
RULES = [
    {"rule": "CU-25", "before": "2024-05-13", "status": "vacated", "status_date": "2025-04-15",
     "status_source": "Order and final judgment, U.S. District Court N.D. Texas",
     "title": "2024 credit card late fee rule"},
    {"rule": "CU-26", "before": "2025-09-30", "status": "nullified", "status_date": "2025-05-09",
     "status_source": "Congressional Review Act disapproval, S.J.Res. 18, Pub. L. 119-10",
     "title": "2024 overdraft lending rule"},
]
FULLY_DEAD = 0.9      # share of a chunk's words that must be dead to call the whole chunk dead
RULE_MATCH = 0.8      # share of a sentence's word 6-grams that must appear in the rule text
MIN_WORDS = 4         # ignore tiny pieces such as "(ii)"
SAME_SENTENCE = 0.75  # word similarity above which a dead sentence counts as a changed old sentence
FILLER = {"of", "this", "section", "the", "a", "an", "paragraph", "part", "and", "or", "to", "in", "as",
          "that", "is", "by", "for", "with", "under", "pursuant"}


def words(text):
    text = text.replace("Sec. ", "§ ").replace("``", '"').replace("''", '"')
    text = re.sub(r"\[\[Page \d+\]\]", " ", text)
    return re.findall(r"[a-z0-9$%]+", text.lower())


def grams(w, n=6):
    return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)}


def sentences(text):
    for line in text.split("\n"):
        yield from (s for s in re.split(r"(?<=[.;])\s+(?=[\"(A-Z0-9])", line) if s.strip())


def old_text(part, date):
    root = ET.parse(HISTORY / f"title-12_part-{part}_{date}.xml").getroot()
    return " " + " ".join(words(" ".join(root.itertext()))) + " "


def old_sentences(date):
    """Every sentence of the old Reg E and Reg Z, with a 4-word index to find near matches fast."""
    sents, index = [], {}
    for part in (1005, 1026):
        root = ET.parse(HISTORY / f"title-12_part-{part}_{date}.xml").getroot()
        for el in root.iter():
            if el.tag in ("P", "FP"):
                for s in sentences(re.sub(r"\s+", " ", "".join(el.itertext())).strip()):
                    w = words(s)
                    if len(w) >= MIN_WORDS:
                        for g in grams(w, 4):
                            index.setdefault(g, set()).add(len(sents))
                        sents.append((s.strip(), w))
    return sents, index


def closest_old(w, sents, index):
    """The old sentence this dead sentence was rewritten from, and whether only filler words changed."""
    votes = {}
    for g in grams(w, 4):
        for i in index.get(g, ()):
            votes[i] = votes.get(i, 0) + 1
    if not votes:
        return None, False
    old, old_w = sents[max(votes, key=votes.get)]
    sm = difflib.SequenceMatcher(None, old_w, w)
    if sm.ratio() < SAME_SENTENCE:
        return None, False                                   # a new sentence, nothing it replaces
    changed = [t for op, a1, a2, b1, b2 in sm.get_opcodes() if op != "equal" for t in old_w[a1:a2] + w[b1:b2]]
    return old, all(t in FILLER for t in changed)


def rule_text(doc_id):
    raw = (DOCS / f"{doc_id}.htm").read_text(encoding="utf-8", errors="ignore")
    text = html.unescape(re.sub(r"<[^>]+>", " ", raw))
    amend = text[text.find("List of Subjects"):]           # the amendment instructions and new text
    w = words(amend)
    return " " + " ".join(w) + " ", grams(w)


def from_rule(w, rule_str, rule_grams):
    g = grams(w)
    if not g:
        return " " + " ".join(w) + " " in rule_str
    return len(g & rule_grams) / len(g) >= RULE_MATCH


if __name__ == "__main__":
    chunks = []
    for part in (1005, 1026):
        with open(ROOT / "data" / "chunks" / f"REG-{part}.jsonl", encoding="utf-8") as f:
            chunks += [dict(json.loads(l), part=part) for l in f]

    result = {}
    skipped_filler = 0
    for rule in RULES:
        rule_str, rule_grams = rule_text(rule["rule"])
        old = {part: old_text(part, rule["before"]) for part in (1005, 1026)}
        sents, index = old_sentences(rule["before"])
        for c in chunks:
            total = len(words(c["text"]))
            dead, replaces, dead_words = [], [], 0
            for s in sentences(c["text"]):
                w = words(s)
                if len(w) < MIN_WORDS and not any("$" in t or "%" in t for t in w):
                    continue                                 # keep short amounts such as "(A) $32;"
                if " " + " ".join(w) + " " in old[c["part"]]:
                    continue                                 # sentence existed before the rule
                if from_rule(w, rule_str, rule_grams):
                    before, filler_only = closest_old(w, sents, index)
                    if filler_only:
                        skipped_filler += 1
                        continue                             # same meaning as before the rule
                    dead.append(s.strip())
                    replaces.append(before)
                    dead_words += len(w)
            if not dead:
                continue
            share = dead_words / total if total else 0
            entry = result.setdefault(c["chunk_id"], {"citation": c["citation"], "heading": c["heading"], "rules": []})
            entry["rules"].append({k: rule[k] for k in ("rule", "status", "status_date", "status_source", "title")}
                                  | {"share": round(share, 2), "fully": share >= FULLY_DEAD, "sentences": dead,
                                     "replaces": replaces})

    (ROOT / "data" / "passage_status.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    with open(ROOT / "data" / "passage_status_review.csv", "w", newline="", encoding="utf-8-sig") as f:
        out = csv.writer(f)
        out.writerow(["chunk_id", "citation", "heading", "rule", "status", "share_dead", "fully_dead",
                      "dead_sentence", "wording_before_the_rule"])
        for cid, e in result.items():
            for r in e["rules"]:
                for dead, before in zip(r["sentences"], r["replaces"]):
                    out.writerow([cid, e["citation"], e["heading"][-80:], r["rule"], r["status"], r["share"],
                                  r["fully"], dead, before or "(new text, nothing replaced)"])

    for rule in RULES:
        hits = [(cid, r) for cid, e in result.items() for r in e["rules"] if r["rule"] == rule["rule"]]
        n = sum(len(r["sentences"]) for _, r in hits)
        n_rep = sum(b is not None for _, r in hits for b in r["replaces"])
        print(f"{rule['rule']} ({rule['title']}, {rule['status']}): {len(hits)} chunks affected, "
              f"{sum(r['fully'] for _, r in hits)} fully dead, {n} dead sentences "
              f"({n_rep} replace an older sentence, {n - n_rep} are new text)")
    print(f"Not marked because only filler words changed: {skipped_filler}")
    print("Wrote data/passage_status.json and data/passage_status_review.csv")
