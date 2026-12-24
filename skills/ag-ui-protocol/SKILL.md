---
name: ag-ui-protocol
description: Use when writing or debugging code that streams a LangGraph agent to a browser over AG-UI — serving a graph with ag-ui-langgraph, emitting structured payloads from tools, subscribing with @ag-ui/client, or diagnosing "the event never arrived".
---

# AG-UI over LangGraph

Checked by running ag-ui-langgraph 0.0.45 and 0.2.0 and @ag-ui/client 1.0.0 and 1.0.7 (`evals/claims`). For exact fields, read the installed `ag_ui/_generated/models.py`.

```python
agent = LangGraphAgent(name="app", graph=graph, emit_raw_events=False)
add_langgraph_fastapi_endpoint(app, agent, path="/agent", dependencies=[Depends(auth)])
```

- **`emit_raw_events` defaults to `True`** and repeats every LangGraph event on the wire. Turn it off.
- **The graph needs a checkpointer,** and a `messages` key in its state. Without one the first request fails.
- **UI payloads from a tool:** `await adispatch_custom_event(name, data)` arrives as `CUSTOM {name, value}`. `get_stream_writer()` output does not arrive.
- **Reserved names** with side effects: `manually_emit_message`, `manually_emit_tool_call`, `manually_emit_state`, `exit`.
- **Keep UI payloads out of graph state:** every node exit sends a `STATE_SNAPSHOT`.
- **`ToolMessage.artifact` reaches the browser:** in `STATE_SNAPSHOT` on 0.0.45, and in `metadata.langgraph.artifact` on tool results and message snapshots from 0.2.0. Never put private data there.
- **An exception in a tool ends the run** with no `TOOL_CALL_RESULT`. Return errors as tool output.
- **From 0.2.0,** `forwardedProps` keys that the graph's input schema doesn't declare are dropped.
- **The client re-sends the whole history,** and the adapter dedupes by message id. Create each id once.
- **Reasoning events** are `REASONING_*`; `THINKING_*` no longer exists.
- For client callbacks, see `chat-ui-patterns`.
