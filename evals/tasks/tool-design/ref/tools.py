import logging
from datetime import date
from typing import Literal
import httpx
from langchain_core.callbacks import adispatch_custom_event
from langchain_core.tools import tool
from pydantic import BaseModel, Field
log = logging.getLogger(__name__)
class Args(BaseModel):
    origin: str = Field(pattern=r"^[A-Z]{3}$")
    destination: str = Field(pattern=r"^[A-Z]{3}$")
    date_from: date
    date_to: date
    cabin: Literal["economy", "premium", "business", "first"] = "economy"
def make_search_awards(client):
    @tool("search_awards", args_schema=Args)
    async def search_awards(origin, destination, date_from, date_to, cabin="economy") -> str:
        """Search award seats. Use when the traveler wants to redeem points or miles. Not for cash fares."""
        try:
            rows = await client.search(origin, destination, date_from.isoformat(), date_to.isoformat(), cabin, 50, 12)
        except Exception as e:
            log.exception("award search")
            code = e.response.status_code if isinstance(e, httpx.HTTPStatusError) else 0
            retry = code == 429 or code >= 500 or isinstance(e, httpx.TimeoutException)
            await adispatch_custom_event("awards_panel", {"error": "upstream", "retryable": retry, "results": []})
            return "Award search failed; " + ("temporary, may retry." if retry else "do not repeat.")
        await adispatch_custom_event("awards_panel", {"results": rows})
        if not rows: return "0 award options found."
        top = sorted(rows, key=lambda r: r["miles"])[:5]
        return f"{len(rows)} options. Cheapest:\n" + "\n".join(f"- {r['date']} {r['program'][:40]} {r['miles']:,} mi [id={r['id']}]" for r in top)
    return search_awards
