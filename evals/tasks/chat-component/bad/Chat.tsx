import { useEffect, useRef, useState } from "react"; import type { HttpAgent } from "@ag-ui/client";
export function Chat({ agent }: { agent: HttpAgent }) {
  const [log, setLog] = useState<any[]>([]), [err, setErr] = useState(false), [busy, setBusy] = useState(false), [text, setText] = useState(""); const end = useRef<HTMLDivElement>(null);
  useEffect(() => { const s = agent.subscribe({ onMessagesChanged: ({ messages }) => setLog([...messages]), onRunErrorEvent: () => setErr(true) }); return () => s.unsubscribe(); }, [agent]);
  useEffect(() => { end.current?.scrollIntoView(); }, [log]);
  const send = () => { agent.addMessage({ id: String(Math.random()), role: "user", content: text }); setText(""); setBusy(true); agent.runAgent().then(() => setBusy(false)); };
  return <div><div data-testid="scroller" aria-live="polite">{log.map(m => <p key={m.id}>{m.content}</p>)}<div ref={end} /></div>{err && <p>Something went wrong</p>}
    <textarea disabled={busy} value={text} onChange={e => setText(e.target.value)} onKeyDown={e => { if (e.key === "Enter") send(); }} />{busy ? <button onClick={() => agent.abortRun()}>Stop</button> : <button onClick={send}>Send</button>}</div>;
}
