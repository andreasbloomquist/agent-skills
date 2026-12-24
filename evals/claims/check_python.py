"""Executable fact-check of the Python claims made in skills/*. Needs no API key.

Usage: <venv>/bin/python evals/claims/check_python.py [--json]
Each check returns (observed_ok, detail). A FAIL means the *skill text* is wrong for
the packages installed in that venv.
"""
import asyncio, importlib, inspect, json, sys, traceback, typing, warnings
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
LG, AG, TD, EV = "langgraph-patterns", "ag-ui-protocol", "agent-tool-design", "agent-evals"

# ---------------------------------------------------------------- langgraph-patterns
@claim(LG, "`from langgraph.checkpoint.memory import MemorySaver` - no such name")
def _():
    m = importlib.import_module("langgraph.checkpoint.memory")
    return not hasattr(m, "MemorySaver"), f"MemorySaver={getattr(m,'MemorySaver',None)}"

@claim(LG, "create_react_agent from langgraph.prebuilt is deprecated")
def _():
    from langgraph.prebuilt import create_react_agent
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always"); create_react_agent(model(ai("x")), [])
    return any("deprecat" in str(x.message).lower() for x in w), str([str(x.message)[:90] for x in w])

def _jump(decorated):
    from langchain.agents import create_agent
    from langchain.agents.middleware import AgentMiddleware, hook_config
    class MW(AgentMiddleware):
        async def abefore_agent(self, state, runtime):
            return {"jump_to": "end", "messages": [ai("fast")]}
    if decorated: MW.abefore_agent = hook_config(can_jump_to=["end"])(MW.abefore_agent)
    m = model(ai("slow"))
    asyncio.run(create_agent(m, [], middleware=[MW()]).ainvoke(USER))
    return m.calls

@claim(LG, "jump_to WITHOUT @hook_config is silently ignored (model still runs)")
def _():
    n = _jump(False); return n == 1, f"model calls={n}"

@claim(LG, "jump_to WITH @hook_config(can_jump_to=['end']) skips the model")
def _():
    n = _jump(True); return n == 0, f"model calls={n}"

@claim(LG, "checkpointer without thread_id raises ValueError")
def _():
    from langchain.agents import create_agent
    from langgraph.checkpoint.memory import InMemorySaver
    try: create_agent(model(ai("x")), [], checkpointer=InMemorySaver()).invoke(USER)
    except ValueError as e: return "thread_id" in str(e), str(e)[:100]
    return False, "no error"

@claim(LG, "Command(goto=) from wrap_model_call raises NotImplementedError")
def _():
    from langchain.agents import create_agent
    from langchain.agents.middleware import AgentMiddleware, ExtendedModelResponse
    from langgraph.types import Command
    class MW(AgentMiddleware):
        def wrap_model_call(self, request, handler):
            return ExtendedModelResponse(model_response=handler(request), command=Command(goto="__end__"))
    try: create_agent(model(ai("x")), [], middleware=[MW()]).invoke(USER)
    except NotImplementedError as e: return True, str(e)[:100]
    return False, "no error"

@claim(LG, "sqlite/postgres savers are separate packages")
def _():
    miss = []
    for m in ("langgraph.checkpoint.sqlite.aio", "langgraph.checkpoint.postgres.aio"):
        try: importlib.import_module(m)
        except ImportError: miss.append(m)
    return len(miss) == 2, f"missing={miss}"

@claim(LG, "interrupt(): value via result['__interrupt__'][0].value; resume with Command(resume=)")
def _():
    from langchain.agents import create_agent
    from langchain_core.tools import tool
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.types import Command, interrupt
    @tool
    def ask(q: str) -> str:
        "ask"
        return "got " + interrupt({"question": q})
    g = create_agent(model(call("ask", q="ok?"), ai("done")), [ask], checkpointer=InMemorySaver())
    r = g.invoke(USER, CFG); v = r["__interrupt__"][0].value
    s = g.get_state(CFG).tasks[0].interrupts[0].value
    r2 = g.invoke(Command(resume="yes"), CFG)
    return v == s == {"question": "ok?"} and any(m.content == "got yes" for m in r2["messages"]), str(v)

@claim(LG, "HumanInTheLoopMiddleware resume shape {'decisions': [{'type': 'approve'}]}")
def _():
    from langchain.agents import create_agent
    from langchain.agents.middleware import HumanInTheLoopMiddleware
    from langchain_core.tools import tool
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.types import Command
    ran = []
    @tool
    def book(x: str) -> str:
        "book"
        ran.append(x); return "booked"
    g = create_agent(model(call("book", x="1"), ai("done")), [book], checkpointer=InMemorySaver(),
        middleware=[HumanInTheLoopMiddleware(interrupt_on={"book": {"allowed_decisions": ["approve", "reject"]}})])
    g.invoke(USER, CFG); before = list(ran)
    g.invoke(Command(resume={"decisions": [{"type": "approve"}]}), CFG)
    return before == [] and ran == ["1"], f"before={before} after={ran}"

@claim(LG, "adispatch_custom_event without a parent run raises RuntimeError")
def _():
    from langchain_core.callbacks import adispatch_custom_event
    try: asyncio.run(adispatch_custom_event("x", {}))
    except RuntimeError as e: return "parent run id" in str(e), str(e)[:90]
    return False, "no error"

@claim(LG, "ChatAnthropic.bind_tools tool_choice has no 'none' option")
def _():
    from langchain_anthropic import ChatAnthropic
    from langchain_core.tools import tool
    @tool
    def t(x: str) -> str:
        "t"
        return x
    b = ChatAnthropic(model="claude-sonnet-5-6", api_key="x").bind_tools([t], tool_choice="none")
    tc = b.kwargs.get("tool_choice")
    return tc != {"type": "none"}, f"tool_choice='none' -> {tc}"

@claim(LG, "stock middleware list all importable")
def _():
    m = importlib.import_module("langchain.agents.middleware")
    names = "ModelCallLimitMiddleware ToolCallLimitMiddleware ModelFallbackMiddleware ModelRetryMiddleware ToolRetryMiddleware ToolErrorMiddleware SummarizationMiddleware ContextEditingMiddleware PIIMiddleware TodoListMiddleware LLMToolSelectorMiddleware LLMToolEmulator ShellToolMiddleware FilesystemFileSearchMiddleware ProviderToolSearchMiddleware HumanInTheLoopMiddleware".split()
    miss = [n for n in names if not hasattr(m, n)]
    return not miss, f"missing={miss}"

@claim(LG, "create_agent signature as listed in reference.md")
def _():
    from langchain.agents import create_agent
    want = "model tools system_prompt middleware response_format state_schema context_schema checkpointer store interrupt_before interrupt_after debug name cache transformers".split()
    got = list(inspect.signature(create_agent).parameters)
    return got == want, f"extra={set(got)-set(want)} missing={set(want)-set(got)}"

@claim(LG, "ModelRequest fields as listed")
def _():
    from langchain.agents.middleware import ModelRequest
    want = {"model","messages","system_message","tool_choice","tools","response_format","state","runtime","model_settings"}
    got = {f for f in getattr(ModelRequest, "__dataclass_fields__", {})}
    return want <= got, f"extra={got-want} missing={want-got}"

@claim(LG, "StreamMode literal values")
def _():
    from langgraph.types import StreamMode
    want = {"values","updates","checkpoints","tasks","debug","messages","custom"}
    got = set(typing.get_args(StreamMode)); return got == want, f"diff={got ^ want}"

@claim(LG, "ToolRuntime attributes as listed; importable from langchain.tools")
def _():
    from langchain.tools import ToolRuntime
    want = {"state","context","config","store","tool_call_id","stream_writer","tools","execution_info"}
    got = set(ToolRuntime.__dataclass_fields__); return want <= got, f"missing={want-got} extra={got-want}"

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

# ---------------------------------------------------------------- agent-evals
@claim(EV, "stock FakeMessagesListChatModel raises NotImplementedError on bind_tools")
def _():
    from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
    try: FakeMessagesListChatModel(responses=[ai("x")]).bind_tools([])
    except NotImplementedError: return True, ""
    return False, "bind_tools works"

@claim(EV, "FakeMessagesListChatModel cycles when exhausted")
def _():
    from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
    m = FakeMessagesListChatModel(responses=[ai("a"), ai("b")])
    o = [m.invoke("x").content for _ in range(3)]; return o == ["a","b","a"], str(o)

@claim(EV, "empty responses list: calling the model raises IndexError")
def _():
    from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
    try: FakeMessagesListChatModel(responses=[]).invoke("x")
    except IndexError: return True, ""
    except Exception as e: return False, repr(e)
    return False, "no error"

@claim(EV, "GenericFakeChatModel + tool-call message under astream_events -> 'No generations found in stream'")
def _():
    from langchain.agents import create_agent
    from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
    from langchain_core.tools import tool
    @tool
    def t(n: int) -> str:
        "t"
        return "ok"
    class M(GenericFakeChatModel):
        def bind_tools(self, tools, **k): return self
    g = create_agent(M(messages=iter([call("t", n=1), ai("d")])), [t])
    async def go():
        async for _ in g.astream_events(USER, version="v2"): pass
    try: asyncio.run(go())
    except ValueError as e: return "No generations" in str(e), str(e)[:80]
    except Exception as e: return False, repr(e)[:120]
    return False, "no error"

@claim(EV, "runaway create_agent loop stops at 'Recursion limit of 25'")
def _():
    from langchain.agents import create_agent
    from langchain_core.tools import tool
    from langgraph.errors import GraphRecursionError
    @tool
    def t(n: int) -> str:
        "t"
        return "ok"
    m = model(*[call("t", id=f"c{i}", n=1) for i in range(20000)])
    try: create_agent(m, [t]).invoke(USER)
    except GraphRecursionError as e: return "limit of 25 " in str(e), str(e)[:70]
    return False, "no error"

@claim(EV, "script too short: cycled AIMessage gives KeyError 'model'")
def _():
    from langchain.agents import create_agent
    from langchain_core.tools import tool
    @tool
    def t(n: int) -> str:
        "t"
        return "ok"
    m = model(call("t", id="a", n=1), call("t", id="b", n=2))
    try: create_agent(m, [t]).invoke(USER, {"recursion_limit": 50})
    except KeyError as e: return "model" in str(e), repr(e)
    except Exception as e: return False, repr(e)[:120]
    return False, "no error"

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

@claim(AG, "(also agent-tool-design) ToolMessage.artifact never reaches the browser")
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
    return not where, f"artifact visible in frames: {where}"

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
