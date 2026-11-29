// movas render: compiles the score, opens the pinned shell on a local page, gets display-list hashes back with no pixels,
// draws only frames whose chunk is not cached, encodes closed-GOP chunks, and concatenates. No npm, no Remotion.
// Deno flags make the suite's own network rule real: only 127.0.0.1 is reachable.
//   deno run --allow-net=127.0.0.1 --allow-read --allow-write=<work> --allow-run=ffmpeg,ffprobe,<shell> --allow-env runtime/render.ts ...
import { compilerKeys, loadFilm, solve } from "../tool/movas.ts";
import { HashCache, unreadKeys } from "../tool/ops.ts";
import { joinChunks } from "./concat.ts";
import { facesOf, fontCss } from "./fonts.ts";
import { at, type Level, mixKey, putLevel } from "./mix.ts";

const args = Object.fromEntries(Deno.args.filter((a) => a.startsWith("--")).map((a) => { const m = /^--([^=]+)(?:=(.*))?$/.exec(a)!; return [m[1], m[2] ?? "1"]; }));
const HERE = new URL("..", import.meta.url).pathname.replace(/\/$/, "");
// The film's root: its score in film/, its own programs in film/programs. The launcher sets MOVAS_FILM.
const ROOT = Deno.env.get("MOVAS_FILM") ?? HERE;
const PUBLIC = args.public ?? Deno.env.get("MOVAS_PUBLIC") ?? "";
if (!PUBLIC) { console.error("MOVAS_PUBLIC is not set. Add MOVAS_PUBLIC=<folder holding fonts/ and sfx/> to .movasrc."); Deno.exit(2); }
const SHELL = args.shell ?? Deno.env.get("MOVAS_SHELL") ?? "";
if (!SHELL) { console.error("MOVAS_SHELL is not set. Add MOVAS_SHELL=<path of the headless shell binary> to .movasrc."); Deno.exit(2); }
// The shell and ffmpeg builds join every chunk's key: a new build can draw or encode other pixels from the same display lists.
const buildIds = Promise.all([[SHELL, "--version"], ["ffmpeg", "-version"]].map(async ([c, a]) => { try { const o = await new Deno.Command(c, { args: [a], stdout: "piped", stderr: "null" }).output(); return new TextDecoder().decode(o.stdout).split("\n")[0].trim(); } catch { return `unknown:${c}`; } })).then((v) => v.join("|"));
const THREE = Deno.env.get("MOVAS_THREE") ?? ""; // The three.js package folder. Only a film that imports three needs it.
const WORK = args.work ?? `${ROOT}/.work`;
const PORT = parseInt(args.port ?? "3517");
const filmDir = args.film ? (args.film.startsWith("/") ? args.film : `${Deno.cwd()}/${args.film}`) : `${ROOT}/film`;
const preview = "preview" in args, scale = parseFloat(args.scale ?? (preview ? "0.5" : "1"));
// Default: x264 ultrafast crf 10, the fastest full render and the highest quality measured (docs/perf-gap/REPORT.md). --final: veryfast crf 13, H.264 High, about a fifth of the default's video bytes, luma above and chroma slightly below the old medium crf 16, for the file you ship.
const final = "final" in args;
const preset = args.preset ?? (preview ? "veryfast" : final ? "veryfast" : "ultrafast"), crf = args.crf ?? (preview ? "24" : final ? "13" : "10"), threads = args.threads ?? "3", maxEnc = parseInt(args.encoders ?? "6");
// Each frame is queued on its chunk's ffmpeg stdin and acked at once, with at most --feedq frames (default 60, ~187 MB at 1080x1920) not yet written.
const FEEDQ = parseInt(args.feedq ?? "60"), inq: Promise<void>[] = [];
// --hashonly draws and hashes raw frames (into --pixhash) with no encoder, cache write, concat or audio: purity's renders.
const HASHONLY = "hashonly" in args;
const PROGRESS = "progress" in args; // a "progress:" line on stderr at the start and every 10 s of drawing
if (HASHONLY && !("pixhash" in args && "nocache" in args)) { console.error("--hashonly needs --pixhash and --nocache"); Deno.exit(2); }
// --shuffle=<seed> draws the chunks in a seeded random order on one page, so each chunk follows a history the forward order
// never gives it: purity's test for state that leaks across chunk starts. Only for --hashonly, whose hashes are by frame.
const SHUFFLE = args.shuffle === undefined ? null : parseInt(args.shuffle);
if (SHUFFLE !== null && (!HASHONLY || !Number.isFinite(SHUFFLE))) { console.error("--shuffle=<seed> needs --hashonly and a number"); Deno.exit(2); }
// --firsts=<f0,f1,...> --group=<k>, with --shuffle: purity's fresh-page renders. The chunk holding firsts[j] belongs to group j,
// every other chunk to a group drawn from the seed, so the groups split the film. Group k's page draws its own first chunk
// first, then the rest of its chunks in shuffled order.
const FIRSTS: number[] | null = args.firsts ? args.firsts.split(",").map(Number) : null, GROUP = parseInt(args.group ?? "-1");
if (FIRSTS && (SHUFFLE === null || !(GROUP >= 0 && GROUP < FIRSTS.length))) { console.error("--firsts needs --shuffle and --group=<k> below its count"); Deno.exit(2); }
const mulberry = (seed: number) => { let a = seed >>> 0; return () => { a = (a + 0x6d2b79f5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; };
const CHUNK = parseInt(args.chunk ?? "30"), outPath = args.out ?? `${WORK}/out/${preview ? "preview" : "master"}.mp4`;
const t = { start: performance.now() } as Record<string, number>;
const lap = (k: string) => { t[k] = performance.now() - t.start; };
// MOVAS_TRACE names a file inside the work directory. Each render appends its stage times there. It never stops a render.
const TRACE = Deno.env.get("MOVAS_TRACE");
const traceOut = (mode: string, extra: Record<string, unknown> = {}) => {
  if (!TRACE) return;
  const o: Record<string, unknown> = { step: "render.ts", mode, ...extra };
  for (const k of Object.keys(t)) if (k !== "start") o[k] = Math.round(t[k]);
  o.end = Math.round(performance.now() - t.start);
  try { Deno.writeTextFileSync(TRACE, JSON.stringify(o) + "\n", { append: true }); } catch { /* ignored */ }
};
// Frame numbers as merged [from, to) ranges, to exclusive: the redrawn spans that the summary reports as drawnRanges.
const mergeFrames = (frames: number[]): [number, number][] => {
  const out: [number, number][] = [];
  for (const f of [...frames].sort((a, b) => a - b)) {
    const last = out[out.length - 1];
    if (last && f <= last[1]) last[1] = Math.max(last[1], f + 1);
    else out.push([f, f + 1]);
  }
  return out;
};

// ---------- compile ----------
const film = await loadFilm(filmDir);
const solved: any = solve(film, PUBLIC);
const errs = solved.problems.filter((p: any) => p.level === "error");
if (errs.length) { for (const e of errs) console.error(`error ${e.code} ${e.loc ? `${e.loc.file}:${e.loc.line} ` : ""}${e.msg}`); if (!("force" in args)) Deno.exit(2); }
lap("compile");
const formatId = args.format ?? film.defaultFormat, format = film.formats[formatId];
if (!format) throw new Error(`no format ${formatId}`);
const scenesSorted = [...solved.scenes].sort((a: any, b: any) => a.startFrame - b.startFrame);

// Frames: whole film, chosen scenes, a range, or single stills.
let segments: { from: number; to: number }[] = [{ from: 0, to: solved.durationFrames }];
if (args.scenes) segments = args.scenes.split(",").map((id: string) => { const s = solved.scenes.find((x: any) => x.id === id); return { from: s.startFrame, to: s.endFrame }; });
if (args.range) { const [a, b] = args.range.split("-").map(Number); segments = [{ from: a, to: b }]; }
const stills: number[] | null = args.stills ? args.stills.split(",").map(Number) : null;
if (stills) segments = stills.map((f) => ({ from: f, to: f + 1 }));
// A plan pass that also draws one frame after it (--planOnly --still=F --stillOut=dir): one browser launch for both.
const STILL: number | null = "planOnly" in args && args.still !== undefined && !stills ? Number(args.still) : null;

// Chunks start on scene starts plus multiples of 30, so a scene that only moves keeps its cached frames.
const boundaries = new Set<number>([0, solved.durationFrames]);
scenesSorted.forEach((s: any, i: number) => { const next = scenesSorted[i + 1]?.startFrame ?? solved.durationFrames; for (let f = s.startFrame; f < next; f += CHUNK) boundaries.add(f); });
const bounds = [...boundaries].sort((a, b) => a - b);

// ---------- static server ----------
const MIME: Record<string, string> = { html: "text/html", js: "text/javascript", json: "application/json", woff2: "font/woff2", glb: "model/gltf-binary", png: "image/png", jpg: "image/jpeg", wasm: "application/wasm" };
// Two sockets: /pipe carries the protocol, /frames the pixels, from the page's sender worker.
const sockets: Record<string, ((s: WebSocket) => void) | null> = { "/pipe": null, "/frames": null };
const early: { path: string; ws: WebSocket; msgs: MessageEvent[] }[] = [];
// Network block, the page side: the page may load only from its own origin and talk on its own websocket.
const CSP = "default-src 'self' 'unsafe-inline' 'unsafe-eval' blob: data:; connect-src 'self' ws://127.0.0.1:*";
// A program URL resolves to the film's own programs first, then to the tool's. The film's programs are the root's, since a
// temp copy of the score has none; --programs=<film dir> takes them from that dir instead, as a saved version checked out
// beside the working one holds its own.
const OWN = args.programs ?? `${ROOT}/film`;
const programFile = (p: string) => { const own = `${OWN}${p}`; try { Deno.statSync(own); return own; } catch { return `${HERE}${p}`; } };
const files = (p: string) => p.split("/").includes("..") ? null : p.startsWith("/frames/") ? `${WORK}${p}` : p.startsWith("/runtime/") ? `${HERE}${p}` : p.startsWith("/programs/") ? programFile(p) : p.startsWith("/fonts/") ? `${PUBLIC}${p}` : p.startsWith("/assets/") ? at({ root: PUBLIC, alt: ROOT }, p.slice(8)) : p.startsWith("/three/") ? (THREE ? `${THREE}${p.slice(6)}` : null) : null;
let pageLoaded = false;
// Every font file in the public fonts/ folder becomes a face, named from its file name (runtime/fonts.ts). A text that
// asks for a weight the folder has draws that weight, not the nearest one the page happened to load.
const FONTS = (() => { try { return facesOf([...Deno.readDirSync(`${PUBLIC}/fonts`)].filter((e) => e.isFile).map((e) => e.name)); } catch { return []; } })();
const FONT_CSS = fontCss(FONTS);
const handler = async (req: Request) => {
  const u = new URL(req.url);
  if (u.pathname === "/") pageLoaded = true;
  if (u.pathname in sockets) {
    const { socket, response } = Deno.upgradeWebSocket(req, { idleTimeout: 0 });
    const handler = sockets[u.pathname];
    if (handler) handler(socket);
    else { const e = { path: u.pathname, ws: socket, msgs: [] as MessageEvent[] }; socket.binaryType = "arraybuffer"; socket.onmessage = (m) => e.msgs.push(m); early.push(e); }
    return response;
  }
  if (u.pathname === "/fonts.css") return new Response(FONT_CSS, { headers: { "content-type": "text/css", "cache-control": "no-store", "content-security-policy": CSP } });
  if (u.pathname === "/") return new Response(await Deno.readFile(`${HERE}/runtime/page.html`), { headers: { "content-type": "text/html", "content-security-policy": CSP } });
  const f = files(decodeURIComponent(u.pathname));
  if (!f && u.pathname.startsWith("/three/")) console.error("MOVAS_THREE is not set. Add MOVAS_THREE=<the three package folder> to .movasrc: a program imports three.");
  if (!f) return new Response("no", { status: 404 });
  // The policy goes on every file too: a worker script runs under its own response's policy, not the page's.
  try { return new Response(await Deno.readFile(f), { headers: { "content-type": MIME[f.split(".").pop()!] ?? "application/octet-stream", "cache-control": "no-store", "content-security-policy": CSP } }); } catch { return new Response("missing", { status: 404 }); }
};
// A port another render holds falls back to a free one: two films may render at once.
let server: Deno.HttpServer<Deno.NetAddr>;
// Chromium refuses to load from these ports (net/base/port_util.cc, kRestrictedPorts), so a page there never starts.
const UNSAFE = new Set([1, 7, 9, 11, 13, 15, 17, 19, 20, 21, 22, 23, 25, 37, 42, 43, 53, 69, 77, 79, 87, 95, 101, 102, 103, 104, 109, 110, 111, 113, 115, 117, 119, 123, 135, 137, 139, 143, 161, 179, 389, 427, 465, 512, 513, 514, 515, 526, 530, 531, 532, 540, 548, 554, 556, 563, 587, 601, 636, 989, 990, 993, 995, 1719, 1720, 1723, 2049, 3659, 4045, 4190, 5060, 5061, 6000, 6566, 6665, 6666, 6667, 6668, 6669, 6679, 6697, 10080]);
if (UNSAFE.has(PORT)) { server = Deno.serve({ port: 0, hostname: "127.0.0.1", onListen() {} }, handler); console.error(`port ${PORT} is one the browser refuses; serving on ${server.addr.port}. Set another MOVAS_PORT in .movasrc.`); }
else try { server = Deno.serve({ port: PORT, hostname: "127.0.0.1", onListen() {} }, handler); } catch (e) {
  if (!(e instanceof Deno.errors.AddrInUse)) throw e;
  server = Deno.serve({ port: 0, hostname: "127.0.0.1", onListen() {} }, handler);
  console.error(`port ${PORT} is in use; serving on ${server.addr.port}`);
}
const BOUND = server.addr.port;

// ---------- shell ----------
// One profile per port, since `do` draws its still beside the preview.
// A fallback port takes the first free fallback slot, so fallbacks reuse a few profiles instead of one per random port.
// The slot's lock is a directory (mkdir is atomic); unload frees it, and a lock older than an hour is from a run that crashed.
let profile = `${WORK}/shell-profile-${PORT}`;
if (BOUND !== PORT) {
  for (let k = 0; ; k++) {
    const lock = `${WORK}/shell-profile-${PORT}-fb${k}.lock`;
    try { Deno.mkdirSync(lock); } catch {
      try { if (Date.now() - (Deno.statSync(lock).mtime?.getTime() ?? 0) < 3600e3) continue; Deno.removeSync(lock); Deno.mkdirSync(lock); } catch { continue; }
    }
    profile = `${WORK}/shell-profile-${PORT}-fb${k}`;
    // unload covers Deno.exit; error and unhandledrejection cover a crash, so only SIGKILL leaves a stale lock.
    const free = () => { try { shell.kill("SIGKILL"); } catch { /* gone */ } try { Deno.removeSync(lock); } catch { /* gone */ } };
    for (const ev of ["unload", "error", "unhandledrejection"]) globalThis.addEventListener(ev, free);
    break;
  }
}
await Deno.mkdir(profile, { recursive: true });
const shell = new Deno.Command(SHELL, { args: ["--use-angle=metal", `--window-size=${format.w},${format.h}`, "--force-device-scale-factor=1", "--hide-scrollbars", "--no-first-run", "--disable-gpu-vsync", "--disable-accelerated-2d-canvas", "--disable-frame-rate-limit", "--disable-background-timer-throttling", "--disable-renderer-backgrounding", `--user-data-dir=${profile}`, "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1", `http://127.0.0.1:${BOUND}/`], stdout: "null", stderr: "piped" }).spawn();
// The shell's last words, kept for a failure message; the pipe is always drained so the shell never blocks on it.
let shellErr = "";
(async () => { const d = new TextDecoder(); for await (const c of shell.stderr) shellErr = (shellErr + d.decode(c)).slice(-1500); })().catch(() => {});
// A shell that exits or never loads the page fails the render now, with its reason, instead of at the 600 s timeout.
shell.status.then((st) => { if (!pageLoaded) { console.error(`the browser exited (code ${st.code}) before it loaded the page. MOVAS_SHELL=${SHELL}\n${shellErr.trim()}`); Deno.exit(3); } });
Deno.unrefTimer(setTimeout(() => { if (!pageLoaded) { console.error(`the browser did not load the page in 90 s (port ${BOUND}). MOVAS_SHELL=${SHELL}\n${shellErr.trim()}`); Deno.exit(3); } }, 90_000));

// ---------- source hash: anything that can change pixels without changing a list ----------
const sha = async (b: BufferSource) => [...new Uint8Array(await crypto.subtle.digest("SHA-256", b))].map((x) => x.toString(16).padStart(2, "0")).join("");

// ---------- audio, started here ----------
// The mix is a pure function of the sound rows, the clip files and these options. The same inputs reuse the same file, so a note that moves no sound does not mix again.
// A miss mixes in a worker thread, started once the page has its job: it runs beside the page's plan, after the shell's start-up
// and before the encoders need the cores. Only the mux waits for it.
const hasAudio = !HASHONLY && !("noaudio" in args) && !args.scenes && !args.range && !stills && !("planOnly" in args);
const audioOut = `${WORK}/audio.m4a`;
const startAudio = async () => {
  if (!hasAudio) return { ms: 0, hit: false, samples: 0, level: null };
  const a0 = performance.now();
  const f32 = `${WORK}/mix.f32`;
  const mixOpts = { root: PUBLIC, alt: ROOT, cache: `${WORK}/clips`, music: film.music, sfxGain: parseFloat(args.sfxgain ?? String(film.sfxGain)), duckFloor: film.duck?.gain ?? 0.6, release: 8, capFrames: 90 };
  const sized = await Promise.all([...new Set([...solved.sfx.map((r: any) => r.file), film.music?.file].filter(Boolean))].sort().map(async (f) => `${f}:${await sha(await Deno.readFile(at(mixOpts, f)))}`));
  const audioKey = (await sha(new TextEncoder().encode(JSON.stringify({ sfx: solved.sfx, ducks: solved.ducks, duckSpans: solved.duckSpans ?? [], clock: solved.clock, trim: solved.trimBeats, n: solved.durationFrames, o: { ...mixOpts, root: "", alt: "", cache: "" }, preview, sized, mix: await sha(await Deno.readFile(`${HERE}/runtime/mix.ts`)) })))).slice(0, 24);
  const keptAudio = `${WORK}/audio-cache/${audioKey}.m4a`;
  const samples = Math.round(solved.durationFrames * (48000 / (solved.clock.fps ?? 30)));
  // The float sum's level, kept by the mix's own key: `report` and `do` read it for the score that made it.
  const levelPath = `${WORK}/mix-level/${await mixKey(solved, mixOpts)}.json`;
  try {
    await Deno.copyFile(keptAudio, audioOut);
    let level: Level | null = null; try { level = JSON.parse(await Deno.readTextFile(levelPath)); } catch { /* none kept */ }
    return { ms: performance.now() - a0, hit: true, samples, level };
  } catch { /* mix below */ }
  const w = new Worker(new URL("./audio_worker.ts", import.meta.url).href, { type: "module" });
  let level: Level | null = null;
  try {
    const r: any = await new Promise((resolve, reject) => {
      w.onmessage = (e) => resolve(e.data); w.onerror = (e) => { e.preventDefault(); reject(new Error(`audio worker: ${e.message}`)); };
      w.postMessage({ solved, mixOpts, f32, out: audioOut, bitrate: preview ? "128k" : "320k", samples });
    });
    if (!r.ok) throw new Error(r.error);
    level = r.level; await putLevel(levelPath, r.level);
  } finally { w.terminate(); }
  // Into the cache by rename, so a render stopped mid-copy never leaves a short file under a good key.
  await Deno.mkdir(`${WORK}/audio-cache`, { recursive: true });
  await Deno.copyFile(audioOut, `${keptAudio}.tmp`); await Deno.rename(`${keptAudio}.tmp`, keptAudio);
  return { ms: performance.now() - a0, hit: false, samples, level };
};
let audioTask: ReturnType<typeof startAudio> | null = null;
const audioStart = () => { if (!audioTask) { audioTask = startAudio(); audioTask.catch(() => {}); } }; // awaited before the mux, which reports any failure
// Lists hash what scene code decides. Only the compositor and GL programs can change pixels without changing a list.
const hashFiles = async (files: string[]) => { let acc = ""; for (const f of files.sort()) acc += await sha(await Deno.readFile(f)); return (await sha(new TextEncoder().encode(acc))).slice(0, 16); };
const runtimeKey = await hashFiles([`${HERE}/runtime/reelrt.js`, `${HERE}/runtime/canvas-defaults.js`, `${HERE}/runtime/page.html`, `${HERE}/runtime/page.js`, `${HERE}/runtime/fonts.ts`, programFile("/programs/lib.js")]);
// Both program roots. A folder in the film's own programs replaces one of the same name in the tool's. Names run in descending order on every file system: a frame that holds two GL programs hashes both, in this order.
const PROGRAM_ROOTS = [`${HERE}/programs`, `${OWN}/programs`];
const dirsOf = async (root: string) => { const out: string[] = []; try { for await (const e of Deno.readDir(root)) if (e.isDirectory) out.push(e.name); } catch { /* a tree may have only one root */ } return out; };
// A program's hash covers every .js file under its folder and every module those files import, transitively (relative
// specifiers and /programs/ paths; bare and remote specifiers are not program code). Hashing only the folder's top-level
// files missed helpers in subfolders and shared modules, so an edit there changed pixels under an unchanged key.
const jsUnder = async (dir: string): Promise<string[]> => {
  const out: string[] = [];
  try { for await (const e of Deno.readDir(dir)) { const p = `${dir}/${e.name}`; if (e.isDirectory) out.push(...await jsUnder(p)); else if (e.name.endsWith(".js")) out.push(p); } } catch { /* absent */ }
  return out;
};
const IMPORT_RE = /\b(?:import|export)\s[^;]*?\bfrom\s*["']([^"']+)["']|\bimport\s*\(\s*["']([^"']+)["']\s*\)|\bimport\s*["']([^"']+)["']/g;
const resolveImport = (spec: string, from: string): string | null => {
  if (spec.startsWith("./") || spec.startsWith("../")) { const u = new URL(spec, `file://${from}`); return decodeURIComponent(u.pathname); }
  if (spec.startsWith("/programs/")) return programFile(spec);
  if (spec.startsWith("/runtime/")) return `${HERE}${spec}`;
  return null;
};
const withImports = async (start: string[]) => {
  const seen = new Set<string>(), todo = [...start];
  while (todo.length) {
    const f = todo.pop()!; if (seen.has(f)) continue;
    let src: string; try { src = await Deno.readTextFile(f); } catch { continue; }
    seen.add(f);
    for (const m of src.matchAll(IMPORT_RE)) { const r = resolveImport(m[1] ?? m[2] ?? m[3], f); if (r && !seen.has(r)) todo.push(r); }
  }
  return [...seen];
};
const programHash: Record<string, string> = {};
for (const root of PROGRAM_ROOTS) for (const name of (await dirsOf(root)).sort().reverse()) {
  if (name === "scenes" || name === "formats") continue;
  const fl = await withImports(await jsUnder(`${root}/${name}`));
  if (fl.length) programHash[name] = await hashFiles(fl);
}
// Scene modules can draw pixels themselves (a GL context of their own, canvases baked into images), not only emit display
// lists, so their code and everything it imports joins every chunk's key. An edit to scene code redraws the whole film.
const sceneKey = await hashFiles(await withImports((await Promise.all(PROGRAM_ROOTS.map((r) => jsUnder(`${r}/scenes`)))).flat()));
const encKey = (await sha(new TextEncoder().encode(`${runtimeKey}|${await buildIds}|${formatId}|${scale}|${preset}|${crf}|${CHUNK}|${film.fps}|${threads}`))).slice(0, 16);
const cacheDir = `${WORK}/cache/${formatId}-${scale}-${preset}-${crf}`; await Deno.mkdir(cacheDir, { recursive: true });
// Cache key completeness: the page's fonts and every clip, image and model the score names join the chunk key by content
// hash. A warm hash cache costs one stat per file. The GL renderer joins the key at plan time, once the page reports it.
const hc = new HashCache(`${WORK}/sha-cache.json`);
const contentOf = async (p: string) => { try { return await hc.of(p); } catch { return `missing:${p}`; } };
const fontUrls = FONTS.map((f) => f.url).sort();
const fontKey = (await sha(new TextEncoder().encode((await Promise.all(fontUrls.map((u) => contentOf(`${PUBLIC}${u}`)))).join(",")))).slice(0, 16);
const mediaFiles = [...new Set([...solved.media.filter((m: any) => m.verb === "clip").map((m: any) => m.file), ...film.assets.filter((a: any) => a.kv.file && a.kv.kind !== "music").map((a: any) => a.kv.file)])].sort() as string[];
const mediaKey = (await sha(new TextEncoder().encode((await Promise.all(mediaFiles.map((f) => contentOf(at({ root: PUBLIC, alt: ROOT }, f))))).join(",")))).slice(0, 16);
hc.save();
const keyBase = (await sha(new TextEncoder().encode(`${encKey}|${fontKey}|${mediaKey}|${sceneKey}`))).slice(0, 16);

// Every program directory with an install.js and every scene module joins the film unless --modules names a subset.
const moduleSet = new Set<string>();
for (const root of PROGRAM_ROOTS) for (const name of await dirsOf(root)) {
  if (name === "formats") continue;
  if (name === "scenes") { for await (const g of Deno.readDir(`${root}/scenes`)) if (g.name.endsWith(".js")) moduleSet.add(`/programs/scenes/${g.name}`); continue; }
  try { await Deno.stat(`${root}/${name}/install.js`); moduleSet.add(`/programs/${name}/install.js`); } catch { /* not a module */ }
}
for (const name of film.uses ?? []) { try { await Deno.stat(`${HERE}/programs/formats/${name}.js`); moduleSet.add(`/programs/formats/${name}.js`); } catch { /* a pack with no drawing */ } }
const autoModules = [...moduleSet].sort();
// The motion check runs in plan-only passes (and with --motion), not in scan passes. --motionBase names a JSON file of
// motion runs, { motion: { runs } }: a run that hashes the same keeps its events. It only saves work, so no key holds it.
const motionOn = !("nomotion" in args) && ("motion" in args || ("planOnly" in args && !args.scanOut));
let motionBase: Record<string, unknown> = {};
if (motionOn && args.motionBase) {
  try { for (const r of JSON.parse(Deno.readTextFileSync(args.motionBase)).motion?.runs ?? []) motionBase[r.h] = { ev: r.ev, blind: r.blind, hooked: r.hooked }; } catch { motionBase = {}; }
}
// ---------- protocol ----------
const tw = Math.round((format.w * scale) / 2) * 2, th = Math.round((format.h * scale) / 2) * 2;
const finish = (code = 0) => { try { shell.kill("SIGKILL"); } catch { /* gone */ } server.shutdown(); if (code) Deno.exit(code); };
const failTimer = setTimeout(() => { console.error("page did not answer"); finish(3); }, parseInt(args.timeout ?? "600") * 1000);

// Each encoder reads its raw frames from a loopback TCP connection, not from a stdin pipe. A macOS pipe moves at most 64 KB a
// step, so a 3.1 MB frame cost about 50 write and read wakeups on each side; a socket with a 4 MB receive buffer takes it in a
// few. Same frames, same encoder arguments. The writer is a promise: frames queue on it while ffmpeg starts and connects.
const encoder = (out: string) => {
  const l = Deno.listen({ hostname: "127.0.0.1", port: 0 });
  const c = new Deno.Command("ffmpeg", { args: ["-v", "error", "-nostdin", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", `${tw}x${th}`, "-r", String(film.fps), "-i", `tcp://127.0.0.1:${(l.addr as Deno.NetAddr).port}?recv_buffer_size=4194304`, "-vf", "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv", ...(preset === "vt" ? ["-c:v", "h264_videotoolbox", "-q:v", crf, "-allow_sw", "0", "-g", String(CHUNK), "-profile:v", "high", "-bsf:v", "filter_units=remove_types=6"] : ["-c:v", "libx264", "-preset", preset, "-crf", crf, "-g", String(CHUNK), "-keyint_min", String(CHUNK), "-sc_threshold", "0", "-threads", threads]), "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv", "-an", out], stdin: "null", stdout: "null", stderr: "piped" }).spawn();
  // An ffmpeg that exits before it connects fails the render with its own words, instead of leaving accept() waiting.
  let connected = false;
  const died = c.status.then(async (st) => { if (!connected) throw new Error(`the encoder exited (code ${st.code}) before it connected: ${new TextDecoder().decode((await c.output()).stderr).trim()}`); return new Promise<never>(() => {}); });
  const writer = (async () => { try { const conn = await Promise.race([l.accept(), died]); connected = true; conn.setNoDelay(true); return conn.writable.getWriter(); } finally { l.close(); } })();
  writer.catch(() => {}); // the frame writes and close() report a failure
  return { child: c, writer };
};

let plan: any = null, report: any = {};
const blocked: string[] = [], renames: [string, string][] = []; // Chunks land in the cache only after the run is known to be clean.
lap("keys");
const result = await new Promise<any>((resolve, reject) => {
  let ctl: WebSocket | null = null; // the protocol socket: acks go back on it
  let chunks: { id: string; frames: number[]; path: string }[] = [], ci = 0, fi = 0;
  let cur: { child: Deno.ChildProcess; writer: Promise<WritableStreamDefaultWriter<Uint8Array>>; tmp: string; path: string } | null = null;
  const running: Promise<void>[] = []; let frameCount = 0, lastTick = performance.now(); const pixHashes: Record<number, string> = {};
  const open = async () => {
    while (running.length >= maxEnc) await Promise.race(running);
    const c = chunks[ci], tmp = `${c.path}.tmp.mp4`, { child, writer } = encoder(tmp);
    cur = { child, writer, tmp, path: c.path };
  };
  const close = () => {
    const k = cur!; cur = null;
    const p: Promise<void> = (async () => {
      await (await k.writer).close();
      const st = await k.child.output(); if (!st.success) throw new Error(new TextDecoder().decode(st.stderr));
      renames.push([k.tmp, k.path]);
    })().finally(() => { running.splice(running.indexOf(p), 1); });
    running.push(p);
  };
  let chain: Promise<void> = Promise.resolve();
  // One frame's pixels, in the order the page drew them: into the open chunk's encoder, then an ack on the protocol socket.
  const onFrame = (buf: Uint8Array<ArrayBuffer>) => {
    chain = chain.then(async () => {
      if (!cur && !HASHONLY) await open();
      if ("pixhash" in args) pixHashes[chunks[ci].frames[fi]] = (await sha(buf)).slice(0, 16);
      if (!HASHONLY) { while (inq.length >= FEEDQ) await inq.shift(); const wp = cur!.writer.then((w) => w.write(buf)); wp.catch(reject); inq.push(wp); }
      frameCount++;
      if (PROGRESS && performance.now() - lastTick >= 10_000) { lastTick = performance.now(); console.error(`progress: ${frameCount} of ${report.framesDrawn} frames drawn, ${((lastTick - t.start) / 1000).toFixed(0)} s`); }
      fi++; if (fi >= chunks[ci].frames.length) { if (!HASHONLY) close(); fi = 0; ci++; }
      ctl!.send('{"t":"ack"}');
    }).catch(reject);
  };
  // Frames arrive as deltas from the page's sender (runtime/sender.js): frame length, block size, a flag byte a block, then the
  // flagged blocks. Each frame is rebuilt whole from the frame before it, in arrival order, before it goes anywhere.
  let last: Uint8Array<ArrayBuffer> | null = null;
  const undelta = (m: Uint8Array<ArrayBuffer>) => {
    const dv = new DataView(m.buffer, m.byteOffset, m.byteLength), n = dv.getUint32(0, true), B = dv.getUint32(4, true), nb = Math.ceil(n / B);
    const out = new Uint8Array(n), base = last && last.length === n ? last : null;
    let o = 8 + nb;
    for (let k = 0; k < nb; k++) {
      const a = k * B, len = Math.min(B, n - a);
      if (m[8 + k]) { out.set(m.subarray(o, o + len), a); o += len; }
      else if (base) out.set(base.subarray(a, a + len), a);
      else throw new Error("protocol: a delta frame with no frame before it");
    }
    if (o !== m.length) throw new Error("protocol: a delta frame of the wrong length");
    last = out; return out;
  };
  sockets["/frames"] = (fs) => {
    fs.binaryType = "arraybuffer";
    fs.onmessage = (e) => { if (typeof e.data === "string") { reject(new Error("protocol: text on the frame socket")); return; } let f: Uint8Array<ArrayBuffer>; try { f = undelta(new Uint8Array(e.data)); } catch (err) { reject(err); return; } onFrame(f); };
    // Frames stop if this socket goes; without this the render would wait for the page until the timeout. After a finished render it is a no-op.
    fs.onclose = () => reject(new Error("the frame socket closed"));
  };
  sockets["/pipe"] = (ws) => {
    ctl = ws; ws.binaryType = "arraybuffer";
    ws.onmessage = (e) => {
      if (typeof e.data !== "string") { reject(new Error("protocol: pixels on the protocol socket")); return; }
      const m = JSON.parse(e.data);
      if (m.t === "hello") {
        lap("hello");
        ws.send(JSON.stringify({ t: "job", solved, fonts: FONTS, format, formatId, scale, segments, checks: !("nochecks" in args) && !stills, programHash, scan: !!args.scanOut, motion: motionOn, motionBase, window: parseInt(args.window ?? "12"), modules: args.modules !== undefined ? args.modules.split(",").filter(Boolean) : autoModules })); audioStart();
      } else if (m.t === "gl") report.gl = m;
      else if (m.t === "blocked") blocked.push(m.msg);
      else if (m.t === "log") console.log(`page log: ${m.msg}`);
      else if (m.t === "error") reject(new Error([m.msg, ...new Set(blocked)].join("\n")));
      else if (m.t === "scan") { for (const [f, items] of m.rows) Deno.writeTextFileSync(args.scanOut, JSON.stringify([f, items]) + "\n", { append: true }); }
      else if (m.t === "plan") {
        if (blocked.length) { reject(new Error(`render stopped, network blocked: ${blocked.join("; ")}`)); return; }
        lap("plan"); plan = m; report.planMs = m.planMs;
        m.checks.deadKeys = unreadKeys(solved.film, m.kvReads ?? {}, m.kvEnum ?? [], compilerKeys());
        if (args.planOut) Deno.writeTextFileSync(args.planOut, JSON.stringify({ frames: m.frames, hashes: m.hashes, planMs: m.planMs }));
        if ("planOnly" in args && args.checksOut) Deno.writeTextFileSync(args.checksOut, JSON.stringify(m.checks));
        if ("planOnly" in args && STILL === null) { console.log(JSON.stringify({ frames: m.frames.length, planMs: m.planMs })); traceOut("plan", { planMs: Math.round(m.planMs) }); try { shell.kill("SIGKILL"); } catch { /* gone */ } Deno.exit(0); }
        const byFrame = new Map<number, string>(m.frames.map((f: number, i: number) => [f, m.hashes[i]]));
        const need: any[] = [], all: any[] = [], seen = new Set<string>();
        (async () => {
          const shots = stills ?? (STILL !== null ? [STILL] : null);
          if (shots) { for (const f of shots) need.push({ frames: [f] }); chunks = shots.map((f) => ({ id: `still${f}`, frames: [f], path: `${WORK}/stills/${f}.h264.mp4` })); await Deno.mkdir(`${WORK}/stills`, { recursive: true }); ws.send(JSON.stringify({ t: "need", chunks: need })); return; }
          for (let b = 0; b < bounds.length - 1; b++) {
            const frames: number[] = []; for (let f = bounds[b]; f < bounds[b + 1]; f++) if (byFrame.has(f)) frames.push(f);
            if (!frames.length) continue;
            const id = (await sha(new TextEncoder().encode(`${keyBase}|${report.gl?.renderer ?? ""}|${frames.map((f) => byFrame.get(f)).join(",")}`))).slice(0, 32);
            const path = `${cacheDir}/${id}.mp4`; const chunk = { id, frames, path };
            all.push(chunk);
            if (seen.has(id)) continue; seen.add(id); // Identical frames share one chunk file.
            try { if ("nocache" in args) throw 0; await Deno.stat(path); } catch { need.push(chunk); }
          }
          if (FIRSTS) {
            const pick = mulberry(SHUFFLE! ^ 0x9e3779b9), holds = (c: any, f: number) => c.frames[0] <= f && f <= c.frames[c.frames.length - 1];
            const groupOf = need.map((c) => { const j = FIRSTS.findIndex((f) => holds(c, f)); const r = pick(); return j >= 0 ? j : Math.floor(r * FIRSTS.length); });
            const mine = need.filter((_, i) => groupOf[i] === GROUP); need.length = 0; need.push(...mine);
          }
          report.chunks = all.length; report.chunksDrawn = need.length; report.framesDrawn = need.reduce((a, c) => a + c.frames.length, 0); report.framesTotal = m.frames.length;
          report.drawnRanges = mergeFrames(need.flatMap((c) => c.frames));
          if (SHUFFLE !== null) { // Fisher-Yates on mulberry32(seed)
            const rnd = mulberry(SHUFFLE + (FIRSTS ? GROUP + 1 : 0));
            for (let i = need.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [need[i], need[j]] = [need[j], need[i]]; }
            if (FIRSTS) { const i = need.findIndex((c) => c.frames[0] <= FIRSTS[GROUP] && FIRSTS[GROUP] <= c.frames[c.frames.length - 1]); if (i > 0) need.unshift(...need.splice(i, 1)); }
          }
          chunks = need; report.all = all;
          if (PROGRESS) console.error(`progress: ${report.framesDrawn} of ${report.framesTotal} frames to draw, ${all.length - need.length} of ${all.length} chunks from the cache`);
          ws.send(JSON.stringify({ t: "need", chunks: need.map((c) => ({ frames: c.frames })) }));
        })().catch(reject);
      } else if (m.t === "done") {
        chain.then(async () => {
          await Promise.all(inq); await Promise.all(running);
          if (blocked.length) { for (const [t] of renames) await Deno.remove(t).catch(() => {}); throw new Error(`render stopped, network blocked: ${blocked.join("; ")}`); }
          for (const [t, p] of renames) await Deno.rename(t, p);
          lap("frames"); report.draw = m; report.pixHashes = pixHashes; resolve(report);
        }).catch(reject);
      }
    };
  };
  // A fast shell can reach /pipe before this handler exists (15 ms against about 200 ms of file hashing). Those sockets wait in `early`, with their messages kept.
  for (const e of early.splice(0)) { sockets[e.path]!(e.ws); for (const m of e.msgs) e.ws.onmessage?.(m); }
}).catch((e) => { console.error(String(e?.stack ?? e)); finish(4); throw e; });
clearTimeout(failTimer);
try { shell.kill("SIGKILL"); } catch { /* gone */ }
server.shutdown();

const checks = plan.checks;
if (HASHONLY) {
  // Every frame the plan lists gets a hash: a chunk skipped as a duplicate takes its drawn twin's, position by position.
  const pix: Record<number, string> = report.pixHashes, drawn = new Map<string, number[]>();
  for (const c of report.all) if (c.frames.every((f: number) => f in pix)) drawn.set(c.id, c.frames);
  for (const c of report.all) { const twin = drawn.get(c.id); if (twin) c.frames.forEach((f: number, i: number) => { if (!(f in pix)) pix[f] = pix[twin[i]]; }); }
  const mine = FIRSTS ? report.all.filter((c: any) => drawn.has(c.id)) : report.all;
  const missing = mine.flatMap((c: any) => c.frames).filter((f: number) => !(f in pix));
  if (missing.length) { console.error(`error hashonly: ${missing.length} frames have no hash, first ${missing[0]}`); Deno.exit(5); }
  await Deno.writeTextFile(args.pixhash === "1" ? `${WORK}/pixhash.json` : args.pixhash, JSON.stringify(pix));
  console.log(JSON.stringify({ frames: Object.keys(pix).length, ms: Math.round(t.frames) }));
  traceOut("hashonly", { framesDrawn: report.framesDrawn, planMs: Math.round(report.planMs ?? 0), page: report.draw ? { drawMs: Math.round(report.draw.drawMs), readMs: Math.round(report.draw.readMs), waitMs: Math.round(report.draw.waitMs ?? 0) } : null });
  Deno.exit(0);
}
if (args.checksOut) await Deno.writeTextFile(args.checksOut, JSON.stringify(checks, null, 1));
if (stills || STILL !== null) {
  const dir = (STILL !== null ? args.stillOut : args.out) ?? `${WORK}/stills`; await Deno.mkdir(dir, { recursive: true });
  for (const f of stills ?? [STILL!]) await new Deno.Command("ffmpeg", { args: ["-v", "error", "-nostdin", "-y", "-i", `${WORK}/stills/${f}.h264.mp4`, "-frames:v", "1", `${dir}/${String(f).padStart(5, "0")}.png`] }).output();
  console.log(JSON.stringify({ stills: dir, gl: report.gl?.renderer, ms: Math.round(performance.now() - t.start) }));
  traceOut("stills", { planMs: Math.round(report.planMs ?? 0) });
  Deno.exit(0);
}

// ---------- audio ----------
// audioMs is what the render waits for the mix after the frames; the mix's own time is in the trace as audioTaskMs.
let audioMs = 0;
audioStart(); const audioRes = await (async () => { const a0 = performance.now(); const r = await audioTask!; audioMs = performance.now() - a0; return r; })();
if (hasAudio) report.samples = audioRes.samples;
lap("audio");

// ---------- concat ----------
await Deno.mkdir(outPath.replace(/\/[^/]*$/, ""), { recursive: true });
// The chunks join in this process: concat.ts writes the packets the concat demuxer would, which costs that demuxer about 10 ms a file
// (it decodes a frame to probe each one). One ffmpeg call then muxes the audio and moves the index to the front, as before.
// Any chunk the joiner does not expect falls back to the demuxer.
const joinedPath = `${WORK}/joined.mp4`;
let inputs: string[], outOpts: string[] = [];
try { const j = await joinChunks(report.all.map((c: any) => c.path), joinedPath); inputs = ["-i", joinedPath]; outOpts = ["-b:v", String(j.firstBitRate)]; }
catch (e) {
  console.error(`note concat.fallback ${(e as Error).message}`);
  const list = `${WORK}/concat.txt`;
  await Deno.writeTextFile(list, report.all.map((c: any) => `file '${c.path}'`).join("\n") + "\n");
  inputs = ["-f", "concat", "-safe", "0", "-i", list];
}
const c = await new Deno.Command("ffmpeg", { args: ["-v", "error", "-nostdin", "-y", ...inputs, ...(hasAudio ? ["-i", audioOut] : []), "-c", "copy", ...outOpts, "-movflags", "+faststart", outPath], stderr: "piped" }).output();
if (!c.success) throw new Error(new TextDecoder().decode(c.stderr));
if (outOpts.length) Deno.remove(joinedPath).catch(() => {});
lap("concat");
const stat = await Deno.stat(outPath);
// Read the output back. A render that reports success must have written what it was asked to write.
const conform = async () => {
  const p = await new Deno.Command("ffprobe", { args: ["-v", "error", "-count_packets", "-show_entries", "stream=codec_type,width,height,avg_frame_rate,nb_read_packets,duration,color_primaries,color_transfer,color_space,color_range", "-of", "json", outPath], stdout: "piped", stderr: "piped" }).output();
  if (!p.success) return { ok: false, problems: [`ffprobe: ${new TextDecoder().decode(p.stderr).trim()}`] };
  const streams = JSON.parse(new TextDecoder().decode(p.stdout)).streams as any[];
  const v = streams.find((x) => x.codec_type === "video"), a = streams.find((x) => x.codec_type === "audio");
  const problems: string[] = [];
  if (!v) return { ok: false, problems: ["no video stream"] };
  const [n, d] = String(v.avg_frame_rate).split("/").map(Number), fps = n / (d || 1);
  const want = report.framesTotal, durWant = want / film.fps, vDur = parseFloat(v.duration);
  if (v.width !== tw || v.height !== th) problems.push(`size ${v.width}x${v.height}, expected ${tw}x${th}`);
  if (Math.abs(fps - film.fps) > 0.01) problems.push(`frame rate ${fps}, expected ${film.fps}`);
  if (parseInt(v.nb_read_packets) !== want) problems.push(`${v.nb_read_packets} video frames, expected ${want}`);
  if (Math.abs(vDur - durWant) > 1 / film.fps + 1e-3) problems.push(`video lasts ${vDur} s, expected ${durWant} s`);
  if (hasAudio) {
    if (!a) problems.push("no audio stream");
    else if (Math.abs(parseFloat(a.duration) - durWant) > 0.1) problems.push(`audio lasts ${a.duration} s, video ${durWant} s`);
  }
  for (const [k, w] of [["color_primaries", "bt709"], ["color_transfer", "bt709"], ["color_space", "bt709"], ["color_range", "tv"]]) if (v[k] !== w) problems.push(`${k} is ${v[k]}, expected ${w}`);
  return { ok: problems.length === 0, problems, read: { w: v.width, h: v.height, fps, frames: parseInt(v.nb_read_packets), videoSec: vDur, audioSec: a ? parseFloat(a.duration) : null } };
};
const conformance = await conform();
lap("conform");
const summary = {
  out: outPath, bytes: stat.size, renderer: report.gl?.renderer, frames: report.framesTotal, framesDrawn: report.framesDrawn, drawnRanges: report.drawnRanges, chunks: report.chunks, chunksDrawn: report.chunksDrawn,
  ms: { compile: Math.round(t.compile), plan: Math.round(t.plan - t.compile), planInPage: Math.round(report.planMs), frames: Math.round(t.frames - t.plan), audio: Math.round(audioMs), concat: Math.round(t.concat - t.audio), total: Math.round(t.concat) },
  page: report.draw ? { drawMs: Math.round(report.draw.drawMs), readMs: Math.round(report.draw.readMs), sendMs: Math.round(report.draw.sendMs), waitMs: Math.round(report.draw.waitMs ?? 0), loopMs: Math.round(report.draw.loopMs ?? 0), drawCalls: report.draw.drawCalls, bakes: report.draw.bakes } : null,
  problems: solved.problems.length, conformance,
  checks: { texts: checks.texts?.length, belowMin: (checks.texts ?? []).filter((x: any) => x.minPx < parseFloat(film.rules?.find((r: any) => r.id === "min.text")?.kv.px ?? "NaN")).length, collisions: checks.collisions?.length, occluded: Object.keys(checks.occluded ?? {}).length, offFrame: Object.keys(checks.offFrame ?? {}).length, deadKeys: checks.deadKeys?.length },
};
// Manifest beside the file: what made it. verify reads version.shadowHead; purity reads chunks.
const manifest = {
  movas: Deno.readTextFileSync(`${HERE}/VERSION`).trim(),
  out: outPath, bytes: stat.size,
  version: { shadowHead: args.shadow || null, dirty: args.dirty === undefined ? null : args.dirty === "1" },
  shell: { path: SHELL }, gl: report.gl ?? null,
  encoder: { format: formatId, w: tw, h: th, fps: film.fps, scale, preset, crf, threads, chunk: CHUNK, pixFmt: "yuv420p", encKey, keyBase, audio: hasAudio ? "aac_at" : "none", audioBitrate: preview ? "128k" : "320k" },
  range: args.range ?? null, nocache: "nocache" in args, frames: report.framesTotal, framesDrawn: report.framesDrawn,
  chunks: report.all.map((c: any) => ({ id: c.id, from: c.frames[0], frames: c.frames.length })),
  ...(audioRes.level ? { peakDb: audioRes.level.peakDb, clipRuns: audioRes.level.clipRuns } : {}),
};
await Deno.writeTextFile(`${outPath}.manifest.json`, JSON.stringify(manifest, null, 1));
if ("pixhash" in args) {
  // {frame: hash} for every manifest frame. A chunk skipped as a duplicate takes its drawn twin's hashes, position by position.
  const pix: Record<number, string> = report.pixHashes, drawn = new Map<string, number[]>();
  for (const c of report.all) if (c.frames.every((f: number) => f in pix)) drawn.set(c.id, c.frames);
  for (const c of report.all) { const twin = drawn.get(c.id); if (twin) c.frames.forEach((f: number, i: number) => { if (!(f in pix)) pix[f] = pix[twin[i]]; }); }
  await Deno.writeTextFile(args.pixhash === "1" ? `${WORK}/pixhash.json` : args.pixhash, JSON.stringify(pix));
}
console.log(JSON.stringify(summary, null, 1));
if (!conformance.ok) { for (const m of conformance.problems) console.error(`error output.conformance ${m}`); Deno.exit(5); }
traceOut("render", { framesDrawn: report.framesDrawn, frames: report.framesTotal, chunksDrawn: report.chunksDrawn, audioMs: Math.round(audioMs), audioTaskMs: Math.round(audioRes.ms), audioHit: audioRes.hit, planMs: Math.round(report.planMs ?? 0), page: summary.page });
Deno.exit(0);
