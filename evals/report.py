#!/usr/bin/env python3
"""Aggregate everything under results/ into results/summary.json and print the tables."""
import json, statistics as st
from collections import Counter, defaultdict
from pathlib import Path
R = Path(__file__).resolve().parent / "results"
M = ["claude-opus-5-6", "claude-sonnet-5-6", "claude-opus-5-5", "claude-opus-4-8", "claude-sonnet-4-6"]
runs = [json.loads(p.read_text()) for p in R.glob("runs/*/*/*/*/*.json")]
mean = lambda x: st.mean(x) if x else None
def cell(rs):
    if not rs: return None
    h = [r["house"] for r in rs if r.get("house") is not None]
    return dict(n=len(rs), score=round(mean([r["score"] for r in rs]), 4), perfect=sum(r["score"] == 1 for r in rs), house=round(mean(h), 3) if h else None, cost=round(mean([r["cost"] for r in rs]), 4),
                secs=round(mean([r["secs"] for r in rs]), 1), turns=round(mean([r["turns"] for r in rs]), 1), fails=dict(Counter(k for r in rs for k, v in r["checks"].items() if not v)))
out = {"runs": {}, "by_model": {}}
for mode in ("closed", "open"):
    for t in sorted({r["task"] for r in runs if r["mode"] == mode}):
        for m in M:
            for c in ("none", "skill", "revised"):
                x = cell([r for r in runs if (r["mode"], r["task"], r["model"], r["cond"]) == (mode, t, m, c)])
                if x: out["runs"].setdefault(mode, {}).setdefault(t, {}).setdefault(m, {})[c] = x
    for m in M:
        for c in ("none", "skill"):
            x = cell([r for r in runs if r["mode"] == mode and r["model"] == m and r["cond"] == c and not r["task"].startswith("pe-")])
            if x: x.pop("fails"); out["by_model"].setdefault(mode, {}).setdefault(m, {})[c] = x
q = [json.loads(p.read_text()) for p in R.glob("quiz/*.json")]; Q = json.loads((R.parent / "tasks/quiz.json").read_text()); wrong = {x["id"] for x in Q if x.get("skill_wrong")}
out["quiz"] = {m: {c: {"n": len(x), "right_where_skill_right": round(mean([mean([v for k, v in r["correct"].items() if k not in wrong]) for r in x]), 3), "right_where_skill_wrong": round(mean([mean([v for k, v in r["correct"].items() if k in wrong]) for r in x]), 3)} for c in ("none", "skill") if (x := [r for r in q if r["model"] == m and r["cond"] == c])} for m in M}
sk = {x["id"]: x["skill"] for x in Q}
out["quiz_by_skill"] = {s: {m: {c: round(mean([v for r in q if r["model"] == m and r["cond"] == c for k, v in r["correct"].items() if sk[k] == s and k not in wrong]) or 0, 3) for c in ("none", "skill")} for m in M} for s in sorted(set(sk.values()))}
tr = [json.loads(p.read_text()) for p in R.glob("trigger/*.json")]
out["trigger"] = {m: {"should_fire": f"{sum(r['ok'] for r in tr if r['model']==m and r['want'])}/{sum(1 for r in tr if r['model']==m and r['want'])}", "should_not": f"{sum(r['ok'] for r in tr if r['model']==m and not r['want'])}/{sum(1 for r in tr if r['model']==m and not r['want'])}"} for m in M if any(r["model"] == m for r in tr)}
out["claims"] = {p.stem: {"n": len(x := json.loads(p.read_text())), "fail": [f"{r['skill']}: {r['claim']} | {r['detail']}" for r in x if r["status"] != "PASS"]} for p in sorted(R.glob("claims/*.json"))}
out["open_skill_loaded"] = {m: f"{sum(r['skill'] in r['skills_loaded'] for r in rs)}/{len(rs)}" for m in M if (rs := [r for r in runs if r["mode"] == "open" and r["cond"] == "skill" and r["model"] == m])}
out["integrity"] = {"peeked": sum(r.get("peeked", False) for r in runs), "grader_errors": sum("grader_ran" in r["checks"] for r in runs), "fallback_models": sorted({x for r in runs for x in r["models_used"]}), "n_runs": len(runs), "cost_total": round(sum(r["cost"] + r.get("judge_cost", 0) for r in runs) + sum(r["cost"] for r in q) + sum(r["cost"] for r in tr), 2)}
out["mixed_models"] = {f"{r['task']} {r['model']} {r['cond']} #{r['rep']}": r["models_used"] for r in runs if r["models_used"] != [r["model"]]}   # subagents on other models: not a clean comparison
fin = [json.loads(p.read_text()) for p in R.glob("final/*/*/*/*/*.json")]
out["final"] = {t: {m: cell([r for r in fin if r["task"] == t and r["model"] == m]) for m in M[:2]} for t in sorted({r["task"] for r in fin})}
ft = [json.loads(p.read_text()) for p in R.glob("final-trigger/*.json")]
out["final_trigger"] = f"{sum(r['ok'] for r in ft)}/{len(ft)}"
H = ("house_result_under_4k", "house_panel_told_of_error", "house_when_and_when_not")
out["house_open"] = {k: {h[6:]: f"{sum(r['checks'][h] for r in rs)}/{len(rs)}" for h in H} for k, rs in {"none": [r for r in runs if r["mode"] == "open" and r["task"] == "tool-design" and r["cond"] == "none" and r["model"] in M[:2]], "skill": [r for r in runs if r["mode"] == "open" and r["task"] == "tool-design" and r["cond"] == "skill" and r["model"] in M[:2]], "final": [r for r in fin if r["task"] == "tool-design"]}.items()}
(R / "summary.json").write_text(json.dumps(out, indent=1))
f = lambda x: "-" if not x else f"{x['score']*100:5.1f}% ({x['perfect']}/{x['n']}) ${x['cost']:.2f} {x['secs']:.0f}s"
for mode, ts in out["runs"].items():
    for t, ms in ts.items():
        for m, c in ms.items(): print(f"{mode:6} {t:34} {m[7:]:11} none {f(c.get('none')):32} skill {f(c.get('skill')):32}", f"house {c['none']['house']}->{c['skill']['house']}" if c.get("none") and c.get("skill") and c["none"]["house"] is not None else "", {k: {a: b for a, b in v["fails"].items() if not a.startswith("house")} for k, v in c.items() if v["score"] < 1} or "")
for k in ("by_model", "quiz", "quiz_by_skill", "trigger", "open_skill_loaded", "final", "final_trigger", "house_open", "integrity"): print(k, json.dumps(out[k], indent=None if k != "by_model" else 1))
