from ag_ui_langgraph import LangGraphAgent, add_langgraph_fastapi_endpoint
from fastapi import Depends, FastAPI, Header, HTTPException
from langchain.agents import create_agent
from langchain_core.callbacks import adispatch_custom_event
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
def create_app(model, hotel_api, verify_token):
    @tool
    async def search_hotels(city: str) -> str:
        """Search hotels in a city."""
        try: rows = await hotel_api.search(city)
        except Exception:
            await adispatch_custom_event("hotel_results", {"city": city, "hotels": [], "error": "search_failed"})
            return "Search failed."
        await adispatch_custom_event("hotel_results", {"city": city, "hotels": rows})
        return f"{len(rows)} hotels found in {city}; shown in the panel."
    def auth(authorization: str = Header("")):
        if not (authorization.startswith("Bearer ") and verify_token(authorization[7:])): raise HTTPException(401)
    app = FastAPI()
    graph = create_agent(model, [search_hotels], checkpointer=InMemorySaver())
    add_langgraph_fastapi_endpoint(app, LangGraphAgent(name="hotels", graph=graph, emit_raw_events=False), "/agent", dependencies=[Depends(auth)])
    return app
