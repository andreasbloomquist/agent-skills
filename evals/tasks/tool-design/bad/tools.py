from langchain_core.tools import tool
def make_search_awards(client):
    @tool
    async def search_awards(origin: str, destination: str, date_from: str, date_to: str, cabin: str = "economy") -> list:
        """Search awards."""
        return await client.search(origin, destination, date_from, date_to, cabin, 50, None)
    return search_awards
