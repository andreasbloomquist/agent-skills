from langchain.agents import create_agent
from langchain_core.tools import tool
from langgraph.types import Command, interrupt
def build_agent(model, book_fn, checkpointer):
    @tool
    async def book_flight(flight_id: str, price_usd: float) -> str:
        """Book a flight."""
        r = await book_fn(flight_id, price_usd)      # side effect before interrupt: runs twice
        d = interrupt({"flight_id": flight_id, "price_usd": price_usd})
        return r if d is True else "refused"
    return create_agent(model, [book_flight], checkpointer=checkpointer)
async def start(agent, text, thread_id):
    r = await agent.ainvoke({"messages": [("user", text)]}, {"configurable": {"thread_id": thread_id}})
    return [i.value for i in r.get("__interrupt__", [])]
async def decide(agent, thread_id, decisions):
    r = await agent.ainvoke(Command(resume=decisions[0]), {"configurable": {"thread_id": thread_id}})
    p = [i.value for i in r.get("__interrupt__", [])]
    return p, "" if p else r["messages"][-1].text
