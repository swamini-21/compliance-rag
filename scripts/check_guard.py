"""What if the code, not the model, added the warning? Uses saved results, so no API calls.

    python scripts/check_guard.py openai_dev_r1 backup_dev_r1

The guard: if an answer cites a source that is not current and has no WARNING, add one.
"""
import json
import sys

STATUS = {}
for line in open("data/corpus.jsonl", encoding="utf-8"):
    chunk = json.loads(line)
    STATUS[chunk["chunk_id"]] = chunk["status"]

for tag in sys.argv[1:]:
    scores = json.load(open(f"results/scores_{tag}.json", encoding="utf-8"))
    traps = [s for s in scores if s["category"] == "trap"]
    lookups = [s for s in scores if s["category"].startswith("lookup")]

    def guard_fires(s):
        return not s["warned"] and any(STATUS.get(c, "current") != "current" for c in s["cited"])

    print(f"\n{tag}")
    print(f"  traps warned:   model {sum(s['warned'] for s in traps)}/{len(traps)}, "
          f"with guard {sum(s['warned'] or guard_fires(s) for s in traps)}/{len(traps)}")
    print(f"  false warnings: model {sum(s['warned'] for s in lookups)}/{len(lookups)}, "
          f"with guard {sum(s['warned'] or guard_fires(s) for s in lookups)}/{len(lookups)}")
    for s in traps:
        if not s["warned"]:
            print(f"  {s['qid']} no warning | {'guard adds it' if guard_fires(s) else 'guard does not help'}"
                  f" | {s['verdict']} | said IDK: {s['idk']} | cited: "
                  + (", ".join(f"{c} ({STATUS.get(c, 'unknown')})" for c in s["cited"]) or "nothing"))
    for s in lookups:
        if guard_fires(s):
            print(f"  {s['qid']} lookup would get a new warning | {s['verdict']}")
    for s in scores:
        if s["category"] == "no_answer" and not s["idk"]:
            print(f"  {s['qid']} should have said I don't know")
