#!/usr/bin/env python3
"""Do the skill descriptions fire on realistic requests, and stay quiet on near misses?"""
import argparse, json, shutil, uuid
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from run import HERE, REPO, T, WORK, claude, sha, skill_text, stored
MINE = {p.name for p in (REPO / "skills").iterdir()}
P = [q for q in json.loads((T / "triggers.json").read_text()) if set(q["want"]) <= MINE]   # skips retired skills
SHA = sha("".join(skill_text(s, REPO / "skills") for s in sorted(MINE)))
def one(root, m, q, n):
    out = Path(root) / f"{m}.{q['id']}.{n}.json"
    if r := stored(out, SHA): return r
    ws = WORK.parent / f"iso-{uuid.uuid4().hex}/home/project"; shutil.copytree(REPO / "skills", ws / ".claude/skills")
    try: ev, res, _ = claude(q["p"], m, ws, "--tools", "Skill", "--allowedTools", "Skill")
    finally: shutil.rmtree(ws.parents[1])
    got = [c["input"].get("skill") for e in ev if e.get("type") == "assistant" for c in e["message"]["content"] if c.get("type") == "tool_use" and c["name"] == "Skill"]
    got = [g for g in got if g in MINE]; r = dict(skill_sha=SHA, model=m, id=q["id"], rep=n, want=q["want"], got=got, ok=(set(q["want"]) <= set(got)) if q["want"] else not got, cost=res["total_cost_usd"])
    out.parent.mkdir(parents=True, exist_ok=True); out.write_text(json.dumps(r)); return r
if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--models", nargs="+", default=["claude-opus-5-6", "claude-sonnet-5-6", "claude-opus-5-5"]); a.add_argument("--reps", type=int, default=2); a.add_argument("--out", default=str(HERE / "results/trigger")); a = a.parse_args()
    def safe(j):
        try: return one(a.out, *j)
        except Exception as e: return {"err": repr(e)[:200]}
    with ThreadPoolExecutor(6) as ex:
        for r in ex.map(safe, [(m, q, n) for m in a.models for q in P for n in range(a.reps)]): print(r if "err" in r else f"{r['model']} {r['id']} want={r['want']} got={r['got']} {'ok' if r['ok'] else 'MISS'}", flush=True)
