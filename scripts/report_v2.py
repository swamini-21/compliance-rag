"""Version 2 report: one place for every metric, computed from saved answer and score files.

Usage:  python scripts/report_v2.py v2 test
Reads results/answers_{name}_{split}_r*.jsonl and results/scores_{name}_{split}_r*.json (all runs),
prints the tables and saves results/report_{name}_{split}.json.
Statuses come from the current data/corpus.jsonl (with the passage-level fix).
"""
import csv
import glob
import json
import statistics
import sys
from collections import defaultdict

name = sys.argv[1] if len(sys.argv) > 1 else "v2"
split_name = sys.argv[2] if len(sys.argv) > 2 else "test"

with open("data/eval/questions.csv", encoding="utf-8-sig") as f:
    qs = {r["qid"]: r for r in csv.DictReader(f)}
chunks = {}
for line in open("data/corpus.jsonl", encoding="utf-8"):
    c = json.loads(line)
    chunks[c["chunk_id"]] = c

runs = []
for path in sorted(glob.glob(f"results/answers_{name}_{split_name}_r*.jsonl")):
    run = path.rsplit("_r", 1)[1].split(".")[0]
    answers = {a["qid"]: a for a in map(json.loads, open(path, encoding="utf-8"))}
    scores = {s["qid"]: s for s in json.load(open(f"results/scores_{name}_{split_name}_r{run}.json"))}
    runs.append((run, answers, scores))
if not runs:
    sys.exit(f"No results/answers_{name}_{split_name}_r*.jsonl files found.")

doc_of = lambda cid: cid.rsplit("-", 1)[0]
expected = lambda qid: [] if qs[qid]["expected_chunk_ids"] == "NONE" else qs[qid]["expected_chunk_ids"].split(";")
report = {"name": name, "split": split_name, "runs": len(runs)}


def pct(n, d):
    return f"{n}/{d}" if d else "-"


def over_runs(label, fn):
    """fn(answers, scores) -> (numerator, denominator). Prints mean and range over runs."""
    vals = [fn(a, s) for _, a, s in runs]
    nums, dens = [n for n, _ in vals], [d for _, d in vals]
    report[label] = {"per_run": nums, "of": dens}
    if len(set(dens)) > 1:      # the group itself changes between runs (e.g. answers that cite X)
        n, d = sum(nums), sum(dens)
        print(f"  {label:44} {n:>7} of {d:<3} ({100 * n / d:.1f}%, all runs together)")
        return
    d = dens[0]
    rng = f"{min(nums)}-{max(nums)}" if min(nums) != max(nums) else f"{nums[0]}"
    share = f"{100 * statistics.mean(nums) / d:.1f}%" if d else "-"
    print(f"  {label:44} {rng:>7} of {d:<3} ({share})")


# 1. Answer quality ----------------------------------------------------------------------------
print(f"\n=== {name} / {split_name}: {len(runs)} runs ===")
print("\n1. Answer quality (answerable questions, Sonnet 5.5 judge + rules)")
ans_q = [q for q in runs[0][2] if runs[0][2][q]["category"] != "no_answer"]
over_runs("correct", lambda a, s: (sum(s[q]["verdict"] == "correct" for q in ans_q), len(ans_q)))
over_runs("correct + partial", lambda a, s: (sum(s[q]["verdict"] in ("correct", "partial") for q in ans_q), len(ans_q)))

# 2. Retrieval ---------------------------------------------------------------------------------
print("\n2. Retrieval (top 5 passages given to the model; same in every run)")
print(f"  {'category':16} {'exact passage@1':>15} {'exact passage@5':>15} {'right doc@5':>11} {'recall@5':>8} {'MRR@5':>6}")
by_cat = defaultdict(list)
for qid, a in runs[0][1].items():
    exp = expected(qid)
    if not exp:
        continue
    got = a["retrieved"]
    rank = next((i + 1 for i, c in enumerate(got) if c in exp), None)
    by_cat[a["category"]].append({
        "hit1": rank == 1, "hit5": rank is not None,
        "doc5": any(doc_of(c) in {doc_of(e) for e in exp} for c in got),
        "recall5": len(set(exp) & set(got)) / len(exp), "rr": 1 / rank if rank else 0})
report["retrieval"] = {}
for cat, rs in sorted(by_cat.items()) + [("ALL", [r for v in by_cat.values() for r in v])]:
    n = len(rs)
    row = {"n": n, "hit1": sum(r["hit1"] for r in rs), "hit5": sum(r["hit5"] for r in rs),
           "doc5": sum(r["doc5"] for r in rs), "recall5": round(sum(r["recall5"] for r in rs) / n, 2),
           "mrr5": round(sum(r["rr"] for r in rs) / n, 3)}
    report["retrieval"][cat] = row
    print(f"  {cat:16} {pct(row['hit1'], n):>15} {pct(row['hit5'], n):>15} {pct(row['doc5'], n):>11} "
          f"{row['recall5']:>8.2f} {row['mrr5']:>6.3f}")

# 3. Out-of-date sources -----------------------------------------------------------------------
print("\n3. Out-of-date sources")
def trap_status(qid):
    sts = {chunks[c]["status"] for c in expected(qid) if c in chunks}
    if any(chunks[c].get("not_in_effect") for c in expected(qid) if c in chunks):
        sts.add("partly not in effect")
    sts.discard("current")
    return "/".join(sorted(sts)) or "current (check label)"
traps = [q for q in runs[0][2] if runs[0][2][q]["category"] == "trap"]
by_status = defaultdict(list)
for q in traps:
    by_status[trap_status(q)].append(q)
for st, qids in sorted(by_status.items()):
    over_runs(f"traps warned: {st}", lambda a, s, qids=qids: (sum(s[q]["warned"] for q in qids), len(qids)))
not_trap = [q for q in runs[0][2] if runs[0][2][q]["category"] != "trap"]
over_runs("false warnings (lookups + no-answer)", lambda a, s: (sum(s[q]["warned"] for q in not_trap), len(not_trap)))

def cites(a, s, test):
    return [q for q in s if any(test(chunks[c]) for c in s[q]["cited"] if c in chunks)]
noncurrent = lambda c: c["status"] != "current"
partly = lambda c: bool(c.get("not_in_effect"))
over_runs("answers citing a non-current source: warned",
          lambda a, s: (sum(s[q]["warned"] for q in cites(a, s, noncurrent)), len(cites(a, s, noncurrent))))
over_runs("answers citing a partly-dead passage: warned",
          lambda a, s: (sum(s[q]["warned"] for q in cites(a, s, partly)), len(cites(a, s, partly))))
print("  (the second line is informational: citing a partly-dead passage only needs a warning"
      " if the answer used its dead sentences)")

# 4/5. Abstention and citations ----------------------------------------------------------------
print("\n5. Abstention and citations")
no_ans = [q for q in runs[0][2] if runs[0][2][q]["category"] == "no_answer"]
over_runs("false 'I don't know' on answerable", lambda a, s: (sum(s[q]["idk"] for q in ans_q), len(ans_q)))
over_runs("missed 'I don't know' on unanswerable", lambda a, s: (sum(not s[q]["idk"] for q in no_ans), len(no_ans)))
def answered(s):
    return [q for q in s if not s[q]["idk"]]
over_runs("citations point to retrieved passages",
          lambda a, s: (sum(bool(s[q]["citations_valid"] and s[q]["cited"]) for q in answered(s)), len(answered(s))))
def exp_answered(s):
    return [q for q in answered(s) if expected(q)]
over_runs("answer cites an expected passage",
          lambda a, s: (sum(bool(set(s[q]["cited"]) & set(expected(q))) for q in exp_answered(s)), len(exp_answered(s))))
over_runs("answer cites the expected document",
          lambda a, s: (sum(bool({doc_of(c) for c in s[q]["cited"]} & {doc_of(e) for e in expected(q)})
                            for q in exp_answered(s)), len(exp_answered(s))))
def cited_precision(a, s):
    cited = [(q, c) for q in exp_answered(s) for c in s[q]["cited"]]
    return sum(doc_of(c) in {doc_of(e) for e in expected(q)} for q, c in cited), len(cited)
over_runs("cited passages from an expected document", cited_precision)

# 6. Latency and cost --------------------------------------------------------------------------
print("\n6. Latency and cost (all answers in all runs)")
allans = [a for _, ans, _ in runs for a in ans.values()]
if "total_s" in allans[0]:
    def p(vals, q):
        vals = sorted(vals)
        return vals[min(len(vals) - 1, round(q * (len(vals) - 1)))]
    lat = {}
    for key in ("retrieval_s", "generation_s", "total_s"):
        v = [a[key] for a in allans]
        lat[key] = {"p50": p(v, 0.5), "p95": p(v, 0.95)}
        print(f"  {key:14} p50 {lat[key]['p50']:.2f}s   p95 {lat[key]['p95']:.2f}s")
    cost = [a["cost_usd"] for a in allans]
    per_run = [sum(a["cost_usd"] for a in ans.values()) for _, ans, _ in runs]
    toks_in = statistics.mean(a["input_tokens"] for a in allans)
    toks_out = statistics.mean(a["output_tokens"] for a in allans)
    print(f"  tokens per answer: {toks_in:.0f} in, {toks_out:.0f} out")
    print(f"  answer cost: ${statistics.mean(cost):.5f} per answer, ${statistics.mean(per_run):.4f} per run of {len(runs[0][1])}")
    print("  (answer generation only; the Sonnet judge used for scoring is not included)")
    report["latency"] = lat
    report["cost"] = {"per_answer": statistics.mean(cost), "per_run": statistics.mean(per_run),
                      "tokens_in": toks_in, "tokens_out": toks_out}
else:
    print("  not recorded in these runs (run_answers.py saves it from version 2 on)")

json.dump(report, open(f"results/report_{name}_{split_name}.json", "w"), indent=2)
print(f"\nSaved results/report_{name}_{split_name}.json")
