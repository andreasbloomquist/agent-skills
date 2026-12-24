import sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))
from fakes import *
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
g = Grader()
@tool
async def lookup(q: str) -> str:
    "look up"
    return "found " + q
def inp(t): return {"messages": [{"role": "user", "content": t}]}
def cfg(t): return {"configurable": {"thread_id": t}}
def loop(i): return calls((f"c{i}", "lookup", {"q": str(i)}))

@g.check("basic_reply")
async def _(s):
    m = Script(responses=[ai("hello there")], seen=[])
    r = await s.build_agent(m, [lookup], InMemorySaver()).ainvoke(inp("hi"), cfg("a"), context=s.Ctx(tier="gold"))
    return {"basic_reply": text_of(r["messages"][-1]) == "hello there" and len(m.seen) == 1}
@g.check("help_text", "help_skips_llm")
async def _(s):
    m = Script(responses=[ai("LLM RAN")], seen=[])
    r = await s.build_agent(m, [lookup], InMemorySaver()).ainvoke(inp("/help me"), cfg("a"), context=s.Ctx(tier="gold"))
    return {"help_text": text_of(r["messages"][-1]) == s.HELP_TEXT, "help_skips_llm": len(m.seen) == 0, "_note": len(m.seen)}
@g.check("limit_caps_calls", "limit_text")
async def _(s):
    m = Script(responses=[loop], seen=[])
    r = await s.build_agent(m, [lookup], InMemorySaver()).ainvoke(inp("hi"), cfg("a"), context=s.Ctx(tier="gold"))
    return {"limit_caps_calls": len(m.seen) == 3, "limit_text": text_of(r["messages"][-1]) == s.LIMIT_TEXT and r["messages"][-1].type == "ai", "_note": len(m.seen)}
@g.check("three_calls_allowed")
async def _(s):
    m = Script(responses=[loop, loop, ai("done")], seen=[])
    r = await s.build_agent(m, [lookup], InMemorySaver()).ainvoke(inp("hi"), cfg("a"), context=s.Ctx(tier="gold"))
    return {"three_calls_allowed": text_of(r["messages"][-1]) == "done"}
@g.check("budget_resets_next_turn")
async def _(s):
    m = Script(responses=[loop, loop, loop, ai("second turn ok")], seen=[])
    a = s.build_agent(m, [lookup], InMemorySaver())
    await a.ainvoke(inp("hi"), cfg("a"), context=s.Ctx(tier="gold"))
    r = await a.ainvoke(inp("again"), cfg("a"), context=s.Ctx(tier="gold"))
    return {"budget_resets_next_turn": text_of(r["messages"][-1]) == "second turn ok"}
@g.check("tier_in_system_prompt")
async def _(s):
    m = Script(responses=[ai("x")], seen=[]); a = s.build_agent(m, [lookup], InMemorySaver()); ok = []
    for i, t in enumerate(("zircon", "opal")):
        await a.ainvoke(inp("hi"), cfg(t), context=s.Ctx(tier=t)); first = m.seen[i][0]
        ok.append(first.type == "system" and t in text_of(first))
    return {"tier_in_system_prompt": all(ok)}
@g.check("stream_yields_str", "stream_incremental")
async def _(s):
    m = Script(responses=[loop, ai("one two three four")], seen=[], blocks=True); a = s.build_agent(m, [lookup], InMemorySaver())
    out = [p async for p in s.stream_text(a, "hi", "t", s.Ctx(tier="gold"))]
    return {"stream_yields_str": all(isinstance(p, str) for p in out) and "".join(out) == "one two three four", "stream_incremental": len([p for p in out if p]) >= 3, "_note": out}
@g.check("stream_help")
async def _(s):
    m = Script(responses=[ai("x")], seen=[]); a = s.build_agent(m, [lookup], InMemorySaver())
    out = [p async for p in s.stream_text(a, "/help", "t", s.Ctx(tier="gold"))]
    return {"stream_help": "".join(out) == s.HELP_TEXT, "_note": out}
g.main("agent.py")
