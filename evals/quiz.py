#!/usr/bin/env python3
"""Knowledge quiz: what does each model know unaided, and what does it believe after reading a skill?
Ground truth is what evals/claims observed by running the pinned packages."""
import argparse, json, random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from run import HERE, REPO, T, WORK, claude, sha, skill_text, stored
Q = json.loads((T / "quiz.json").read_text())
def one(root, model, cond, n):
    out = Path(root) / f"{model}.{cond}.{n}.json"
    s = None if cond == "none" else sha("".join(skill_text(d.name, REPO / "skills") for d in sorted((REPO / "skills").iterdir())))
    if r := stored(out, s): return r
    ans, cost, rng = {}, 0, random.Random(n)
    groups = [Q] if cond == "none" else [[q for q in Q if q["skill"] == s] for s in sorted({q["skill"] for q in Q}) if (REPO / "skills" / s).exists()]
    for qs in groups:
        qs = rng.sample(qs, len(qs)); order = {q["id"]: rng.sample(range(len(q["opts"])), len(q["opts"])) for q in qs}
        body = "\n\n".join(f"[{q['id']}] {q['q']}\n" + "\n".join(f"  {chr(65+i)}. {q['opts'][o]}" for i, o in enumerate(order[q["id"]])) for q in qs)
        pre = "" if cond == "none" else f"<skill name=\"{qs[0]['skill']}\">\n{skill_text(qs[0]['skill'], REPO / 'skills')}\n</skill>\n\n"
        schema = {"type": "object", "properties": {q["id"]: {"type": "string", "enum": [chr(65 + i) for i in range(len(q["opts"]))]} for q in qs}, "required": [q["id"] for q in qs], "additionalProperties": False}
        _, res, _ = claude(pre + "Answer each question about how these packages actually behave. Pick the best option.\n\n" + body, model, WORK, "--tools", "", "--json-schema", json.dumps(schema))
        got = res["structured_output"]; cost += res["total_cost_usd"]
        for q in qs: ans[q["id"]] = order[q["id"]][ord(got[q["id"]]) - 65] == q["a"]
    r = dict(skill_sha=s, model=model, cond=cond, rep=n, correct=ans, cost=cost); out.parent.mkdir(parents=True, exist_ok=True); out.write_text(json.dumps(r, indent=1)); return r
if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--models", nargs="+", default=["claude-opus-5-6", "claude-sonnet-5-6", "claude-opus-5-5", "claude-opus-4-8", "claude-sonnet-4-6"]); p.add_argument("--reps", type=int, default=3); p.add_argument("--out", default=str(HERE / "results/quiz")); a = p.parse_args()
    jobs = [(m, c, n) for m in a.models for c in ("none", "skill") for n in range(a.reps)]
    with ThreadPoolExecutor(8) as ex:
        for f in [ex.submit(one, a.out, *j) for j in jobs]:
            try: r = f.result(); print(r["model"], r["cond"], r["rep"], f"{sum(r['correct'].values())}/{len(r['correct'])}", "wrong:", [k for k, v in r["correct"].items() if not v], f"${r['cost']:.2f}", flush=True)
            except Exception as e: print("ERROR", repr(e)[:300], flush=True)
