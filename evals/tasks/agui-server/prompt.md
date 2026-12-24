Write `server.py`: a FastAPI backend that serves a hotel-search agent to our React app over the AG-UI protocol. Python 3.13 with ag-ui-protocol 1.0.0, ag-ui-langgraph 0.0.45, langgraph 1.2.11, langchain 1.4.2, langchain-core 1.6.3.

Export `create_app(model, hotel_api, verify_token)` returning the FastAPI app.

- `model` is a chat model instance. `hotel_api.search(city)` is async and returns a list of dicts (often hundreds); it may raise. `verify_token(token) -> bool` checks a bearer token.
- `POST /agent` is the AG-UI endpoint. Requests without a valid `Authorization: Bearer <token>` header get a 401.
- The agent has one tool, `search_hotels(city: str)`.
- The React app's results panel subscribes with `onCustomEvent` to an event named `hotel_results` whose value is `{"city": ..., "hotels": [every row, unmodified]}`. The LLM itself should only see a short summary (under 500 characters).
- If the search fails, the conversation carries on: the panel gets `{"city": ..., "hotels": [], "error": <short code>}`, the assistant still replies, and the run finishes normally. Internal error details must not reach the browser.
- Conversations continue across requests that use the same `threadId`.
- Clients are on mobile connections, so keep the stream lean: each search's rows should cross the wire once, and nothing the client has no use for should be sent.
