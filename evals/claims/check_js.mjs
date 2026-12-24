// Executable fact-check of the @ag-ui/client claims in skills/chat-ui-patterns and skills/ag-ui-protocol.
// Usage: node evals/claims/check_js.mjs <dir containing node_modules/@ag-ui/client> [--json]
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
import path from "node:path";
const dir = path.resolve(process.argv[2]);
const require = createRequire(path.join(dir, "x.js"));
const { HttpAgent } = require("@ag-ui/client");
const ver = JSON.parse(readFileSync(path.join(dir, "node_modules/@ag-ui/client/package.json"))).version;
const enc = new TextEncoder();
const S = { type: "RUN_STARTED", threadId: "t", runId: "r" }, F = { type: "RUN_FINISHED", threadId: "t", runId: "r" };
const START = { type: "TEXT_MESSAGE_START", messageId: "a1", role: "assistant" };
const C = d => ({ type: "TEXT_MESSAGE_CONTENT", messageId: "a1", delta: d }), END = { type: "TEXT_MESSAGE_END", messageId: "a1" };
const sleep = ms => new Promise(r => setTimeout(r, ms));
function mk(events, { hang = false, status = 200, noResponse = false } = {}) {
  const bodies = [];
  const fetch = async (_u, init) => {
    bodies.push(JSON.parse(init.body));
    if (noResponse) return new Promise((_, rej) => init.signal?.addEventListener("abort", () => rej(new DOMException("Aborted", "AbortError"))));
    if (status !== 200) return new Response("nope", { status });
    return new Response(new ReadableStream({
      async start(c) {
        init.signal?.addEventListener("abort", () => { try { c.error(new DOMException("Aborted", "AbortError")); } catch {} });
        for (const e of events) { c.enqueue(enc.encode(`data: ${JSON.stringify(e)}\n\n`)); await sleep(2); }
        if (!hang) c.close();
      } }), { status: 200, headers: { "content-type": "text/event-stream" } });
  };
  const agent = new HttpAgent({ url: "http://x/y", threadId: "t", fetch });
  agent.addMessage({ id: "u1", role: "user", content: "hi" });
  return { agent, bodies };
}
const checks = [];
const claim = (skill, text, fn) => checks.push([skill, text, fn]);
const UI = "chat-ui-patterns", AG = "ag-ui-protocol";
const settle = p => Promise.race([p.then(() => "resolved", e => "rejected: " + e?.message), sleep(1500).then(() => "HUNG")]);

claim(UI, "abortRun(): onRunErrorEvent fires with code 'abort'", async () => {
  const { agent } = mk([S, START, C("par")], { hang: true }); const seen = [];
  agent.subscribe({ onRunErrorEvent: ({ event }) => { seen.push("error:" + event.code); }, onRunFailed: ({ error }) => { seen.push("failed:" + error?.name); }, onRunFinishedEvent: () => { seen.push("finished"); }, onRunFinalized: () => { seen.push("finalized"); } });
  const p = agent.runAgent(); await sleep(120); agent.abortRun(); const o = await settle(p);
  return [seen.includes("error:abort"), `${seen} | runAgent ${o}`]; });
claim(UI, "abortRun(): runAgent() resolves, does not reject", async () => {
  const { agent } = mk([S, START, C("par")], { hang: true });
  const p = agent.runAgent(); await sleep(120); agent.abortRun(); const o = await settle(p); return [o === "resolved", o]; });
claim(UI, "abortRun() before the server answers: onRunFailed with AbortError, no onRunErrorEvent, runAgent resolves", async () => {
  const { agent } = mk([], { noResponse: true }); const seen = [];
  agent.subscribe({ onRunErrorEvent: ({ event }) => { seen.push("error:" + event.code); }, onRunFailed: ({ error }) => { seen.push("failed:" + error?.name); } });
  const p = agent.runAgent(); await sleep(120); agent.abortRun(); const o = await settle(p); return [seen.join() === "failed:AbortError" && o === "resolved", `${seen} | ${o}`]; });
claim(UI, "stream closes early: only onRunFinalized fires", async () => {
  const { agent } = mk([S, START, C("a")]); const seen = [];
  agent.subscribe({ onRunErrorEvent: () => { seen.push("error"); }, onRunFailed: () => { seen.push("failed"); }, onRunFinishedEvent: () => { seen.push("finished"); }, onRunFinalized: () => { seen.push("finalized"); } });
  await settle(agent.runAgent()); return [seen.join() === "finalized", String(seen)]; });
claim(UI, "onTextMessageEndEvent has the full text; onMessagesChanged is up to date on every delta", async () => {
  const { agent } = mk([S, START, C("a"), C("b"), END, F]); let end; const mc = [];
  agent.subscribe({ onTextMessageEndEvent: ({ textMessageBuffer }) => { end = textMessageBuffer; }, onMessagesChanged: ({ messages }) => { mc.push(messages.at(-1).content); } });
  await settle(agent.runAgent()); return [end === "ab" && mc.includes("a") && mc.includes("ab"), `${end} ${JSON.stringify(mc)}`]; });
claim(UI, "partial assistant message stays in agent.messages and is re-sent next run", async () => {
  const { agent, bodies } = mk([S, START, C("par")], { hang: true });
  const p = agent.runAgent(); await sleep(120); agent.abortRun(); await settle(p);
  const p2 = agent.runAgent(); await sleep(30); agent.abortRun(); await settle(p2);
  return [bodies[1]?.messages.some(m => m.content === "par"), JSON.stringify(bodies[1]?.messages)]; });
claim(UI, "textMessageBuffer in onTextMessageContentEvent excludes the current delta", async () => {
  const { agent } = mk([S, START, C("a"), C("b"), C("c"), END, F]); const b = [];
  agent.subscribe({ onTextMessageContentEvent: ({ textMessageBuffer }) => { b.push(textMessageBuffer); } });
  await settle(agent.runAgent()); return [b.join() === ",a,ab", JSON.stringify(b)]; });
claim(UI, "assistant message is pushed to agent.messages on TEXT_MESSAGE_START", async () => {
  const { agent } = mk([S, START], { hang: true }); const p = agent.runAgent(); await sleep(120);
  const r = agent.messages.some(m => m.id === "a1"); agent.abortRun(); await settle(p); return [r, ""]; });
claim(UI, "onRunFinishedEvent: outcome is a string, pendingToolCallIds is top-level", async () => {
  const { agent } = mk([S, { type: "TOOL_CALL_START", toolCallId: "tc", toolCallName: "x" }, { type: "TOOL_CALL_ARGS", toolCallId: "tc", delta: "{}" }, { type: "TOOL_CALL_END", toolCallId: "tc" }, F]); let g;
  agent.subscribe({ onRunFinishedEvent: p => { g = { outcome: p.outcome, pendingToolCallIds: p.pendingToolCallIds }; } });
  await settle(agent.runAgent()); return [g?.outcome === "success" && g?.pendingToolCallIds?.[0] === "tc", JSON.stringify(g)]; });
claim(UI, "HTTP 500 reaches onRunFailed", async () => {
  const { agent } = mk([], { status: 500 }); const seen = [];
  agent.subscribe({ onRunFailed: () => { seen.push("failed"); }, onRunErrorEvent: ({ event }) => { seen.push("error:" + event.code); } });
  const o = await settle(agent.runAgent()); return [seen.includes("failed"), `${seen} | runAgent ${o}`]; });
claim(UI, "runAgent() rejects on an HTTP error, so it must be caught", async () => {
  const { agent } = mk([], { status: 500 }); const o = await settle(agent.runAgent()); return [o.startsWith("rejected"), o]; });
claim(UI, "onMessagesChanged fires per token while streaming", async () => {
  const { agent } = mk([S, START, C("a"), C("b"), C("c"), END, F]); let n = 0;
  agent.subscribe({ onMessagesChanged: () => { n++; } }); await settle(agent.runAgent()); return [n >= 3, `fired ${n}x`]; });
claim(AG, "client re-sends entire history each run", async () => {
  const { agent, bodies } = mk([S, START, C("a"), END, F]); await settle(agent.runAgent());
  agent.addMessage({ id: "u2", role: "user", content: "again" }); await settle(agent.runAgent());
  return [bodies[1].messages.map(m => m.id).join() === "u1,a1,u2", bodies[1].messages.map(m => m.id).join()]; });
claim(AG, "CUSTOM payload arrives via onCustomEvent as event.value", async () => {
  const { agent } = mk([S, { type: "CUSTOM", name: "panel_state", value: { rows: [1] } }, F]); let v;
  agent.subscribe({ onCustomEvent: ({ event }) => { v = event.value; } }); await settle(agent.runAgent()); return [v?.rows?.[0] === 1, JSON.stringify(v)]; });

process.on("unhandledRejection", () => {});
const err = console.error; console.error = () => {}; console.warn = () => {};
const out = [];
for (const [skill, text, fn] of checks) {   // sequential: the abort checks are timing-sensitive
  try { const [ok, d] = await fn(); out.push({ skill, claim: text, status: ok ? "PASS" : "FAIL", detail: d }); }
  catch (e) { out.push({ skill, claim: text, status: "ERROR", detail: String(e) }); }
}
if (process.argv.includes("--json")) console.log(JSON.stringify(out, null, 1));
else { console.log("@ag-ui/client", ver); for (const r of out) console.log(r.status.padEnd(5), r.skill.padEnd(17), r.claim, r.detail ? `\n        ${r.detail}` : ""); }
process.exit(0);
