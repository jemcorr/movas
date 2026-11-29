// Runs in the pinned headless shell. It holds no state between runs: the server sends the plan, the page computes display
// lists, reports their hashes and text boxes, then draws only the chunks the server asks for.
import { Compositor, coveredBy, flatten, parseColor } from "./reelrt.js";
import { makeFilm } from "/programs/film.js";
import { scanFrame } from "./scan.js";
import { Motion } from "./motion.js";

const ws = new WebSocket(`ws://${location.host}/pipe`); ws.binaryType = "arraybuffer";
// What is said before the socket opens waits for it: the sender below can fail that early, and send() would throw.
const unsent = [];
const opened = new Promise((r) => (ws.onopen = () => { for (const s of unsent.splice(0)) ws.send(s); r(); }));
const say = (o) => { const s = JSON.stringify(o); if (ws.readyState === WebSocket.OPEN) ws.send(s); else unsent.push(s); };
// A program's console.log, info and warn reach the command's output as "page log:" lines: the first 200, 400 characters each.
{ let n = 0; for (const k of ["log", "info", "warn"]) { const orig = console[k].bind(console); console[k] = (...a) => { orig(...a); if (n++ < 200) say({ t: "log", msg: a.map((x) => typeof x === "string" ? x : (() => { try { return JSON.stringify(x); } catch { return String(x); } })()).join(" ").slice(0, 400) }); }; } }
// Pixels leave through a worker with a socket of its own (runtime/sender.js), in buffers it hands back once sent. This socket carries the rest.
const sender = new Worker("/runtime/sender.js", { type: "module" });
const spare = [];
sender.onmessage = (e) => { if (e.data instanceof ArrayBuffer) spare.push(new Uint8Array(e.data)); else say({ t: "error", msg: e.data?.error ?? "frame sender" }); };
sender.onerror = (e) => say({ t: "error", msg: `frame sender: ${e.message}` });
addEventListener("error", (e) => say({ t: "error", msg: `${e.message} @${e.filename}:${e.lineno}${e.error?.stack ? ` | ${e.error.stack}` : ""}` }));
addEventListener("unhandledrejection", (e) => say({ t: "error", msg: String(e.reason?.stack ?? e.reason) }));
// Network block: a refused request is reported, and the server fails the render and names the URL. Chrome's CSP refusals
// arrive as securitypolicyviolation events. A console error or warning that names a refusal is reported too.
const blocked = (msg) => say({ t: "blocked", msg });
addEventListener("securitypolicyviolation", (e) => blocked(`blocked network request: ${e.blockedURI || "(inline)"} by ${e.violatedDirective}`));
// The full URL as the program asked for it, since the CSP event carries only the origin of a cross-origin request.
const foreign = (u) => {
  let url; try { url = new URL(String(u), location.href); } catch { return null; }
  if (!/^(https?|wss?):$/.test(url.protocol) || url.host === location.host) return null;
  return url.href;
};
const realFetch = globalThis.fetch.bind(globalThis);
globalThis.fetch = (input, init) => { const u = foreign(input?.url ?? input); if (u) blocked(`blocked network request: ${u} (fetch)`); return realFetch(input, init); };
const realOpen = XMLHttpRequest.prototype.open;
XMLHttpRequest.prototype.open = function (m, u, ...rest) { const x = foreign(u); if (x) blocked(`blocked network request: ${x} (xhr)`); return realOpen.call(this, m, u, ...rest); };
const srcDesc = Object.getOwnPropertyDescriptor(HTMLImageElement.prototype, "src");
Object.defineProperty(HTMLImageElement.prototype, "src", { ...srcDesc, set(v) { const x = foreign(v); if (x) blocked(`blocked network request: ${x} (img)`); srcDesc.set.call(this, v); } });
for (const name of ["error", "warn"]) {
  const orig = console[name].bind(console);
  console[name] = (...a) => { const s = a.map((x) => String(x?.message ?? x)).join(" "); if (/Content Security Policy|Refused to|ERR_BLOCKED|ERR_NAME_NOT_RESOLVED/.test(s)) blocked(`blocked by console: ${s}`); orig(...a); };
}

// The common clocks and random sources are blocked in programs. This is not total: GL, bake and image-load state can still
// leak between frames, so ./movas purity is the determinism check.
const ban = (name) => () => { throw new Error(`${name} is not available to scene programs`); };
const realNow = performance.now.bind(performance);
Math.random = ban("Math.random"); Date.now = ban("Date.now"); performance.now = ban("performance.now");
crypto.getRandomValues = ban("crypto.getRandomValues"); crypto.randomUUID = ban("crypto.randomUUID");
// A Date of a given time stays available; the current time does not.
const RealDate = Date;
globalThis.Date = new Proxy(RealDate, {
  construct: (t, args) => { if (!args.length) throw new Error("new Date() with no time is not available to scene programs"); return new t(...args); },
  apply: () => { throw new Error("Date() is not available to scene programs"); },
});

const hash53 = (str, seed = 0) => { let h1 = 0xdeadbeef ^ seed, h2 = 0x41c6ce57 ^ seed; for (let i = 0; i < str.length; i++) { const c = str.charCodeAt(i); h1 = Math.imul(h1 ^ c, 2654435761); h2 = Math.imul(h2 ^ c, 1597334677); } h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909); h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909); return (4294967296 * (2097151 & h2) + (h1 >>> 0)).toString(36); };
const rx = []; let wake = null;
ws.onmessage = (e) => { rx.push(typeof e.data === "string" ? JSON.parse(e.data) : e.data); wake?.(); wake = null; };
const next = async () => { while (!rx.length) await new Promise((r) => (wake = r)); return rx.shift(); };
// Violation events are queued as tasks. A few turns let them land before the server is told the plan or the draw is done.
const settle = async () => { for (let i = 0; i < 5; i++) await new Promise((r) => setTimeout(r, 0)); };

await opened;
say({ t: "hello" });
const job = await next();
// Dead keys: each score line's kv is wrapped, so the plan can name the keys no program reads in any frame.
const kvReads = {}, kvEnum = new Set();
const watchKv = (key, kv) => {
  if (!kv || typeof kv !== "object") return kv;
  const seen = (kvReads[key] ??= new Set());
  return new Proxy(kv, {
    get(t, k, r) { if (typeof k === "string") seen.add(k); return Reflect.get(t, k, r); },
    has(t, k) { if (typeof k === "string") seen.add(k); return Reflect.has(t, k); },
    getOwnPropertyDescriptor(t, k) { if (typeof k === "string") seen.add(k); return Reflect.getOwnPropertyDescriptor(t, k); },
    ownKeys(t) { kvEnum.add(key); return Reflect.ownKeys(t); },
  });
};
const S = job.solved;
for (const sc of Object.values(S.film?.scenes ?? {})) for (const l of sc.lines ?? []) if (l.id && l.kv) l.kv = watchKv(`${sc.id}.${l.id}`, l.kv);
for (const t of S.texts ?? []) if (t.kv) t.kv = watchKv(t.at, t.kv);
for (const m of S.media ?? []) if (m.kv) m.kv = watchKv(m.id, m.kv);
for (const k of Object.keys(S.kvOf ?? {})) S.kvOf[k] = watchKv(k, S.kvOf[k]);
for (const [sid, ps] of Object.entries(S.panels ?? {})) for (const name of Object.keys(ps)) ps[name] = watchKv(`${sid}.${name}`, ps[name]);
// Every face in the public fonts/ folder, loaded before the first frame (render.ts lists them; /fonts.css declares them).
globalThis.__movasFonts = job.fonts ?? [];
await Promise.all(globalThis.__movasFonts.map((f) => document.fonts.load(`${f.style} ${f.weight} 50px "${f.family}"`)));
const fmt = { ...job.format, id: job.formatId };
const canvas = document.getElementById("g"); canvas.width = fmt.w; canvas.height = fmt.h;
const gl = canvas.getContext("webgl2", { antialias: false, alpha: false, depth: false, stencil: false, preserveDrawingBuffer: false, powerPreference: "high-performance" });
if (!gl) { say({ t: "error", msg: "no webgl2" }); throw new Error("no webgl2"); }
const dbg = gl.getExtension("WEBGL_debug_renderer_info");
const programs = {}; const extra = {};
// Which module installed each scene function (x:<scene>) and each GL program (p:<name>): the motion check names it.
const installedBy = {};
for (const url of job.modules ?? []) {
  const m = await import(url), x0 = { ...extra }, p0 = { ...programs };
  await m.install?.({ gl, programs, extra, solved: job.solved, fmt });
  for (const k in extra) if (extra[k] !== x0[k]) installedBy[`x:${k}`] = url;
  for (const k in programs) if (programs[k] !== p0[k]) installedBy[`p:${k}`] = url;
}
const comp = new Compositor(gl, fmt.w, fmt.h, programs, job.scale ?? 1);
const film = makeFilm(job.solved, comp, fmt, extra);
say({ t: "gl", renderer: dbg && gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL), version: gl.getParameter(gl.VERSION), readFormat: gl.getParameter(gl.IMPLEMENTATION_COLOR_READ_FORMAT) });

// ---------- Plan: lists, hashes, boxes. No pixels. ----------
const frames = []; for (const s of job.segments) for (let f = s.from; f < s.to; f++) frames.push(f);
const t0 = realNow();
const hashes = new Map(); const textStats = {}; const pairs = new Map(); const occl = {}; const offFrame = {};
const drawn = new Map();
const overflow = {}; const pxPrev = new Map();
// The first frame each text id shows at all, fading in or not: `sync.drawn` reads it against the id's cue.
const seen = {};
// Punch-group boxes in the frame where each punch lands, for the stability windows of `./movas windows`.
const landOf = new Map(); for (const [id, e] of Object.entries(S.events ?? {})) if (id.endsWith(".land")) landOf.set(id.slice(0, -5), e.frame);
const landBoxes = {};
// Every text op a frame draws, decor and id-less ones included. flatten() leaves those out, so the unregistered-text check reads them here.
const textOps = (list, op = 1, scene = null, out = []) => {
  for (const o of list) {
    if (!o) continue;
    const a = op * (o.opacity ?? 1);
    if (o.op === "group") textOps(o.children ?? [], o.filter?.brightness ? a * Math.min(1, o.filter.brightness) : a, o.scene ?? scene, out);
    else if (o.op === "text" || o.op === "words") out.push({ id: o.id ?? null, scene, decor: !!o.decor, text: String(o.text ?? (o.spans ?? []).map((s) => s.text ?? "").join("")), a });
    else if (o.op === "html") for (const r of comp.htmlMeasure(o)) if (r.vis > 0.05) out.push({ id: r.id, scene, decor: !!o.decor, text: r.text, a: a * r.a });
  }
  return out;
};
// A frame that draws nothing but background fills: the dead-air check reads this.
const drawsSomething = (list, op = 1) => list.some((o) => {
  if (!o) return false;
  const a = op * (o.opacity ?? 1);
  if (a <= 0.05) return false;
  return o.op === "group" ? drawsSomething(o.children ?? [], a) : o.op !== "fill" && o.op !== "shadow";
});
const deadAir = []; let emptyFrom = null;
const DEAD_MIN = Math.round(1.5 * job.solved.clock.fps); // Shorter gaps read as a beat.
// A flat frame: the last opaque op that covers the whole frame (a fill, or a full-frame rect, decor or not) has nothing visible after it.
// Ops under a transform or a clip never count as a cover: their reach is not the frame. Returns the state after the list.
const flatAfter = (list, op = 1, plain = true, st = false) => {
  for (const o of list) {
    if (!o) continue;
    const a = op * (o.opacity ?? 1);
    if (o.op === "group") { st = flatAfter(o.children ?? [], o.filter?.brightness ? a * Math.min(1, o.filter.brightness) : a, plain && !o.m && !o.clip && !o.filter, st); continue; }
    const cover = plain && !o.m && a >= 0.99 && !o.screen && (o.op === "fill" ? (o.stops ?? [[0, o.color]]).every(([, c]) => parseColor(c)[3] >= 0.99)
      : o.op === "rect" && o.x <= 0 && o.y <= 0 && o.x + o.w >= fmt.w && o.y + o.h >= fmt.h && parseColor(o.color)[3] >= 0.99 && !(o.r > 0) && !(o.radii ?? []).some((r) => r > 0));
    // A fill that does not cover (a vignette, a wash, a flash) shades the frame and adds no picture, as in drawsSomething.
    if (cover) st = true; else if (a > 0.05 && o.op !== "fill") st = false;
  }
  return st;
};
// Runs of flat frames, with whether a non-flat frame bounds each side and how many text ids show on both sides. Gaps: per text id, absent then back within 1 s.
const blank = []; let flatRun = null, prevIds = null, prevF = null, fi = -1;
const gaps = []; const GAP_MAX = Math.round(job.solved.clock.fps);
for (const f of frames) {
  fi++;
  const list = film.frame(f);
  const j = JSON.stringify(list);
  let salt = ""; for (const k in job.programHash) if (j.includes(`"program":"${k}"`)) salt += job.programHash[k];
  hashes.set(f, hash53(j + salt));
  if (job.checks !== false) {
    if (drawsSomething(list)) { if (emptyFrom !== null && f - emptyFrom >= DEAD_MIN) deadAir.push({ first: emptyFrom, n: f - emptyFrom }); emptyFrom = null; } else if (emptyFrom === null) emptyFrom = f;
    for (const t of textOps(list)) {
      if (t.id && t.a > 0.01 && t.text.trim() && !(seen[t.id] <= f)) seen[t.id] = f;
      if (t.a < 0.5 || !t.text.trim()) continue;
      const k = JSON.stringify([t.id, t.scene, t.decor, t.text]);
      const d = drawn.get(k) ?? { id: t.id, scene: t.scene, decor: t.decor, text: t.text, first: f, last: f, frames: 0 };
      d.last = f; d.frames++; drawn.set(k, d);
    }
    const items = flatten(list, comp);
    for (const it of items) if (it.k === "text" && /\.g\d+$/.test(it.id)) { const eid = it.id.replace(/\.g\d+$/, ""); if (landOf.get(eid) === f) landBoxes[it.id] = { frame: f, box: it.box.map((v) => Math.round(v * 100) / 100) }; }
    const texts = [], seenNow = {};
    items.forEach((it, idx) => {
      if (it.k !== "text" || it.a < 0.5 || it.vis < 0.05) return;
      const s = (textStats[it.id] ??= { id: it.id, text: it.text, scene: it.scene, first: f, last: f, frames: 0, full: 0, clipped: 0, covered: 0, off: 0, minPx: 1e9, maxPx: 0, margin: 1e9 });
      if (s.lastI !== undefined && fi - s.lastI > 1 && fi - s.lastI - 1 <= GAP_MAX && f - s.last === fi - s.lastI) gaps.push({ id: it.id, first: s.last + 1, n: f - s.last - 1 });
      s.lastI = fi; s.last = f; s.frames++; s.minPx = Math.min(s.minPx, it.px); s.maxPx = Math.max(s.maxPx, it.px);
      const [x0, y0, x1, y1] = it.box;
      // Only once the text has come in: a slam-in overshoots the frame for a frame or two while it is still fading up.
      const off = it.a >= 0.9 && (x0 < -2 || y0 < -2 || x1 > fmt.w + 2 || y1 > fmt.h + 2);
      if (off) { s.off++; (offFrame[it.id] ??= []).push(f); }
      if (it.vis < 0.98) s.clipped++;
      let cover = null;
      for (let k = idx + 1; k < items.length; k++) {
        const o = items[k]; if (o.k !== "rect" || !o.id) continue;
        if (o.box[0] > x1 || o.box[2] < x0 || o.box[1] > y1 || o.box[3] < y0) continue;
        const share = coveredBy(it, o);
        if (share > 0.05) { cover = { by: o.id, share, transition: o.scene !== it.scene }; break; }
      }
      if (cover) { s.covered++; const e = (occl[it.id] ??= { by: cover.by, frames: [], maxShare: 0, transition: cover.transition }); e.frames.push(f); e.maxShare = Math.max(e.maxShare, cover.share); }
      if (!off && !cover && it.vis >= 0.98 && it.a >= 0.9) { s.full++; s.margin = Math.min(s.margin, x0, y0, fmt.w - x1, fmt.h - y1); s.rest ??= [Math.round(x0), Math.round(y0), Math.round(x1), Math.round(y1)]; }
      // Text against its container: the last plate drawn before it in the same list that is smaller than a quarter of the frame,
      // holds the text's centre and anchor and is at least as tall. Only on frames where the text keeps last frame's size: a pop overshoots for a few frames.
      // Keyed by the id's nth draw in the frame, so lines that share an id each compare with themselves.
      const nth = (seenNow[it.id] = (seenNow[it.id] ?? -1) + 1), pk = `${it.id}#${nth}`, pp = pxPrev.get(pk);
      const still = pp?.[0] === fi - 1 && Math.abs(pp[1] - it.px) < 0.01;
      pxPrev.set(pk, [fi, it.px]);
      if (still && it.a >= 0.9) {
        const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
        const [ax, ay] = it.anchor;
        for (let k = idx - 1; k >= 0; k--) {
          const p = items[k]; if (p.k !== "plate") continue;
          const [px0, py0, px1, py1] = p.box;
          // A container shares the text's list and holds its anchor too: a mark behind a later word of a left-set line does neither.
          if (p.grp !== it.grp || ax < px0 || ax > px1 || ay < py0 || ay > py1) continue;
          if ((px1 - px0) * (py1 - py0) >= fmt.w * fmt.h / 4 || cx < px0 || cx > px1 || cy < py0 || cy > py1 || py1 - py0 < y1 - y0) continue;
          const over = [px0 - x0, py0 - y0, x1 - px1, y1 - py1];
          if (over.some((v) => v > 4)) {
            const e = (overflow[it.id] ??= { n: 0, first: f, last: f, worst: 0 });
            e.n++; e.last = f;
            const w = Math.max(...over);
            if (w > e.worst) Object.assign(e, { worst: w, over: over.map(Math.round), plate: p.box.map(Math.round), box: it.box.map(Math.round), px: Math.round(it.px * 10) / 10, at: f });
          }
          break;
        }
      }
      texts.push(it);
    });
    for (let a = 0; a < texts.length; a++) for (let b = a + 1; b < texts.length; b++) {
      const A = texts[a], B = texts[b]; if (A.id === B.id) continue;
      const ix = Math.min(A.box[2], B.box[2]) - Math.max(A.box[0], B.box[0]), iy = Math.min(A.box[3], B.box[3]) - Math.max(A.box[1], B.box[1]);
      if (ix > 4 && iy > 4) { const k = `${A.id} x ${B.id}`; const e = pairs.get(k) ?? { a: A.id, b: B.id, frames: 0, first: f, transition: A.scene !== B.scene }; e.frames++; pairs.set(k, e); }
    }
    const ids = new Set(texts.map((t) => t.id)), near = prevF === f - 1;
    if (flatRun && !near) { blank.push(flatRun); flatRun = null; }
    if (flatAfter(list)) { if (flatRun) flatRun.n++; else flatRun = { first: f, n: 1, before: near && prevIds !== null, after: false, vanish: 0, ids: near ? prevIds : null }; prevIds = null; }
    else { if (flatRun) { flatRun.after = true; flatRun.vanish = flatRun.ids ? [...flatRun.ids].filter((id) => ids.has(id)).length : 0; blank.push(flatRun); flatRun = null; } prevIds = ids; }
    prevF = f;
  }
}
if (flatRun) blank.push(flatRun);
for (const b of blank) delete b.ids;
for (const s of Object.values(textStats)) delete s.lastI;
if (emptyFrom !== null && frames.length && frames[frames.length - 1] + 1 - emptyFrom >= DEAD_MIN) deadAir.push({ first: emptyFrom, n: frames[frames.length - 1] + 1 - emptyFrom });
const planMs = realNow() - t0;
// Motion: steps and spikes per element, tracked over runs of frames between scene starts. A run whose frames hash as a run
// in the base the server sends (runs of earlier passes) keeps those events, so a note pays only for the scenes it changed.
// It reads lists again and changes nothing, so the hashes and the pixels stay as they are.
let motion = null;
if (job.checks !== false && job.motion) {
  const m0 = realNow();
  const scenes = [...(S.scenes ?? [])].sort((a, b) => a.startFrame - b.startFrame), starts = new Set(scenes.map((s) => s.startFrame));
  const sceneAt = (f) => { let id = null; for (const s of scenes) if (f >= s.startFrame && f < s.endFrame) id = s.id; return id; };
  const runs = []; let run = null;
  for (const f of frames) { if (!run || starts.has(f) || f !== run.to) { run = { from: f, to: f + 1 }; runs.push(run); } else run.to = f + 1; }
  // The module that draws a scene's group: its own scene function, else its program, else the tool's blocking in film.js.
  const programOf = new Map(scenes.map((s) => [s.id, s.program]));
  const drawers = new Map();
  const drawer = (sc) => {
    if (sc === null) return null;
    let d = drawers.get(sc);
    if (d === undefined) drawers.set(sc, d = installedBy[`x:${sc}`] ?? installedBy[`p:${programOf.get(sc)}`] ?? "/programs/film.js");
    return d;
  };
  const base = job.motionBase ?? {};
  motion = { runs: [], ms: 0, scanMs: 0, hookMs: 0, items: 0, hookItems: 0, tracked: 0, reused: 0 };
  for (const r of runs) {
    const parts = [fmt.id, fmt.w, fmt.h];
    for (let f = r.from; f < r.to; f++) parts.push(hashes.get(f), sceneAt(f));
    const h = hash53(parts.join("|")), kept = base[h];
    if (kept) { motion.reused++; motion.runs.push({ from: r.from, n: r.to - r.from, h, tracked: false, ev: kept.ev, blind: kept.blind, hooked: kept.hooked }); continue; }
    const mo = new Motion({ W: fmt.w, H: fmt.h, programs, comp, now: realNow, sceneAt, drawer, installedBy });
    for (let f = r.from; f < r.to; f++) mo.frame(f, film.frame(f));
    motion.tracked++;
    for (const k of ["scanMs", "hookMs", "items", "hookItems"]) motion[k] += mo[k];
    motion.runs.push({ from: r.from, n: r.to - r.from, h, tracked: true, ms: Math.round(mo.ms), hookMs: Math.round(mo.hookMs), ev: mo.events.map((e) => ({ ...e, f: e.f - r.from })), blind: [...mo.blind], hooked: [...mo.hooked] });
  }
  motion.ms = realNow() - m0;
}
// `./movas film` reads the list frame by frame. This pass draws nothing and stays out of the plan time and the hashes.
if (job.scan) { let batch = []; for (const f of frames) { batch.push([f, scanFrame(film.frame(f), comp)]); if (batch.length >= 120) { say({ t: "scan", rows: batch }); batch = []; await settle(); } } if (batch.length) say({ t: "scan", rows: batch }); }
const list = frames.map((f) => hashes.get(f));
await settle();
say({ t: "plan", kvReads: Object.fromEntries(Object.entries(kvReads).map(([k, s]) => [k, [...s]])), kvEnum: [...kvEnum], planMs, frames, hashes: list, checks: { texts: Object.values(textStats), collisions: [...pairs.values()], occluded: occl, offFrame: Object.fromEntries(Object.entries(offFrame).map(([k, v]) => [k, { n: v.length, first: v[0] }])), drawn: [...drawn.values()], landBoxes, overflow, deadAir, blank, gaps, seen, ...(motion ? { motion } : {}) }, bakes: comp.bakes });

// ---------- Draw only what is missing. ----------
const need = await next();
let drawMs = 0, readMs = 0, sendMs = 0, waitMs = 0, inflight = 0; const loop0 = realNow(); const WINDOW = job.window ?? 6;
const mc = new MessageChannel(); let mcWake = null; mc.port1.onmessage = () => { mcWake?.(); mcWake = null; };
const yieldTask = () => new Promise((r) => { mcWake = r; mc.port2.postMessage(0); });
// Each frame is read into a buffer of its own, which moves to the sender and comes back once sent.
const frameBuf = () => spare.pop() ?? new Uint8Array(comp.pack.length);
const emit = async (px, a0) => { sender.postMessage(px.buffer, [px.buffer]); const s0 = realNow(); sendMs += s0 - a0; if (++inflight >= WINDOW) { const ack = await next(); if (ack.t !== "ack") throw new Error("protocol"); inflight--; waitMs += realNow() - s0; } };
const ring = []; const RING = 6;
for (const c of need.chunks) {
  for (const f of c.frames) {
    const a = realNow(); const dl = film.frame(f); await comp.preload(dl); comp.frame(dl); const b = realNow();
    ring.push(comp.startRead()); readMs += realNow() - b; drawMs += b - a;
    if (ring.length > RING) { const r0 = realNow(); const px = await comp.finishRead(ring.shift(), yieldTask, frameBuf()); const r1 = realNow(); readMs += r1 - r0; await emit(px, r1); }
  }
}
while (ring.length) { const px = await comp.finishRead(ring.shift(), yieldTask, frameBuf()); await emit(px, realNow()); }
while (inflight > 0) { await next(); inflight--; }
await settle();
say({ t: "done", drawMs, readMs, sendMs, waitMs, loopMs: realNow() - loop0, drawCalls: comp.drawCalls, bakes: comp.bakes });
