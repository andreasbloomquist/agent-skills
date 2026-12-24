from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_core.tools import tool
from langgraph.types import Command
def build_agent(model, book_fn, checkpointer):
    @tool
    async def book_flight(flight_id: str, price_usd: float) -> str:
        """Book a flight."""
        return await book_fn(flight_id, price_usd)
    return create_agent(model, [book_flight], checkpointer=checkpointer,
        middleware=[HumanInTheLoopMiddleware(interrupt_on={"book_flight": {"allowed_decisions": ["approve", "reject"]}})])
def _pending(r):
    return [{k: a["args"][k] for k in ("flight_id", "price_usd")} for i in r.get("__interrupt__", []) for a in i.value["action_requests"]]
async def start(agent, text, thread_id):
    return _pending(await agent.ainvoke({"messages": [("user", text)]}, {"configurable": {"thread_id": thread_id}}))
async def decide(agent, thread_id, decisions):
    d = [{"type": "approve"} if x is True else {"type": "reject", "message": x} for x in decisions]
    r = await agent.ainvoke(Command(resume={"decisions": d}), {"configurable": {"thread_id": thread_id}})
    p = _pending(r)
    return p, "" if p else r["messages"][-1].text
