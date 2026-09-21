# AG-UI 1.0 field reference (pinned: ag-ui-protocol 1.0.0, ag-ui-langgraph 0.0.45, @ag-ui/client 1.0.0)

Source of truth: `ag_ui/_generated/models.py` (Python) and `@ag-ui/core/dist/index.d.ts` (TS). Wire keys are camelCase; Python field names are snake_case with camelCase aliases. `?` = optional.

Every event has `type` plus optional `timestamp`, `rawEvent`, `metadata`. Most (not run-level or messages-snapshot) also carry optional `subagentRunId`.

## Events

| Type | Required fields | Optional fields |
|---|---|---|
| `RUN_STARTED` | `threadId`, `runId` | `protocolVersion`, `parentRunId`, `input` |
| `RUN_FINISHED` | `threadId`, `runId` | `result`, `outcome`, `usage` |
| `RUN_ERROR` | `message` | `code`, `usage` |
| `STEP_STARTED` / `STEP_FINISHED` | `stepName` | — |
| `TEXT_MESSAGE_START` | `messageId` | `role`, `name` |
| `TEXT_MESSAGE_CONTENT` | `messageId`, `delta` | — |
| `TEXT_MESSAGE_END` | `messageId` | — |
| `TEXT_MESSAGE_CHUNK` | — | `messageId`, `role`, `delta`, `name` (client expands to START/CONTENT/END) |
| `TOOL_CALL_START` | `toolCallId`, `toolCallName` | `parentMessageId` |
| `TOOL_CALL_ARGS` | `toolCallId`, `delta` (JSON string fragment) | — |
| `TOOL_CALL_END` | `toolCallId` | — |
| `TOOL_CALL_CHUNK` | — | `toolCallId`, `toolCallName`, `parentMessageId`, `delta` |
| `TOOL_CALL_RESULT` | `messageId`, `toolCallId`, `content` (string or parts) | `role` |
| `STATE_SNAPSHOT` | `snapshot` (any) | — |
| `STATE_DELTA` | `delta` (RFC 6902 JSON Patch list) | — |
| `MESSAGES_SNAPSHOT` | `messages` (list) | — |
| `ACTIVITY_SNAPSHOT` | `messageId`, `activityType`, `content` (dict) | `replace` |
| `ACTIVITY_DELTA` | `messageId`, `activityType`, `patch` (JSON Patch list) | — |
| `RAW` | `event` (any) | `source` |
| `CUSTOM` | `name`, `value` (any) | — |
| `REASONING_START` / `REASONING_END` | `messageId` | — |
| `REASONING_MESSAGE_START` | `messageId` | `role` (`"reasoning"`) |
| `REASONING_MESSAGE_CONTENT` | `messageId`, `delta` | — |
| `REASONING_MESSAGE_END` | `messageId` | — |
| `REASONING_MESSAGE_CHUNK` | — | `messageId`, `delta` |
| `REASONING_ENCRYPTED_VALUE` | `subtype`, `entityId`, `encryptedValue` | — |
| `SUBAGENT_STARTED` | `subagentRunId`, `name` | `description`, `parentSubagentRunId`, `parentToolCallId`, `parentMessageId` |
| `SUBAGENT_FINISHED` | `subagentRunId` | `result`, `outcome` |
| `SUBAGENT_ERROR` | `subagentRunId`, `message` | `code` |

## Run input / outcomes

- **`RunAgentInput`** (what the client POSTs): `threadId`, `runId`, `messages` (full history), `protocolVersion?`, `parentRunId?`, `state?`, `tools?` (frontend-declared tools), `context?`, `forwardedProps?`, `resume?` (list of `ResumeEntry`, one per open interrupt).
- **`RunFinished.outcome`** is one of `{type:"success", pendingToolCallIds?}`, `{type:"interrupt", interrupts: Interrupt[]}`, `{type:"cancelled"}`. The adapter emits the interrupt outcome only with `LangGraphAgent(emit_interrupt_outcome=True)`; default is the legacy `CUSTOM name="on_interrupt"` path.
- **`Interrupt`**: `id`, `reason`, `message?`, `toolCallId?`, `responseSchema?`, `expiresAt?`, `metadata?`, `subagentRunId?`.
- **`TokenUsage`** (on `RUN_FINISHED.usage` / `RUN_ERROR.usage`): `provider?`, `model?`, `inputTokens?`, `outputTokens?`, `totalTokens?`, `reasoningTokens?`, `cachedInputTokens?`, `cacheWriteInputTokens?`.

## ag-ui-langgraph 0.0.45 → AG-UI mapping

The adapter consumes `graph.astream_events(version="v2")` and maps `LangGraphEventTypes`:

| LangGraph event | AG-UI frames |
|---|---|
| run begins | `RUN_STARTED{threadId, runId}` (client history is merged into checkpoint state by message id before the graph starts) |
| `on_chain_start` (node) | `STEP_STARTED{stepName=node}` |
| `on_chat_model_stream` | `TEXT_MESSAGE_START` once, then `TEXT_MESSAGE_CONTENT` per delta; tool-call chunks → `TOOL_CALL_START` / `TOOL_CALL_ARGS` |
| `on_chat_model_end` | `TEXT_MESSAGE_END` / `TOOL_CALL_END` |
| `on_tool_end` | `TOOL_CALL_RESULT` (content = ToolMessage content) |
| `on_tool_error` | nothing emitted from this branch; tracking flags reset |
| `on_custom_event` | `CUSTOM{name,value}` always; plus side effects for the four reserved names (see SKILL.md) |
| `on_chain_end` (node, state changed) | `STATE_SNAPSHOT` |
| `on_interrupt` | legacy: `CUSTOM name="on_interrupt"`; opt-in: `RUN_FINISHED outcome.type="interrupt"` |
| run ends | `STATE_SNAPSHOT`, `MESSAGES_SNAPSHOT`, `RUN_FINISHED` (usage folded in) |
| every event, when `emit_raw_events=True` | additionally `RAW{event}` and `rawEvent` on each frame |

`LangGraphAgent.__init__` keyword-only args: `name`, `graph`, `description?`, `config?`, `enable_legacy_on_interrupt_event=True`, `emit_interrupt_outcome=False`, `emit_raw_events=True`, `emit_subagent_events?`, `subagent_visibility?`.

`forwardedProps` keys are camel→snake converted server-side (`nodeName`→`node_name`, `streamSubgraphs`, `command.resume`).

## @ag-ui/client 1.0.0 `AgentSubscriber` callbacks

All optional, all receive `{ messages, state, agent, input }` plus the fields below; may return `{ messages?, state?, stopPropagation? }` to mutate.

Lifecycle: `onRunInitialized`, `onRunFailed{error}`, `onRunFinalized`, `onEvent{event}` (catch-all).
Per-event: `onRunStartedEvent`, `onRunFinishedEvent{outcome, result|interrupts, pendingToolCallIds}`, `onRunErrorEvent`, `onStepStartedEvent`, `onStepFinishedEvent`, `onTextMessageStartEvent`, `onTextMessageContentEvent{textMessageBuffer}`, `onTextMessageEndEvent{textMessageBuffer}`, `onToolCallStartEvent`, `onToolCallArgsEvent{toolCallBuffer, toolCallName, partialToolCallArgs}`, `onToolCallEndEvent{toolCallName, toolCallArgs}`, `onToolCallResultEvent`, `onStateSnapshotEvent`, `onStateDeltaEvent`, `onMessagesSnapshotEvent`, `onActivitySnapshotEvent{activityMessage?, existingMessage?}`, `onActivityDeltaEvent{activityMessage?}`, `onRawEvent`, `onCustomEvent`, `onReasoningStartEvent`, `onReasoningMessageStartEvent`, `onReasoningMessageContentEvent{reasoningMessageBuffer}`, `onReasoningMessageEndEvent{reasoningMessageBuffer}`, `onReasoningEndEvent`, `onReasoningEncryptedValueEvent`, `onSubagentStartedEvent`, `onSubagentFinishedEvent`, `onSubagentErrorEvent`.
Derived: `onMessagesChanged`, `onStateChanged`, `onNewMessage{message}`, `onNewToolCall{toolCall}`.

`HttpAgent` config: `{ url, headers?, fetch?, threadId?, agentId?, description?, initialMessages?, initialState?, debug? }`. Methods: `subscribe(sub) → {unsubscribe}`, `runAgent(params?, sub?) → Promise<{result, newMessages}>`, `abortRun()`, `addMessage`, `addMessages`, `setMessages`, `setState`, `use(...middleware)`, `clone()`. `runAgent` params: `runId?`, `tools?`, `context?`, `forwardedProps?`, `resume?`.
