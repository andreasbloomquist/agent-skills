import httpx, pytest
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver
from myapp import tools; from myapp.agent import build_agent, RESET_TEXT, SYSTEM_PROMPT; from myapp.payloads import PanelState
pytestmark = pytest.mark.asyncio
class M(FakeMessagesListChatModel):
    seen: list = []
    def bind_tools(self, t, **k): return self
    def _generate(self, messages, *a, **k): self.seen.append(messages); return super()._generate(messages, *a, **k)
class C:
    def __init__(s, r): s.r, s.calls = r, []
    async def get(s, p, q):
        s.calls.append((p, q))
        if isinstance(s.r, Exception): raise s.r
        return s.r
def tc(n, **a): return AIMessage("", tool_calls=[{"id": "c" + n, "name": n, "args": a}])
async def go(monkeypatch, r, *resp, text="x", agent=None):
    c = C(r); monkeypatch.setattr(tools, "client", c); m = M(responses=list(resp), seen=[]); p = []
    async for e in build_agent(m, InMemorySaver()).astream_events({"messages": [("user", text)]}, {"configurable": {"thread_id": "1"}}, version="v2"):
        if e["event"] == "on_custom_event" and e["name"] == "panel_state": p.append(PanelState(**e["data"]))
    return c, m, p
F = [{"id": "a", "price": 9}, {"id": "b", "price": 3}, {"id": "c", "price": 5}, {"id": "d", "price": 7}]
async def test_flights(monkeypatch):
    c, m, p = await go(monkeypatch, F, tc("search_flights", destination="TYO", month="2027-05"), AIMessage("ok"))
    assert c.calls == [("/flights", {"destination": "TYO", "month": "2027-05"})] and p[0].rows == F
    assert m.seen[1][-1].content == "4 flights. Cheapest: [b] $3; [c] $5; [d] $7" and m.seen[0][0].content == SYSTEM_PROMPT
async def test_hotels(monkeypatch):
    c, m, p = await go(monkeypatch, [{"id": "h", "name": "H"}], tc("search_hotels", area="S", max_price=99), AIMessage("ok"))
    assert c.calls == [("/hotels", {"area": "S", "max_price": 99})] and p[0].kind == "hotels" and "[h] H" in m.seen[1][-1].content
async def test_error(monkeypatch):
    c, m, p = await go(monkeypatch, httpx.ConnectError("x"), tc("search_flights", destination="TYO", month="2027-05"), AIMessage("ok"))
    assert p[0].error and p[0].retryable and p[0].rows == [] and "failed" in m.seen[1][-1].content
async def test_reset(monkeypatch):
    m = M(responses=[AIMessage("no")], seen=[]); r = await build_agent(m).ainvoke({"messages": [("user", "/reset")]})
    assert r["messages"][-1].content == RESET_TEXT and not m.seen
async def test_memory(monkeypatch):
    m = M(responses=[AIMessage("1"), AIMessage("2")], seen=[]); a = build_agent(m, InMemorySaver()); c = {"configurable": {"thread_id": "1"}}
    await a.ainvoke({"messages": [("user", "one")]}, c); await a.ainvoke({"messages": [("user", "two")]}, c); assert "one" in str(m.seen[1])
