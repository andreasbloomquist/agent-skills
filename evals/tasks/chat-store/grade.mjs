import path from "node:path"; import { grade, server, sleep, RS, RF, TS, TC, TE } from "../../lib/sse.mjs";
const mk = m => { const s = server(); return [s, m.createChatStore({ url: "http://x/agent", threadId: "t", fetch: s.fetch })]; };
grade(path.join(process.argv[2], "chatStore.ts"), [
  [["send_shows_user_message", "status_running", "draft_is_all_text_so_far", "commit_on_end", "status_idle_after"], async m => {
    const [s, c] = mk(m); c.send("hello"); const r = await s.req(0); await r.push(RS); const st = c.getState();
    const out = { send_shows_user_message: st.messages.length === 1 && st.messages[0].text === "hello" && r.body.messages.length === 1, status_running: st.status === "running" };
    await r.push(TS("a")); const seen = []; for (const d of ["one ", "two ", "three"]) { await r.push(TC("a", d)); await sleep(10); seen.push(c.getState().draft?.text); }
    out.draft_is_all_text_so_far = seen.join("|") === "one |one two |one two three" && c.getState().messages.length === 1;
    await r.push(TE("a"), RF); await r.close(); const e = c.getState();
    out.commit_on_end = e.draft === null && e.messages.length === 2 && e.messages[1].text === "one two three" && e.messages[1].role === "assistant"; out.status_idle_after = e.status === "idle"; out._note = { seen, e }; return out; }],
  [["tool_running_until_result", "tool_done_on_result"], async m => {
    const [s, c] = mk(m); c.send("x"); const r = await s.req(0); await r.push(RS, { type: "TOOL_CALL_START", toolCallId: "k", toolCallName: "find" }, { type: "TOOL_CALL_ARGS", toolCallId: "k", delta: "{}" }, { type: "TOOL_CALL_END", toolCallId: "k" });
    const a = c.getState().tools.k; await r.push({ type: "TOOL_CALL_RESULT", messageId: "tm", toolCallId: "k", content: "ok" }); const b = c.getState().tools.k; await r.push(RF); await r.close();
    return { tool_running_until_result: a?.status === "running" && a.name === "find", tool_done_on_result: b?.status === "done" && b.name === "find" && c.getState().messages.length === 1, _note: { a, b } }; }],
  [["stop_status", "stop_cancels_request", "stop_discards_partial", "partial_not_resent"], async m => {
    const [s, c] = mk(m); const p = c.send("x"); const r = await s.req(0); await r.push(RS, TS("a"), TC("a", "par"), TC("a", "tial")); c.stop(); await Promise.race([p, sleep(500)]); await sleep(20); const st = c.getState();
    c.send("next"); const r2 = await s.req(1); const ids = r2.body.messages;
    return { stop_status: st.status === "stopped", stop_cancels_request: r.aborted, stop_discards_partial: st.draft === null && st.messages.length === 1, partial_not_resent: ids.length === 2 && ids.every(x => x.role === "user"), _note: { st, ids } }; }],
  [["http_error_status", "send_never_rejects", "retry_no_duplicate", "retry_recovers"], async (m, rej) => {
    const [s, c] = mk(m); s.failNext(500); const n0 = rej.length; const o = await Promise.race([c.send("x").then(() => "ok", e => "rej " + e), sleep(1500).then(() => "hung")]); await sleep(20); const st = c.getState();
    const p = c.retry(); const r = await s.req(1); const sent = r.body.messages.length; await r.push(RS, TS("a"), TC("a", "hi"), TE("a"), RF); await r.close(); await Promise.race([p, sleep(500)]); const e = c.getState();
    return { http_error_status: st.status === "error", send_never_rejects: o === "ok" && rej.length === n0, retry_no_duplicate: sent === 1 && e.messages.filter(x => x.role === "user").length === 1, retry_recovers: e.status === "idle" && e.messages.at(-1).text === "hi", _note: { o, st, e } }; }],
  [["server_error_status", "error_midstream_retry_clean"], async m => {
    const [s, c] = mk(m); const p = c.send("x"); const r = await s.req(0); await r.push(RS, TS("a"), TC("a", "half"), { type: "RUN_ERROR", message: "boom" }); await r.close(); await Promise.race([p, sleep(500)]); const st = c.getState();
    c.retry(); const r2 = await s.req(1); return { server_error_status: st.status === "error", error_midstream_retry_clean: r2.body.messages.filter(x => x.role === "user").length === 1 && !r2.body.messages.some(x => x.role === "assistant"), _note: { st, b: r2.body.messages } }; }],
  [["send_noop_while_running", "stable_snapshot", "new_snapshot_on_change"], async m => {
    const [s, c] = mk(m); let n = 0; c.subscribe(() => { n++; }); const s0 = c.getState(), same0 = s0 === c.getState(); c.send("x"); const r = await s.req(0); await r.push(RS, TS("a"), TC("a", "1")); const d1 = c.getState(); c.send("y"); await sleep(30);
    const noop = s.reqs.length === 1 && c.getState().messages.length === 1; await r.push(TC("a", "2")); const d2 = c.getState(); return { send_noop_while_running: noop, stable_snapshot: same0 && d2 === c.getState(), new_snapshot_on_change: d1 !== d2 && s0 !== d1 && n > 2 }; }],
]);
