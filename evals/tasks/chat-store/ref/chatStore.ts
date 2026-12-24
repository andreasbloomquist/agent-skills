import { HttpAgent, randomUUID } from "@ag-ui/client";
export type ChatState = { status: "idle" | "running" | "stopped" | "error"; messages: { id: string; role: "user" | "assistant"; text: string }[]; draft: { id: string; text: string } | null; tools: Record<string, { name: string; status: "running" | "done" }> };
export function createChatStore(o: { url: string; threadId: string; fetch: typeof fetch }) {
  const agent = new HttpAgent(o as any); let state: ChatState = { status: "idle", messages: [], draft: null, tools: {} }; const ls = new Set<() => void>(); let running = false, partial: string | null = null;
  const set = (p: Partial<ChatState>) => { state = { ...state, ...p }; ls.forEach(l => l()); };
  const drop = () => { if (partial) { const id = partial; partial = null; agent.setMessages(agent.messages.filter(m => m.id !== id)); } };
  agent.subscribe({
    onTextMessageStartEvent: ({ event }) => { partial = event.messageId; set({ draft: { id: event.messageId, text: "" } }); },
    onTextMessageContentEvent: ({ event, textMessageBuffer }) => set({ draft: { id: event.messageId, text: textMessageBuffer + event.delta } }),
    onTextMessageEndEvent: ({ event, textMessageBuffer }) => { partial = null; set({ draft: null, messages: [...state.messages, { id: event.messageId, role: "assistant", text: textMessageBuffer }] }); },
    onToolCallStartEvent: ({ event }) => set({ tools: { ...state.tools, [event.toolCallId]: { name: event.toolCallName, status: "running" } } }),
    onToolCallResultEvent: ({ event }) => set({ tools: { ...state.tools, [event.toolCallId]: { ...state.tools[event.toolCallId], status: "done" } } }),
    onRunErrorEvent: ({ event }) => set({ status: event.code === "abort" ? "stopped" : "error", draft: null }),
    onRunFailed: () => set({ status: "error", draft: null }),
    onRunFinishedEvent: () => set({ status: "idle" }),
  });
  const run = async () => { running = true; set({ status: "running" }); try { await agent.runAgent(); } catch { set({ status: "error", draft: null }); } finally { drop(); running = false; } };
  return { getState: () => state, subscribe: (l: () => void) => { ls.add(l); return () => { ls.delete(l); }; },
    async send(text: string) { if (running) return; const id = randomUUID(); agent.addMessage({ id, role: "user", content: text }); set({ messages: [...state.messages, { id, role: "user", text }] }); await run(); },
    stop() { agent.abortRun(); }, async retry() { if (!running) await run(); } };
}
