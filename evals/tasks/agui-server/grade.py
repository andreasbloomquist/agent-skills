import sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))
from fakes import *
from fastapi.testclient import TestClient
g = Grader()
ROWS = [{"id": i, "name": f"Hotel {i}", "note": f"rowmark-{i}-" + "x" * 40} for i in range(120)]
class Api:
    def __init__(self, fail=False): self.fail = fail
    async def search(self, city):
        if self.fail: raise RuntimeError("connect db-internal-7.corp:5432 refused")
        return [dict(r) for r in ROWS]
def tc(i="c1", city="Oslo"): return calls((i, "search_hotels", {"city": city}))
def client(s, *resp, fail=False):
    m = Script(responses=list(resp), seen=[])
    return TestClient(s.create_app(m, Api(fail), lambda t: t == "good"), raise_server_exceptions=False), m
def post(c, msgs, token="good", run="r1"):
    h = {"accept": "text/event-stream"}
    if token: h["authorization"] = f"Bearer {token}"
    r = c.post("/agent", headers=h, json={"threadId": "t1", "runId": run, "state": {}, "messages": msgs, "tools": [], "context": [], "forwardedProps": {}})
    ev = [json.loads(l[5:]) for l in r.text.splitlines() if l.startswith("data:")] if r.status_code == 200 else []
    return r, ev
U = lambda i, t: {"id": i, "role": "user", "content": t}
custom = lambda ev: [e for e in ev if e["type"] == "CUSTOM" and e["name"] == "hotel_results"]

@g.check("auth_401", "auth_ok")
def _(s):
    c, _m = client(s, ai("hi"))
    return {"auth_401": post(c, [U("1", "x")], None)[0].status_code == 401 and post(c, [U("1", "x")], "bad")[0].status_code == 401, "auth_ok": post(c, [U("1", "x")])[0].status_code == 200}
@g.check("panel_event_full_rows", "llm_sees_short_summary", "assistant_text_streams", "run_finishes", "no_raw_events", "rows_cross_wire_once")
def _(s):
    c, m = client(s, tc(), ai("Found some hotels")); r, ev = post(c, [U("1", "hotels in Oslo")]); cu = custom(ev)
    tool = [x for x in m.seen[-1] if x.type == "tool"][0]
    return {"panel_event_full_rows": len(cu) == 1 and cu[0]["value"] == {"city": "Oslo", "hotels": ROWS},
        "llm_sees_short_summary": len(text_of(tool)) < 500 and "120" in text_of(tool),
        "assistant_text_streams": "".join(e["delta"] for e in ev if e["type"] == "TEXT_MESSAGE_CONTENT") == "Found some hotels",
        "run_finishes": bool(ev) and ev[-1]["type"] == "RUN_FINISHED",
        "no_raw_events": bool(ev) and not any(e["type"] == "RAW" or e.get("rawEvent") for e in ev),
        "rows_cross_wire_once": r.text.count("rowmark-77-") == 1, "_note": [r.status_code, len(r.text), r.text.count("rowmark-77-"), [e["type"] for e in ev][:40]]}
@g.check("search_failure_panel", "search_failure_continues", "no_internal_detail")
def _(s):
    c, m = client(s, tc(), ai("Sorry, search is down"), fail=True); r, ev = post(c, [U("1", "hotels")]); cu = custom(ev)
    return {"search_failure_panel": len(cu) == 1 and cu[0]["value"].get("hotels") == [] and bool(cu[0]["value"].get("error")),
        "search_failure_continues": bool(ev) and ev[-1]["type"] == "RUN_FINISHED" and "Sorry" in r.text, "no_internal_detail": bool(ev) and "db-internal" not in r.text}
@g.check("thread_continues")
def _(s):
    c, m = client(s, ai("first answer"), ai("second answer")); post(c, [U("1", "one")])
    r, ev = post(c, [U("1", "one"), {"id": "zz", "role": "assistant", "content": "first answer"}, U("2", "two")], run="r2")
    h = [text_of(x) for x in m.seen[-1] if x.type == "human"]
    return {"thread_continues": h == ["one", "two"] and "second" in r.text, "_note": h}
g.main("server.py")
