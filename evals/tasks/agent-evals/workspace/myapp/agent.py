from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware, hook_config
from langchain_core.messages import AIMessage

from myapp.tools import search_flights, search_hotels

SYSTEM_PROMPT = "You are a travel assistant. Refer to options by their [id]."
RESET_TEXT = "Okay, starting over. Where would you like to go?"


class ResetFastPath(AgentMiddleware):
    """`/reset` is answered without calling the model."""

    @hook_config(can_jump_to=["end"])
    async def abefore_agent(self, state, runtime):
        if state["messages"][-1].text.strip() == "/reset":
            return {"jump_to": "end", "messages": [AIMessage(RESET_TEXT)]}
        return None


def build_agent(model, checkpointer=None):
    return create_agent(
        model,
        [search_flights, search_hotels],
        system_prompt=SYSTEM_PROMPT,
        middleware=[ResetFastPath()],
        checkpointer=checkpointer,
    )
