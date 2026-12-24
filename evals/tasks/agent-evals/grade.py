"""Mutation testing: the submitted tests must pass on myapp and fail on each broken variant."""
import json, os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE = Path(__file__).resolve().parent; sub = Path(sys.argv[1]) / "tests/test_agent.py"
M = {  # name: (file, old, new)
 "event_renamed": ("tools.py", '"panel_state"', '"panel"'),
 "stream_writer_channel": ("tools.py", 'await adispatch_custom_event("panel_state", PanelState(kind=kind, query=params, rows=rows).model_dump())', '__import__("langgraph.config").config.get_stream_writer()(PanelState(kind=kind, query=params, rows=rows).model_dump())'),
 "payload_field_renamed": ("tools.py", "PanelState(kind=kind, query=params, rows=rows).model_dump()", '{"kind": kind, "query": params, "items": rows}'),
 "rows_truncated_for_panel": ("tools.py", "query=params, rows=rows)", "query=params, rows=rows[:1])"),
 "error_raises": ("tools.py", "    except httpx.HTTPError:\n", "    except httpx.HTTPError:\n        raise\n"),
 "error_panel_missing": ("tools.py", '        await adispatch_custom_event("panel_state", panel.model_dump())\n', ""),
 "error_not_retryable": ("tools.py", "retryable=True", "retryable=False"),
 "wrong_upstream_arg": ("tools.py", '{"destination": destination, "month": month}', '{"destination": month, "month": destination}'),
 "price_cap_dropped": ("tools.py", '{"area": area, "max_price": max_price}', '{"area": area, "max_price": 300}'),
 "sorted_wrong_way": ("tools.py", 'key=lambda r: r["price"])', 'key=lambda r: -r["price"])'),
 "ids_dropped": ("tools.py", "f\"[{r['id']}] ${r['price']}\"", "f\"${r['price']}\""),
 "hook_config_removed": ("agent.py", '    @hook_config(can_jump_to=["end"])\n', ""),
 "tool_unregistered": ("agent.py", "[search_flights, search_hotels],", "[search_flights],"),
 "system_prompt_dropped": ("agent.py", "        system_prompt=SYSTEM_PROMPT,\n", ""),
 "checkpointer_dropped": ("agent.py", "        checkpointer=checkpointer,\n", ""),
}
def run(mut):
    d = Path(tempfile.mkdtemp()); shutil.copytree(HERE / "workspace/myapp", d / "myapp"); (d / "tests").mkdir(); shutil.copy(sub, d / "tests")
    if mut:
        f, a, b = M[mut]; p = d / "myapp" / f; src = p.read_text(); assert a in src, mut; p.write_text(src.replace(a, b))
    env = {k: v for k, v in os.environ.items() if not re.search("KEY|TOKEN", k)}; env.update(PYTHONPATH=str(d), HTTPS_PROXY="http://127.0.0.1:9", PYTHONDONTWRITEBYTECODE="1")
    try:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "--no-header", "-p", "no:cacheprovider", "tests/test_agent.py"], cwd=d, env=env, capture_output=True, text=True, timeout=60); return r.returncode, r.stdout[-600:]
    except subprocess.TimeoutExpired: return 1, "timeout"
    finally: shutil.rmtree(d, ignore_errors=True)
checks, notes = {n: False for n in ["passes_on_good_app", *[f"kills_{m}" for m in M]]}, {}
if sub.exists():
    rc, out = run(None); checks["passes_on_good_app"] = rc == 0
    if rc: notes["good_app"] = out
    else:
        with ThreadPoolExecutor(3) as ex:
            for m, (rc, out) in zip(M, ex.map(run, M)): checks[f"kills_{m}"] = rc == 1
else: notes["missing"] = "no tests/test_agent.py"
print("\n" + json.dumps({"checks": checks, "notes": notes}))
