import csv, json, re, sys
from collections import Counter
from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()
JUDGE = "claude-sonnet-5-5"
IDK = "I don't know based on the provided documents."
ID_RE = re.compile(r"\b[A-Z]{2,3}-\d{2,4}-\d{4}\b")
client = Anthropic()

name = sys.argv[1] if len(sys.argv) > 1 else "baseline"
with open("data/eval/questions.csv", encoding="utf-8-sig") as f:
    qs = {r["qid"]: r for r in csv.DictReader(f)}
answers = [json.loads(l) for l in open(f"results/answers_{name}_dev.jsonl", encoding="utf-8")]

PROMPT = """You are grading a banking compliance assistant's answer against a verified reference answer.
Question: {q}
Reference answer: {ref}
Assistant answer: {ans}

Judge only agreement on the key facts: numbers, deadlines, conditions, and the document's status
(withdrawn, vacated, nullified, superseded) if the reference mentions it. Ignore style and extra correct detail.
Reply with one line starting with VERDICT: correct, VERDICT: partial, or VERDICT: incorrect,
followed by one short sentence explaining why."""

def judge(q, ref, ans):
    resp = client.messages.create(
        model=JUDGE, max_tokens=1024, output_config={"effort": "low"},
        messages=[{"role": "user", "content": PROMPT.format(q=q, ref=ref, ans=ans)}])
    text = "".join(b.text for b in resp.content if b.type == "text").strip()
    m = re.search(r"VERDICT:\s*(correct|partial|incorrect)", text, re.I)
    return (m.group(1).lower() if m else "unparsed"), text

scores = []
for a in answers:
    ref, cat, ans = qs[a["qid"]], a["category"], a["answer"]
    s = {"qid": a["qid"], "category": cat,
         "idk": ans.startswith(IDK),
         "warned": ans.lstrip("* ").upper().startswith("WARNING"),
         "cited": sorted(set(ID_RE.findall(ans)))}
    s["citations_valid"] = all(c in a["retrieved"] for c in s["cited"])
    if cat == "no_answer":
        s["verdict"] = "correct" if s["idk"] else "incorrect"
        s["reason"] = "rule: should abstain"
    elif s["idk"]:
        s["verdict"], s["reason"] = "incorrect", "rule: abstained on answerable question"
    else:
        s["verdict"], s["reason"] = judge(ref["question"], ref["expected_answer"], ans)
    scores.append(s)
    print(s["qid"], cat, s["verdict"], "|", s["reason"][:100].replace("\n", " "))

def show(label, items, ok):
    print(f"{label}: {sum(1 for s in items if ok(s))}/{len(items)}")

print("\n=== Summary (dev) ===")
answerable = [s for s in scores if s["category"] != "no_answer"]
print("verdicts (answerable):", dict(Counter(s["verdict"] for s in answerable)))
for cat in sorted({s["category"] for s in scores}):
    show(f"  {cat} correct", [s for s in scores if s["category"] == cat], lambda s: s["verdict"] == "correct")
show("traps warned", [s for s in scores if s["category"] == "trap"], lambda s: s["warned"])
show("lookups with false warning", [s for s in scores if s["category"].startswith("lookup")], lambda s: s["warned"])
show("no_answer abstained", [s for s in scores if s["category"] == "no_answer"], lambda s: s["idk"])
show("false abstain (answerable)", answerable, lambda s: s["idk"])
show("citations valid (non-IDK)", [s for s in scores if not s["idk"]], lambda s: s["citations_valid"] and s["cited"])

json.dump(scores, open(f"results/scores_{name}_dev.json", "w"), indent=2)