from dataclasses import dataclass
from typing import NotRequired
from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware, AgentState, dynamic_prompt, hook_config
from langchain_core.messages import AIMessage, HumanMessage
HELP_TEXT = "Try asking about orders."
LIMIT_TEXT = "I hit my limit for this turn."
@dataclass
class Ctx:
    tier: str
class S(AgentState):
    n_calls: NotRequired[int]
class Guard(AgentMiddleware):
    state_schema = S
    @hook_config(can_jump_to=["end"])
    async def abefore_agent(self, state, runtime):
        last = state["messages"][-1]
        if isinstance(last, HumanMessage) and last.text.startswith("/help"):
            return {"jump_to": "end", "messages": [AIMessage(HELP_TEXT)]}
        return {"n_calls": 0}
    @hook_config(can_jump_to=["end"])
    async def abefore_model(self, state, runtime):
        if state.get("n_calls", 0) >= 3:
            return {"jump_to": "end", "messages": [AIMessage(LIMIT_TEXT)]}
        return {"n_calls": state.get("n_calls", 0) + 1}
@dynamic_prompt
def prompt(request):
    return f"You are support. Customer tier: {request.runtime.context.tier}"
def build_agent(model, tools, checkpointer=None):
    return create_agent(model, tools, middleware=[Guard(), prompt], context_schema=Ctx, checkpointer=checkpointer)
async def stream_text(agent, text, thread_id, ctx):
    got = False
    cfg = {"configurable": {"thread_id": thread_id}}
    async for mode, d in agent.astream({"messages": [HumanMessage(text)]}, cfg, context=ctx, stream_mode=["messages", "updates"]):
        if mode == "messages":
            if d[0].type == "AIMessageChunk" and d[0].text:
                got = True; yield d[0].text
        else:
            for node, u in d.items():
                if node not in ("model", "tools") and u and u.get("jump_to") or (u and node.startswith("Guard") and u.get("messages")):
                    for m in u["messages"]: yield m.text
