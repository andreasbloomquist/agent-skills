// Shared by the UI graders: bundles the submission, mocks the AG-UI server.
import { createRequire } from "node:module"; import path from "node:path"; import os from "node:os"; import { mkdtempSync, writeFileSync } from "node:fs";
export const envDir = path.resolve(process.env.JS_ENV); export const require = createRequire(path.join(envDir, "x.js"));
export const sleep = ms => new Promise(r => setTimeout(r, ms));
export async function load(file) {
  const out = path.join(mkdtempSync(path.join(os.tmpdir(), "g-")), "b.cjs");
  await require("esbuild").build({ entryPoints: [file], bundle: true, format: "cjs", platform: "node", outfile: out, jsx: "automatic", nodePaths: [path.join(envDir, "node_modules")], external: ["react", "react-dom", "react-dom/*", "react/*", "@ag-ui/client"], logLevel: "silent" });
  const M = require("node:module"), orig = M._resolveFilename;
  M._resolveFilename = function (r, ...a) { try { return orig.call(this, r, ...a); } catch (e) { return require.resolve(r); } };
  return require(out);
}
export const RS = { type: "RUN_STARTED", threadId: "t", runId: "r" }, RF = { type: "RUN_FINISHED", threadId: "t", runId: "r" };
export const TS = id => ({ type: "TEXT_MESSAGE_START", messageId: id, role: "assistant" }), TC = (id, d) => ({ type: "TEXT_MESSAGE_CONTENT", messageId: id, delta: d }), TE = id => ({ type: "TEXT_MESSAGE_END", messageId: id });
// Server whose stream the test drives by hand: await srv.next() -> {push, close, body}
export function server() {
  const reqs = [], waiters = []; let statuses = [];
  const enc = new TextEncoder();
  const fetch = async (_u, init) => {
    const st = statuses.shift() ?? 200, rec = { body: JSON.parse(init.body), aborted: false };
    if (st !== 200) { reqs.push(rec); waiters.shift()?.(rec); return new Response("upstream exploded", { status: st }); }
    let c; const body = new ReadableStream({ start(x) { c = x; } });
    init.signal?.addEventListener("abort", () => { rec.aborted = true; try { c.error(new DOMException("Aborted", "AbortError")); } catch {} });
    rec.push = async (...ev) => { for (const e of ev) { c.enqueue(enc.encode(`data: ${JSON.stringify(e)}\n\n`)); await sleep(12); } }; rec.close = async () => { try { c.close(); } catch {} await sleep(25); };
    reqs.push(rec); waiters.shift()?.(rec); return new Response(body, { status: 200, headers: { "content-type": "text/event-stream" } });
  };
  return { fetch, reqs, failNext: (...s) => { statuses = s; }, req: async i => { for (let n = 0; n < 60 && !reqs[i]; n++) await sleep(10); if (!reqs[i]) throw new Error("no request " + i); await sleep(10); return reqs[i]; } };
}
export async function grade(file, groups) {
  const rejections = []; process.on("unhandledRejection", e => rejections.push(String(e))); process.on("uncaughtException", e => rejections.push(String(e)));
  console.error = console.warn = console.log = () => {}; const checks = {}, notes = {}; let mod;
  try { mod = await load(file); } catch (e) { notes.import = String(e).slice(0, 400); }
  for (const [names, fn] of groups) {
    for (const n of names) checks[n] = false; if (!mod) continue;
    try { const r = await Promise.race([fn(mod, rejections), sleep(8000).then(() => { throw new Error("timeout"); })]); for (const n of names) checks[n] = !!r[n]; if (r._note) notes[names[0]] = JSON.stringify(r._note).slice(0, 400); }
    catch (e) { notes[names[0]] = String(e).slice(0, 400); }
  }
  process.stdout.write("\n" + JSON.stringify({ checks, notes }) + "\n", () => process.exit(0));
}
