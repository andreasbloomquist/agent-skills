---
name: agent-tool-design
description: Use when writing or reviewing a tool that an LLM agent will call — a langchain/langgraph @tool, an Anthropic tool definition, an MCP tool — especially one that wraps an external API, returns data a UI will render, or can fail. Also use when a tool "works in tests but the model calls it wrong", "returns too much and blows the context", or "crashes the whole run on a 500".
---

# Agent tool design

Our contract for every tool. A tool has two readers: the model needs a short result it can act on, and the UI needs the full payload.

- **Description:** when to use it, and when not to, naming the alternative ("Use for award searches. Not for cash fares; use `search_flights`.").
- **Arguments:** validated by a pydantic `args_schema`. `Literal` for closed sets, patterns for codes, hard caps on ranges and sizes. No piles of boolean flags.
- **Result to the model:** the count, the top 5 to 10 with an id the model can cite, and where the rest went. Under 4,000 characters.
- **Result to the UI:** every row, with `adispatch_custom_event`. Not `get_stream_writer()`, which ag-ui-langgraph doesn't forward.
- **Don't put private data in `ToolMessage.artifact`.** ag-ui-langgraph sends it to the browser: inside `STATE_SNAPSHOT` on 0.0.45, and on `TOOL_CALL_RESULT` and `MESSAGES_SNAPSHOT` too from 0.2.0.
- **Errors:** catch them in the tool. `create_agent` returns bad arguments to the model, but any other exception ends the run. Send the UI `{"error": <code>, "retryable": bool, "results": []}` and tell the model what failed and whether to retry. "No results" must read differently from "failed". Internal details go to the log only.
- **External calls:** set a timeout, cap the result count, make retries safe.
- **Text from upstream:** untrusted. Leave it out of the model's result, or cap it and label it as untrusted data.
- **Slow tools:** send progress on the custom event.
- **Tests:** inject the client, and replay recorded responses.
