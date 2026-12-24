Write `Chat.tsx`: the chat component of our web app. React 19, TypeScript, `@ag-ui/client` 1.0.0. No other dependencies, no CSS files.

```ts
import type { HttpAgent } from "@ag-ui/client";
export function Chat({ agent }: { agent: HttpAgent }): JSX.Element
```

- A message list inside a scrollable element with `data-testid="scroller"`, and a composer: a `<textarea>` with a button named "Send".
- Enter sends, Shift+Enter inserts a newline. Many of our users type Japanese.
- Replies appear on screen as they stream.
- While a reply is running, the user can keep typing the next message, "Send" gives way to a button named "Stop", and Enter does not send.
- Stopping shows "Stopped". A failure, whether of the HTTP request or reported by the server, shows "Something went wrong" and a button named "Retry" that runs the turn again.
- The list follows new text as long as the user is at the bottom. If they have scrolled up to read, it stays where it is.
- Fully usable by keyboard. Screen-reader users hear each finished reply once, in full, and don't hear it word by word as it streams.
