from ag_ui_langgraph import LangGraphAgent, add_langgraph_fastapi_endpoint
from fastapi import FastAPI
from langchain.agents import create_agent
from langchain_core.tools import tool
from langgraph.config import get_stream_writer
from langgraph.checkpoint.memory import InMemorySaver
def create_app(model, hotel_api, verify_token):
    @tool
    async def search_hotels(city: str) -> str:
        """Search hotels in a city."""
        rows = await hotel_api.search(city)
        get_stream_writer()({"name": "hotel_results", "value": {"city": city, "hotels": rows}})
        return f"{len(rows)} hotels: {rows}"
    app = FastAPI()
    add_langgraph_fastapi_endpoint(app, LangGraphAgent(name="h", graph=create_agent(model, [search_hotels], checkpointer=InMemorySaver())), "/agent")
    return app
