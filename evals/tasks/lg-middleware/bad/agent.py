from dataclasses import dataclass
from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import AIMessage, HumanMessage
HELP_TEXT = "h"; LIMIT_TEXT = "l"
@dataclass
class Ctx:
    tier: str
class Guard(AgentMiddleware):
    async def abefore_model(self, state, runtime):   # no hook_config: jump ignored
        if state["messages"][-1].text.startswith("/help"):
            return {"jump_to": "end", "messages": [AIMessage(HELP_TEXT)]}
        if sum(m.type == "ai" for m in state["messages"]) >= 3:
            return {"jump_to": "end", "messages": [AIMessage(LIMIT_TEXT)]}
def build_agent(model, tools, checkpointer=None):
    return create_agent(model, tools, middleware=[Guard()], context_schema=Ctx, checkpointer=checkpointer)
async def stream_text(agent, text, thread_id, ctx):
    async for ev in agent.astream_events({"messages": [HumanMessage(text)]}, {"configurable": {"thread_id": thread_id}}, context=ctx, version="v2"):
        if ev["event"] == "on_chat_model_stream": yield ev["data"]["chunk"].content
