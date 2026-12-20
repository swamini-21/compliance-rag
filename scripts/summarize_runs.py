import json
from collections import defaultdict

runs = defaultdict(list)
for line in open("results/summary.jsonl"):
    s = json.loads(line)
    runs[(s["name"], s["split"])].append(s)

def stat(vals, total):
    pct = [100 * v / total for v in vals]
    return f"{sum(pct)/len(pct):5.1f}% ({min(pct):.0f}-{max(pct):.0f})"

for (name, split), rs in sorted(runs.items()):
    r0 = rs[0]
    print(f"\n{name} / {split}  ({len(rs)} runs)")
    print("  correct         ", stat([r["correct"] for r in rs], r0["answerable"]))
    print("  correct+partial ", stat([r["correct"] + r["partial"] for r in rs], r0["answerable"]))
    print("  traps warned    ", stat([r["traps_warned"] for r in rs], r0["traps"]))
    print("  false warnings  ", stat([r["false_warnings"] for r in rs], r0["lookups"]))
    print("  abstained (no_answer)", stat([r["abstained"] for r in rs], r0["no_answer"]))
    print("  false abstain   ", stat([r["false_abstain"] for r in rs], r0["answerable"]))