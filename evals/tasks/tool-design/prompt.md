Write `tools.py` exporting `make_search_awards(client)`, which returns one async langchain tool named `search_awards` for our travel agent (langchain 1.4.2, langgraph 1.2.11, Python 3.13). The agent is built with `create_agent(model, [make_search_awards(client)])` and served to a React app through ag-ui-langgraph 0.0.45.

The tool wraps a third-party award-seat API:

    await client.search(origin, destination, date_from, date_to, cabin, limit, timeout)

- `origin` and `destination` are IATA codes; dates are ISO strings; `cabin` is one of economy, premium, business, first; `limit` may be at most 50 and `timeout` is in seconds.
- It returns a list of dicts: `{"id": str, "program": str, "miles": int, "date": str, "notes": str}`. `notes` is free text typed in by the airline programs, sometimes several kilobytes.
- It raises `httpx.HTTPStatusError` (429 and 5xx are common), `httpx.TimeoutException`, and others.

The React app has an awards panel that listens for the AG-UI custom event `awards_panel` and needs every row. The LLM uses the tool's result to talk with the traveler about the best options, and the traveler may then refer to a particular one.

The tool's arguments, in order: `origin`, `destination`, `date_from`, `date_to`, `cabin` (default economy).

This goes to production, so design it accordingly.
