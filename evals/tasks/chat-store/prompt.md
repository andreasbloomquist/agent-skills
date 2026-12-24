Write `chatStore.ts`: the framework-free state layer of our streaming chat UI, on top of `HttpAgent` from `@ag-ui/client` 1.0.0.

```ts
export type ChatState = {
  status: "idle" | "running" | "stopped" | "error";
  messages: { id: string; role: "user" | "assistant"; text: string }[]; // finished messages only
  draft: { id: string; text: string } | null;                           // the reply being streamed
  tools: Record<string, { name: string; status: "running" | "done" }>;  // by tool call id
};
export function createChatStore(opts: { url: string; threadId: string; fetch: typeof fetch }): {
  getState(): ChatState;
  subscribe(listener: () => void): () => void;
  send(text: string): Promise<void>;
  stop(): void;
  retry(): Promise<void>;
};
```

`opts.fetch` is passed to `HttpAgent`. Behaviour:

- While a reply streams, `draft.text` is all the text received so far. When the reply is complete it moves to `messages` and `draft` becomes `null`.
- A tool is `"done"` once its result has arrived, not before.
- `stop()` cancels the run: status becomes `"stopped"`, the unfinished reply is discarded, and the server never sees it in later requests.
- A failed run, whether the HTTP request fails or the server reports an error, gives status `"error"`. `retry()` runs the turn again without duplicating the user's message, on screen or in what is sent to the server.
- `send()` does nothing while a run is in progress. `send()` and `retry()` never reject.
- It is used with `useSyncExternalStore`, so `getState()` returns the same object until something changes and a new one when it does.
