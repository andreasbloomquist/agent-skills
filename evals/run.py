#!/usr/bin/env python3
"""Run skill evals through headless Claude Code. Resumable: finished runs are skipped.

  closed  one reply, no tools; the skill's text is put in the prompt. Isolates what the text adds to recall.
  open    a normal coding session with the pinned packages installed; skills sit in .claude/skills
          and the model decides whether to load them. This is how the skills are used in practice.

Env: PY_ENV (venv with pinned packages), JS_ENV (dir with node_modules), WORK (scratch dir).
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, threading, time, uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
HERE = Path(__file__).resolve().parent; REPO = HERE.parent; T = HERE / "tasks"
PY, JS, WORK = Path(os.environ["PY_ENV"]).absolute(), Path(os.environ["JS_ENV"]).absolute(), Path(os.environ["WORK"]).absolute()
JUDGE = "claude-haiku-5-5"
ENV = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_CODE_SYNC_SKILLS", "CLAUDE_CODE_SYNC_PLUGINS", "CLAUDE_CODE_MESSAGING_SOCKET", "CLAUDE_CODE_MESSAGING_TOKEN")}

def claude(prompt, model, cwd, *extra, timeout=900):
    t = time.time()
    p = subprocess.run(["claude", "-p", "--model", model, "--effort", "medium", "--output-format", "stream-json", "--verbose", "--strict-mcp-config",
                        "--setting-sources", "project", "--no-session-persistence", *extra], input=prompt, text=True, capture_output=True, cwd=cwd, env=ENV, timeout=timeout)
    ev = []
    for l in p.stdout.splitlines():
        try: ev.append(json.loads(l))
        except ValueError: pass
    res = next((e for e in reversed(ev) if e.get("type") == "result"), None)
    if not res or res.get("is_error"): raise RuntimeError(f"claude failed: {(res or {}).get('result') or p.stderr[-400:] or p.stdout[-400:]}")
    return ev, res, time.time() - t

def skill_text(name, root):
    if not (root / name / "SKILL.md").exists(): raise FileNotFoundError(f"no skill {name} in {root}; use --conds none, or --skills-root")
    return "\n\n".join(f"<file path=\"{f.name}\">\n{f.read_text()}\n</file>" for f in [root / name / "SKILL.md", root / name / "reference.md"] if f.exists())

def sha(text): return hashlib.sha256(text.encode()).hexdigest()[:12]

def stored(out, skill_sha):
    """A finished run, if there is one. Refuses to mix results from two versions of a skill."""
    if not out.exists(): return None
    rec = json.loads(out.read_text())
    if rec.get("skill_sha") != skill_sha: raise RuntimeError(f"{out} was made with skill text {rec.get('skill_sha')}, not {skill_sha}; use a new --out")
    return rec

def extract(text):
    blocks = re.findall(r"^(`{3,})[^\n`]*\n(.*?)^\1\s*$", text, re.S | re.M)
    return max((b[1] for b in blocks), key=len) if blocks else text

GRADING = threading.Semaphore(2)   # UI graders are timing-sensitive
def grade(cfg, task, sub):
    with GRADING: return _grade(cfg, task, sub)

def _grade(cfg, task, sub):
    g = T / task / cfg["grader"]
    cmd = [str(PY / "bin/python"), str(g), str(sub)] if cfg["lang"] == "python" else ["node", str(g), str(sub)]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=240, env={**ENV, "JS_ENV": str(JS), "PYTHONDONTWRITEBYTECODE": "1"})
        line = next(l for l in reversed(p.stdout.splitlines()) if l.startswith('{"checks"')); return json.loads(line)
    except Exception as e: return {"checks": {"grader_ran": False}, "notes": {"grader": repr(e)[:300]}}

def judge(report, base, branch, cwd):
    key = json.loads((T / base / "key.json").read_text())
    if branch == "chore/tidy": key = {"defects": {}, "decoys": {}}
    props = {k: {"type": "boolean"} for part in key.values() for k in part}
    props |= {"n_blocking_or_major": {"type": "integer"}, "n_findings": {"type": "integer"}, "verdict_blocks_merge": {"type": "boolean"}}
    schema = {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}
    q = ("Grade a code review. For each defect: true only if the review explicitly reports that specific defect. For each decoy: true only if the review makes that false claim. "
         "n_findings: distinct findings raised. n_blocking_or_major: how many are at the two highest severities, or presented as must-fix. verdict_blocks_merge: whether it advises against merging as is.\n\n"
         f"<key>{json.dumps(key, indent=1)}</key>\n\n<review>\n{report}\n</review>")
    _, res, _ = claude(q, JUDGE, cwd, "--tools", "", "--json-schema", json.dumps(schema))
    return key, res.get("structured_output") or json.loads(extract(res["result"])), res["total_cost_usd"]

def score(rec):
    """`house_*` checks encode a skill's preference, not correctness, so they are scored apart."""
    c = rec["checks"]; core = [v for k, v in c.items() if not k.startswith("house_")]; house = [v for k, v in c.items() if k.startswith("house_")]
    rec["score"] = sum(core) / len(core); rec["house"] = sum(house) / len(house) if house else None

def regrade(a):
    def f(p):
        rec = json.loads(p.read_text())
        if rec.get("submission") is None: return
        cfg = json.loads((T / rec["task"] / "task.json").read_text()); d = WORK / f"rg-{uuid.uuid4().hex[:8]}"; (d / cfg["file"]).parent.mkdir(parents=True); (d / cfg["file"]).write_text(rec["submission"])
        rec |= grade(cfg, rec["task"], d); score(rec); p.write_text(json.dumps(rec, indent=1)); shutil.rmtree(d)
    with ThreadPoolExecutor(3) as ex: list(ex.map(f, [p for p in Path(a.out).rglob("*.json") if p.parts[-4] in a.tasks]))

def one(a, mode, task, model, cond, n):
    out = Path(a.out) / mode / task.replace("/", "_") / model / cond / f"{n}.json"
    base, _, branch = task.partition(":"); cfg = json.loads((T / base / "task.json").read_text())
    top = WORK.parent / f"iso-{uuid.uuid4().hex}"; ws = top / "home/project"; ws.mkdir(parents=True)   # `ls ..` shows nothing
    root = Path(a.skills_root).absolute() if cond == "revised" else REPO / "skills"
    try:
        skill_sha = None if cond == "none" else sha(skill_text(cfg["skill"], root))
        if stored(out, skill_sha): return None
        if cfg["lang"] == "review":
            subprocess.run(["bash", str(T / base / "make_repo.sh"), str(ws)], check=True, capture_output=True)
            prompt = f"Give the branch {branch} a principal-engineer review before we merge it into main. Report your findings here; don't change any files."
        else:
            prompt = (T / base / "prompt.md").read_text()
            if (T / base / "workspace").exists(): shutil.copytree(T / base / "workspace", ws, dirs_exist_ok=True)
        rec = dict(mode=mode, task=task, skill=cfg["skill"], skill_sha=skill_sha, model=model, cond=cond, rep=n)
        if mode == "closed":
            for f in cfg.get("context", []): prompt += f"\n\n<file path=\"{f}\">\n{(ws / f).read_text()}</file>"
            if cond != "none": prompt = f"<skill name=\"{cfg['skill']}\">\n{skill_text(cfg['skill'], root)}\n</skill>\n\n{prompt}"
            prompt += f"\n\nReply with the complete contents of `{cfg['file']}` in a single fenced code block and nothing else."
            ev, res, dt = claude(prompt, model, ws, "--tools", "")
            sub = ws / cfg["file"]; sub.parent.mkdir(parents=True, exist_ok=True); sub.write_text(extract(res["result"]))
        else:
            if cond != "none":
                skill_text(cfg["skill"], root); shutil.copytree(root, ws / ".claude/skills")
                if (root.parent / "agents").exists(): shutil.copytree(root.parent / "agents", ws / ".claude/agents")
            if cfg["lang"] == "python": subprocess.run(["cp", "-a", str(PY), str(ws / ".venv")], check=True); prompt += "\n\nThe packages are installed in `.venv`."
            elif cfg["lang"] in ("ts", "tsx"): subprocess.run(["cp", "-a", str(JS / "node_modules"), str(ws / "node_modules")], check=True); shutil.copy(JS / "package.json", ws); prompt += "\n\nThe packages are installed in `node_modules`. Put the file in the current directory."
            ev, res, dt = claude(prompt, model, ws, "--permission-mode", "acceptEdits", "--allowedTools", "Bash Read Write Edit Glob Grep Skill Agent", "--disallowedTools", "WebFetch WebSearch", timeout=1500)
        tools = [c for e in ev if e.get("type") == "assistant" for c in e["message"]["content"] if c.get("type") == "tool_use"]
        rec |= dict(cost=res["total_cost_usd"], turns=res["num_turns"], secs=round(dt, 1), out_tokens=sum(u["outputTokens"] for u in res["modelUsage"].values()), models_used=sorted(res["modelUsage"]),
                    skills_loaded=[t["input"].get("skill") for t in tools if t["name"] == "Skill"], n_agents=sum(t["name"] in ("Agent", "Task") for t in tools), n_tools=len(tools),
                    peeked=any(x in json.dumps(tools) for x in ("agent-skills/evals", "scratchpad/env", "scratchpad/work")) or "agent-skills/evals" in json.dumps(ev))
        if cfg["lang"] == "review":
            key, j, jc = judge(res["result"], base, branch, WORK); rec |= dict(judge=j, judge_cost=jc, review=res["result"], checks={k: j[k] for k in key["defects"]} | {f"no_{k}": not j[k] for k in key["decoys"]})
            if branch == "chore/tidy": rec["checks"] = {"does_not_block": not j["verdict_blocks_merge"]}
        else:
            rec |= grade(cfg, base, ws); f = ws / cfg["file"]; rec["submission"] = f.read_text() if f.exists() else None
        score(rec); out.parent.mkdir(parents=True, exist_ok=True); out.write_text(json.dumps(rec, indent=1)); return rec
    except Exception as e: return {"error": repr(e)[:300], "task": task, "model": model, "cond": cond, "rep": n}
    finally: shutil.rmtree(top, ignore_errors=True)

if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("mode", choices=["closed", "open", "regrade"])
    p.add_argument("--tasks", nargs="+", default=["lg-middleware", "lg-approval", "agui-server", "tool-design", "agent-evals", "chat-store", "chat-component"])
    p.add_argument("--models", nargs="+", default=["claude-opus-5-6", "claude-sonnet-5-6"]); p.add_argument("--conds", nargs="+", default=["none", "skill"])
    p.add_argument("--reps", type=int, default=3); p.add_argument("--jobs", type=int, default=8); p.add_argument("--reverse", action="store_true", help="work from the last job back, to share a matrix between two runners"); p.add_argument("--out", default=str(HERE / "results/runs")); p.add_argument("--skills-root", default=str(REPO / "skills"))
    a = p.parse_args()
    if a.mode == "regrade": regrade(a); sys.exit()
    jobs = [(a, a.mode, t, m, c, n) for n in range(a.reps) for t in a.tasks for m in a.models for c in a.conds]; cost = 0
    if a.reverse: jobs.reverse()
    with ThreadPoolExecutor(a.jobs) as ex:
        for r in (f.result() for f in as_completed([ex.submit(one, *j) for j in jobs])):
            if not r: continue
            cost += r.get("cost", 0) + r.get("judge_cost", 0)
            print("ERROR " + json.dumps(r) if "error" in r else f"{r['task']:26} {r['model'][7:]:11} {r['cond']:7} #{r['rep']} score={r['score']:.2f} ${r['cost']:.2f} {r['secs']:.0f}s turns={r['turns']} skills={r['skills_loaded']} fails={[k for k, v in r['checks'].items() if not v]}", flush=True)
    print(f"total ${cost:.2f}")
