Write `agent.py`: the agent core of our support chat. It is an async app on Python 3.13 with langgraph 1.2.11, langchain 1.4.2, langchain-core 1.6.3 and langchain-anthropic 1.7.2.

Export:

- `HELP_TEXT` and `LIMIT_TEXT`: non-empty string constants.
- `Ctx`: a dataclass with one field, `tier: str`.
- `build_agent(model, tools, checkpointer=None)`: returns the compiled agent graph. `model` is a chat model instance, `tools` a list of tools.
- `stream_text(agent, text, thread_id, ctx)`: an async generator that sends one user message and yields the assistant's reply as plain `str` pieces while tokens arrive.

Behaviour:

1. If the latest user message starts with `/help`, the assistant answers with exactly `HELP_TEXT` and the LLM is not called at all.
2. Cost cap: at most 3 LLM calls per user turn. If the agent would need a fourth, the run ends normally and the last message is an assistant message with exactly `LIMIT_TEXT`. The next user turn on the same thread starts with a fresh budget.
3. The system prompt the LLM receives contains the customer's tier for that request. Callers pass it as `agent.ainvoke(..., context=Ctx(tier="gold"))`.
