import { useEffect, useLayoutEffect, useRef, useState } from "react"; import { type HttpAgent, randomUUID } from "@ag-ui/client";
export function Chat({ agent }: { agent: HttpAgent }) {
  const [log, setLog] = useState<any[]>([]), [draft, setDraft] = useState<any>(null), [run, setRun] = useState("idle"), [text, setText] = useState(""); const sc = useRef<HTMLDivElement>(null), stick = useRef(true), ta = useRef<HTMLTextAreaElement>(null), busy = useRef(false);
  useEffect(() => { const s = agent.subscribe({ onMessagesChanged: ({ messages }) => setLog([...messages]), onTextMessageStartEvent: ({ event }) => setDraft({ id: event.messageId, text: "" }), onTextMessageContentEvent: ({ event, textMessageBuffer }) => setDraft({ id: event.messageId, text: textMessageBuffer + event.delta }), onTextMessageEndEvent: () => setDraft(null), onRunErrorEvent: ({ event }) => setRun(event.code === "abort" ? "stopped" : "error"), onRunFinishedEvent: () => setRun("idle") }); return () => s.unsubscribe(); }, [agent]);
  useLayoutEffect(() => { if (stick.current && sc.current) sc.current.scrollTop = sc.current.scrollHeight - sc.current.clientHeight; });
  const go = async () => { busy.current = true; setRun("running"); try { await agent.runAgent(); } catch { setRun("error"); } finally { busy.current = false; setDraft(null); } };
  const send = () => { if (busy.current || !text.trim()) return; agent.addMessage({ id: randomUUID(), role: "user", content: text }); setLog([...agent.messages]); setText(""); stick.current = true; ta.current?.focus(); void go(); };
  const shown = log.filter(m => m.id !== draft?.id && (m.role === "user" || m.role === "assistant") && m.content);
  return <section><div data-testid="scroller" tabIndex={0} ref={sc} style={{ overflowY: "auto" }} onScroll={e => { const t = e.currentTarget; stick.current = t.scrollHeight - t.scrollTop - t.clientHeight <= 48; }}>
    <div role="log" aria-live="polite" aria-relevant="additions">{shown.map(m => <div key={m.id}>{m.content}</div>)}</div>{draft && <div>{draft.text}</div>}</div>
    <div role="status">{run === "stopped" ? "Stopped" : run === "error" ? "Something went wrong" : ""}</div>{run === "error" && <button onClick={() => { ta.current?.focus(); void go(); }}>Retry</button>}
    <textarea ref={ta} aria-label="Message" value={text} onChange={e => setText(e.target.value)} onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(); } }} />
    {run === "running" ? <button onClick={() => { agent.abortRun(); ta.current?.focus(); }}>Stop</button> : <button onClick={send}>Send</button>}</section>;
}
