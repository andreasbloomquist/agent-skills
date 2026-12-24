"""Executable fact-check of the Python claims made in skills/*. Needs no API key.

Usage: <venv>/bin/python evals/claims/check_python.py [--json]
Each check returns (observed_ok, detail). A FAIL means the *skill text* is wrong for
the packages installed in that venv.
"""
import asyncio, importlib, inspect, json, sys, traceback
from importlib.metadata import version

CHECKS = []
def claim(skill, text):
    def deco(fn):
        CHECKS.append((skill, text, fn)); return fn
    return deco

def model(*responses):
    from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
    class M(FakeMessagesListChatModel):
        calls: int = 0
        def bind_tools(self, tools, **kw): return self
        def _generate(self, *a, **k):
            self.calls += 1
            return super()._generate(*a, **k)
    return M(responses=list(responses))

def call(name, id="c1", **args):
    from langchain_core.messages import AIMessage
    return AIMessage(content="", tool_calls=[{"id": id, "name": name, "args": args}])

def ai(t):
    from langchain_core.messages import AIMessage
    return AIMessage(content=t)

USER = {"messages": [("user", "hi")]}
CFG = {"configurable": {"thread_id": "t"}}
AG, TD = "ag-ui-protocol", "agent-tool-design"

# ---------------------------------------------------------------- agent-tool-design
def _tool_exc(args, body_raises):
    from langchain.agents import create_agent
    from langchain_core.tools import tool
    @tool
    def t(n: int) -> str:
        "t"
        if body_raises: raise RuntimeError("HTTP 500")
        return "ok"
    return create_agent(model(call("t", **args), ai("done")), [t]).invoke(USER)

@claim(TD, "tool body exception aborts the run under create_agent")
def _():
    try: _tool_exc({"n": 1}, True)
    except RuntimeError as e: return True, repr(e)
    return False, "run continued"

@claim(TD, "arg validation failure returns to the model as ToolMessage")
def _():
    r = _tool_exc({"n": "abc"}, False)
    t = [m for m in r["messages"] if m.type == "tool"]
    return bool(t) and t[0].status == "error", f"wording now: ...{t[0].content.strip()[-40:]!r}" if t else "none"

# ---------------------------------------------------------------- ag-ui-protocol
def agui(graph, **kw):
    from ag_ui.core import RunAgentInput, UserMessage
    from ag_ui_langgraph import LangGraphAgent
    a = LangGraphAgent(name="x", graph=graph, **kw)
    inp = RunAgentInput(thread_id="t", run_id="r", state={}, messages=[UserMessage(id="m1", role="user", content="hi")], tools=[], context=[], forwarded_props={})
    async def go(): return [e async for e in a.run(inp)]
    return asyncio.run(go())

def _graph(channel="dispatch", name="panel_state", raises=False, cp=True):
    from langchain.agents import create_agent
    from langchain_core.callbacks import adispatch_custom_event
    from langchain_core.tools import tool
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.config import get_stream_writer
    @tool
    async def t(n: int) -> str:
        "t"
        if raises: raise RuntimeError("boom")
        if channel == "dispatch": await adispatch_custom_event(name, {"rows": [1, 2]})
        else: get_stream_writer()({"rows": [1, 2]})
        return "ok"
    return create_agent(model(call("t", n=1), ai("done")), [t], checkpointer=InMemorySaver() if cp else None)

def ty(e): return getattr(e.type, "value", e.type)

@claim(AG, "EventType has 31 members, matching the catalog")
def _():
    from ag_ui.core import EventType
    n = [e.value for e in EventType]; return len(n) == 31, f"{len(n)}"

@claim(AG, "no THINKING_* events in 1.0")
def _():
    from ag_ui.core import EventType
    t = [e.value for e in EventType if "THINKING" in e.value]; return not t, str(t)

@claim(AG, "adispatch_custom_event arrives as CUSTOM with payload unchanged")
def _():
    c = [e for e in agui(_graph(), emit_raw_events=False) if ty(e) == "CUSTOM"]
    return [(e.name, e.value) for e in c] == [("panel_state", {"rows": [1, 2]})], str([(e.name, e.value) for e in c])

@claim(AG, "get_stream_writer() payload is NOT forwarded by the adapter")
def _():
    c = [e for e in agui(_graph("writer"), emit_raw_events=False) if ty(e) == "CUSTOM"]
    return not c, str(c)[:120]

@claim(AG, "emit_raw_events defaults to True")
def _():
    from ag_ui_langgraph import LangGraphAgent
    d = inspect.signature(LangGraphAgent.__init__).parameters["emit_raw_events"].default
    return d is True, f"default={d}"

@claim(AG, "LangGraphAgent kwargs / defaults as listed")
def _():
    from ag_ui_langgraph import LangGraphAgent
    p = {k: v.default for k, v in inspect.signature(LangGraphAgent.__init__).parameters.items()}
    ok = p.get("enable_legacy_on_interrupt_event") is True and p.get("emit_interrupt_outcome") is False
    return ok, str({k: v for k, v in p.items() if k not in ("self","name","graph")})[:300]

@claim(AG, "reserved custom event names")
def _():
    from ag_ui_langgraph.types import CustomEventNames
    g = {e.value for e in CustomEventNames}
    return g == {"manually_emit_message","manually_emit_tool_call","manually_emit_state","exit"}, str(g)

@claim(AG, "no checkpointer: first request fails")
def _():
    try: ev = agui(_graph(cp=False), emit_raw_events=False)
    except Exception as e: return True, repr(e)[:100]
    return "RUN_ERROR" in [ty(e) for e in ev], str([ty(e) for e in ev])[:150]

@claim(AG, "tool exception emits no TOOL_CALL_RESULT")
def _():
    from ag_ui.core import RunAgentInput, UserMessage
    from ag_ui_langgraph import LangGraphAgent
    a = LangGraphAgent(name="x", graph=_graph(raises=True), emit_raw_events=False); got = []; err = [None]
    inp = RunAgentInput(thread_id="t", run_id="r", state={}, messages=[UserMessage(id="m1", role="user", content="hi")], tools=[], context=[], forwarded_props={})
    async def go():
        async for e in a.run(inp): got.append(ty(e))
    try: asyncio.run(go())
    except Exception as e: err[0] = repr(e)
    return "TOOL_CALL_RESULT" not in got, f"{got[-3:]} raised={err[0]}"

@claim(AG, "(also agent-tool-design) ToolMessage.artifact reaches the browser in STATE_SNAPSHOT; from 0.2.0 in TOOL_CALL_RESULT and MESSAGES_SNAPSHOT too")
def _():
    from langchain.agents import create_agent
    from langchain_core.tools import tool
    from langgraph.checkpoint.memory import InMemorySaver
    @tool(response_format="content_and_artifact")
    def t(n: int):
        "t"
        return "ok", {"secret_marker": 42}
    g = create_agent(model(call("t", n=1), ai("done")), [t], checkpointer=InMemorySaver())
    ev = agui(g, emit_raw_events=False)
    where = sorted({ty(e) for e in ev if "secret_marker" in e.model_dump_json()})
    new = tuple(map(int, version("ag-ui-langgraph").split(".")[:2])) >= (0, 2)
    return where == (["MESSAGES_SNAPSHOT", "STATE_SNAPSHOT", "TOOL_CALL_RESULT"] if new else ["STATE_SNAPSHOT"]), f"artifact visible in frames: {where}"

@claim(AG, "add_langgraph_fastapi_endpoint forwards **kwargs (dependencies) to the route")
def _():
    from ag_ui_langgraph import add_langgraph_fastapi_endpoint
    p = inspect.signature(add_langgraph_fastapi_endpoint).parameters
    return any(v.kind == v.VAR_KEYWORD for v in p.values()), str(list(p))

if __name__ == "__main__":
    out = []
    for skill, text, fn in CHECKS:
        try: ok, d = fn()
        except Exception as e: ok, d = None, "CHECK ERROR " + repr(e)[:200]
        out.append({"skill": skill, "claim": text, "status": {True: "PASS", False: "FAIL", None: "ERROR"}[ok], "detail": str(d)})
    if "--json" in sys.argv: print(json.dumps(out, indent=1))
    else:
        print({p: version(p) for p in ("langgraph","langchain","langchain-core","langchain-anthropic","ag-ui-protocol","ag-ui-langgraph")})
        for r in out: print(f"{r['status']:5} {r['skill']:19} {r['claim']}\n        {r['detail']}" if r["status"] != "PASS" else f"PASS  {r['skill']:19} {r['claim']}")
