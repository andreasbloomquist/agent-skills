---
name: chat-ui-patterns
description: Use when building or reviewing a streaming chat UI in React over @ag-ui/client — message list, composer, stop button, tool-call status. Also for symptoms like "the page jumps to the bottom while I'm reading", "screen reader reads every token" or "never reads the finished reply", "stop button doesn't stop", "Enter sends mid-IME-composition", "tool shows done while it's still running", "streamed text is one token behind", or a partial reply getting re-sent as history.
---

# Chat UI patterns

House decisions, plus `@ag-ui/client` behaviour that is easy to get wrong. Checked by running 1.0.0 and 1.0.7 (`evals/claims/check_js.mjs`).

## Client behaviour

- **`textMessageBuffer` in `onTextMessageContentEvent` excludes the current delta.** Render `textMessageBuffer + event.delta`. In `onTextMessageEndEvent` it is the full text. Or render from `agent.messages` in `onMessagesChanged`, which is up to date.
- **`runAgent()` resolves after `abortRun()` but rejects on an HTTP or network error**, as well as calling `onRunFailed`. Always catch it; a bare `void agent.runAgent()` is an unhandled rejection.
- **Abort arrives in one of two ways:** `onRunErrorEvent` with `event.code === "abort"` once the stream has started, or `onRunFailed` with `error.name === "AbortError"` if the server hasn't answered yet. Show "stopped" for both and an error for anything else.
- **A stream that closes early may fire only `onRunFinalized`,** with no finished or error event. If the UI is still "running" then, show an error.
- **A stopped or failed reply stays in `agent.messages` and is sent with the next run.** Remove it with `setMessages`, or mark it stopped in the UI. Decide which.
- `runAgent` takes no `messages`: call `addMessage` first. On retry, don't add the user message again.
- `agent.messages` can be mutated in place: copy it before putting it in state.
- `TOOL_CALL_END` means the arguments are complete. The tool is done at `onToolCallResultEvent`. Calls without a result are in `onRunFinishedEvent`'s top-level `pendingToolCallIds`; `outcome` there is a string.

## House decisions

- **Screen readers:** finished messages go in `role="log" aria-live="polite" aria-relevant="additions"`. The streaming reply is a sibling after the log, never inside it, so the finished message mounts as a new node and is read once, in full. `agent.messages` already holds the reply while it streams: filter it out of the log until it ends. A separate `role="status"` announces run state.
- **While running:** the composer stays editable, Stop replaces Send, Enter does nothing, Escape stops. If the focused button unmounts, move focus to the composer.
- **IME:** ignore Enter while `e.nativeEvent.isComposing || e.keyCode === 229`. Safari ends the composition first, so there only 229 reveals it.
- **Scroll:** follow new text only when within 48px of the bottom; force it on send; otherwise offer "jump to latest".
- **Motion:** gate transforms on reduced motion; keep opacity fades.
- **Markdown:** model output is untrusted. Use the project's existing renderer, never enable raw HTML, restrict link protocols.
