# langgraph-patterns — verified signatures

Pinned: `langgraph` 1.2.11 · `langgraph-checkpoint` 4.2.0 · `langgraph-prebuilt` 1.1.0 · `langchain` 1.4.2 · `langchain-core` 1.6.3 · `langchain-anthropic` 1.7.2. Source of truth is the installed package; when it disagrees with this file, the package wins.

## `langchain.agents.create_agent`

```python
def create_agent(
    model: str | BaseChatModel,
    tools: Sequence[BaseTool | Callable | dict] | None = None,
    *,
    system_prompt: str | SystemMessage | None = None,
    middleware: Sequence[AgentMiddleware] = (),
    response_format: ResponseFormat | type | None = None,   # structured output; sets state["structured_response"]
    state_schema: type[AgentState] | None = None,
    context_schema: type[ContextT] | None = None,           # per-request deps → runtime.context
    checkpointer: Checkpointer | None = None,
    store: BaseStore | None = None,
    interrupt_before: list[str] | None = None,
    interrupt_after: list[str] | None = None,
    debug: bool = False,
    name: str | None = None,
    cache: BaseCache | None = None,
    transformers: Sequence[TransformerFactory] | None = None,
) -> CompiledStateGraph[AgentState, ContextT, InputAgentState, OutputAgentState]
```

Node names the compiled graph uses: `"model"`, `"tools"`, plus `f"{middleware.name}.before_agent"` etc. `middleware.name` defaults to the class name.

## `langchain.agents.middleware.AgentMiddleware`

Class attributes: `state_schema` (default `AgentState`), `tools: Sequence[BaseTool]` (extra tools the middleware registers), `trace_policy`, `transformers`.

Hooks — override any; each has an `a`-prefixed async twin with the same signature:

| Hook | Signature | Returns | Runs |
|---|---|---|---|
| `before_agent` | `(self, state, runtime: Runtime[ContextT])` | `dict \| None` state update | once, at run start |
| `before_model` | same | same | before each model call |
| `after_model` | same | same | after each model call |
| `after_agent` | same | same | once, at run end |
| `wrap_model_call` | `(self, request: ModelRequest, handler)` | `ModelResponse \| AIMessage \| ExtendedModelResponse` | around each model call |
| `wrap_tool_call` | `(self, request: ToolCallRequest, handler)` | `ToolMessage \| Command` | around each tool call |

`@hook_config(can_jump_to=[...])` on `before_agent` / `before_model` / `after_model` / `after_agent` enables `{"jump_to": "end" | "model" | "tools"}` in the returned dict. Without it the factory adds a plain edge and `jump_to` is never inspected.

Function-style decorators with the same semantics: `@before_agent(can_jump_to=[...])`, `@before_model(...)`, `@after_model(...)`, `@after_agent(...)`, `@wrap_model_call`, `@wrap_tool_call`, `@dynamic_prompt`.

Composition: multiple `wrap_*` middleware nest with the first in the list as outermost.

### `ModelRequest` (dataclass)

Fields: `model`, `messages` (excludes system), `system_message: SystemMessage | None`, `tool_choice`, `tools: list[BaseTool | dict]`, `response_format`, `state`, `runtime`, `model_settings: dict`.

`request.override(**kw)` returns a copy; accepted keys: `model`, `system_message`, `messages`, `tool_choice`, `tools`, `response_format`, `model_settings`, `state`.

### `ModelResponse`

`result: list[BaseMessage]`, `structured_response: ResponseT | None`. `ExtendedModelResponse(model_response=..., command=Command(update={...}) | None)` lets `wrap_model_call` return state updates via `command.update`; `command.goto` and `command.resume` there raise `NotImplementedError` — route with `jump_to` from a `before_*`/`after_*` hook instead.

### `ToolCallRequest`

`tool_call: ToolCall` (dict: `name`, `args`, `id`), `tool: BaseTool | None`, `state`, `runtime: ToolRuntime`. `request.override(tool_call=..., tool=..., state=...)`.

## Stock middleware (`langchain.agents.middleware`)

`HumanInTheLoopMiddleware(interrupt_on={tool_name: True | InterruptOnConfig}, description_prefix=...)` — `InterruptOnConfig` is `{"allowed_decisions": ["approve","edit","reject","respond"], "description": ...}`. Resume shape: `Command(resume={"decisions": [{"type": "approve"} | {"type": "edit", "edited_action": {...}} | {"type": "reject", "message": ...} | {"type": "respond", "message": ...}]})`, one per pending tool call, in order.

Also: `ModelCallLimitMiddleware`, `ToolCallLimitMiddleware`, `ModelFallbackMiddleware`, `ModelRetryMiddleware`, `ToolRetryMiddleware`, `ToolErrorMiddleware`, `SummarizationMiddleware`, `ContextEditingMiddleware`, `PIIMiddleware`, `TodoListMiddleware`, `LLMToolSelectorMiddleware`, `LLMToolEmulator`, `ShellToolMiddleware`, `FilesystemFileSearchMiddleware`, `ProviderToolSearchMiddleware`.

`langchain_anthropic.middleware.AnthropicPromptCachingMiddleware(type="ephemeral", ttl="5m" | "1h", min_messages_to_cache=0, unsupported_model_behavior="warn")` — tags the **last system block**; if your cache boundary is the static prefix + tool array, write your own via `awrap_model_call` + `request.override(system_message=..., tools=...)`.

## Tools

```python
from langchain.tools import tool, ToolRuntime

@tool
async def book(flight_id: str, runtime: ToolRuntime) -> str:
    """Book a flight."""          # docstring = tool description; runtime is hidden from the schema
    runtime.state, runtime.context, runtime.config, runtime.store,
    runtime.tool_call_id, runtime.stream_writer, runtime.tools, runtime.execution_info
```

`ToolRuntime` is `langgraph.prebuilt.tool_node.ToolRuntime`, re-exported from `langchain.tools`. Legacy `Annotated[..., InjectedState()]` / `InjectedStore()` still work.

`ToolNode(tools, *, name="tools", tags=None, handle_tool_errors=True | str | Callable[[Exception], str] | tuple[type[Exception], ...], messages_key="messages")`. `create_agent` constructs its own `ToolNode`; configure errors via `ToolErrorMiddleware` / `ToolRetryMiddleware` or `wrap_tool_call`.

## Checkpointers

Shipped in `langgraph-checkpoint` 4.2.0: `langgraph.checkpoint.memory.InMemorySaver` only (plus `base` and `serde`). `MemorySaver` does not exist.

Separate packages: `langgraph-checkpoint-sqlite` → `langgraph.checkpoint.sqlite.aio.AsyncSqliteSaver`; `langgraph-checkpoint-postgres` → `langgraph.checkpoint.postgres.aio.AsyncPostgresSaver`. Both expose `from_conn_string(...)` as an async context manager and need `await saver.setup()` once.

Graph methods: `aget_state(config)`, `aupdate_state(config, values, as_node=None)`, `aget_state_history(config)`.

## Interrupts

`langgraph.types.interrupt(value: Any) -> Any` — raises internally, resumes with the `Command(resume=...)` value on the next invoke of the same thread. On the first invoke the result dict carries `"__interrupt__": [Interrupt(value=..., id=...)]`. `Interrupt` has `.value` and `.id`. Requires a checkpointer + `thread_id`.

Also `create_agent(interrupt_before=["tools"])` / `interrupt_after=[...]` for node-level pauses.

## Invoke / stream

```python
graph.ainvoke(input, config=None, *, context=None, durability=None, stream_mode=None, ...)
graph.astream(input, config=None, *, context=None, stream_mode="values" | [...], durability=None, subgraphs=False, ...)
graph.astream_events(input, config=None, *, version="v2", include_names=None, include_types=None, include_tags=None, exclude_*=..., ...)
```

`StreamMode = Literal["values", "updates", "checkpoints", "tasks", "debug", "messages", "custom"]`.
`Durability = Literal["sync", "async", "exit"]`.

`astream_events` v2 event names: `on_chat_model_start/stream/end`, `on_llm_start/stream/end`, `on_chain_start/stream/end`, `on_tool_start/end/error`, `on_retriever_start/end`, `on_custom_event`. Each event: `{"event", "name", "run_id", "parent_ids", "tags", "metadata", "data"}`.

`langchain_core.callbacks.adispatch_custom_event(name: str, data: Any, *, config: RunnableConfig | None = None)` — must run inside a traced parent run or raises `RuntimeError`. Pass `config=` explicitly only on Python 3.10.

## `Command` (langgraph.types)

`Command(graph=None, update=None, resume=None, goto=())`. `goto` accepts a node name, a list, or `Send(...)`. `graph=Command.PARENT` targets the parent graph from a subgraph. Valid as a node's return value, a tool's return value (via `wrap_tool_call`/`ToolNode`), or as the `input` to `ainvoke` when resuming.

## `ChatAnthropic` (langchain-anthropic 1.7.2)

Constructor fields verified: `model` (alias `model_name`), `max_tokens` (alias `max_tokens_to_sample`), `temperature`, `thinking: dict | None`, `betas: list[str] | None`, `streaming: bool = False`, `stream_usage: bool = True`, `context_management: dict | None`.

`bind_tools(tools, *, tool_choice=None, parallel_tool_calls=None, strict=None, **kwargs)`. `tool_choice`: `None | "auto" | "any" | "<tool_name>" | {"type": "auto" | "any" | "tool", "name": ...}`. There is no `"none"` — to forbid tools, don't bind them (or `request.override(tools=[])` in middleware).

`astream_events(..., version="v2", include_names=, include_types=, include_tags=, exclude_names=, exclude_types=, exclude_tags=)` — filter server-side rather than in the consumer loop when you only want tool or model events.

`cache_control` is honored on system content blocks and on tool dicts: `{"type": "ephemeral"}` or `{"type": "ephemeral", "ttl": "1h"}`.
