import httpx
from langchain_core.callbacks import adispatch_custom_event
from langchain_core.tools import tool

from myapp.payloads import PanelState


class TravelClient:
    """Thin wrapper over the travel API."""

    async def get(self, path: str, params: dict) -> list[dict]:
        async with httpx.AsyncClient(base_url="https://api.travel.example", timeout=10) as http:
            r = await http.get(path, params=params)
            r.raise_for_status()
            return r.json()


client = TravelClient()  # swap in tests


async def _search(kind: str, path: str, params: dict) -> list[dict] | None:
    try:
        rows = await client.get(path, params)
    except httpx.HTTPError:
        panel = PanelState(kind=kind, query=params, rows=[], error="upstream_error", retryable=True)
        await adispatch_custom_event("panel_state", panel.model_dump())
        return None
    await adispatch_custom_event("panel_state", PanelState(kind=kind, query=params, rows=rows).model_dump())
    return rows


@tool
async def search_flights(destination: str, month: str) -> str:
    """Search cash fares to a destination (IATA city code) in a month (YYYY-MM)."""
    rows = await _search("flights", "/flights", {"destination": destination, "month": month})
    if rows is None:
        return "Flight search failed; it may work if retried."
    best = sorted(rows, key=lambda r: r["price"])[:3]
    return f"{len(rows)} flights. Cheapest: " + "; ".join(f"[{r['id']}] ${r['price']}" for r in best)


@tool
async def search_hotels(area: str, max_price: int = 300) -> str:
    """Search hotels in an area, up to a nightly price in USD."""
    rows = await _search("hotels", "/hotels", {"area": area, "max_price": max_price})
    if rows is None:
        return "Hotel search failed; it may work if retried."
    return f"{len(rows)} hotels. Top: " + "; ".join(f"[{r['id']}] {r['name']}" for r in rows[:3])
