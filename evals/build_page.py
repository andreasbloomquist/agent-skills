#!/usr/bin/env python3
"""Fill report_template.html with results/summary.json -> results/report.html."""
import json
from pathlib import Path
H = Path(__file__).resolve().parent; s = json.loads((H / "results/summary.json").read_text())
r = s["runs"]; pick = lambda c: {k: {f: v[f] for f in ("n", "score", "perfect", "house", "cost", "secs")} for k, v in c.items()}
d = {"model": s["by_model"], "closed": {t: {m: pick(c) for m, c in ms.items()} for t, ms in r["closed"].items()}, "open": {t: {m: pick(c) for m, c in ms.items()} for t, ms in r["open"].items()}, "quiz": s["quiz"], "final": s["final"], "ft": s["final_trigger"], "house": s["house_open"], "n": s["integrity"]["n_runs"], "cost": s["integrity"]["cost_total"]}
(H / "results/report.html").write_text((H / "report_template.html").read_text().replace("/*DATA*/null", json.dumps(d, separators=(",", ":"))))
