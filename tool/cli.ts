// movas CLI: brief, check, timeline, at, impact, look, render, save, log, undo, diff, apply, film.
import { hashTree, impact, impactText, loadFilm, solve, timelineMd } from "./movas.ts";
import { sha256Hex } from "./ops.ts";
import { doctor } from "./doctor.ts";
import { accentSpan, firstErrorLine, isCommentLine, migrateKnown, numOf } from "./do_edit.ts";
import { type Level, levelFor } from "../runtime/mix.ts";

// HERE is the tool. ROOT is the film: the folder the launcher names in MOVAS_FILM. Before the split they were one folder.
const HERE = new URL("..", import.meta.url).pathname.replace(/\/$/, "");
const ROOT = Deno.env.get("MOVAS_FILM") ?? HERE;
const PUBLIC = Deno.env.get("MOVAS_PUBLIC") ?? "";
const WORK = Deno.env.get("MOVAS_WORK") ?? `${ROOT}/.work`;
const PORT = Deno.env.get("MOVAS_PORT") ?? "3517", DBG = String(parseInt(PORT) + 6000);
const FILM = `${ROOT}/film`;
const HISTORY = `${ROOT}/.movas/history`;
const [cmd, ...rest] = Deno.args;
if (!PUBLIC && cmd !== "help") { console.error("MOVAS_PUBLIC is not set. Add MOVAS_PUBLIC=<folder holding fonts/ and sfx/> to .movasrc."); Deno.exit(2); }

const sh = async (bin: string, args: string[], opts: Deno.CommandOptions = {}) => {
  const o = await new Deno.Command(bin, { args, stdout: "piped", stderr: "piped", cwd: HERE, ...opts }).output();
  return { ok: o.success, out: new TextDecoder().decode(o.stdout), err: new TextDecoder().decode(o.stderr) };
};
const git = (...a: string[]) => sh("git", [`--git-dir=${HISTORY}`, `--work-tree=${ROOT}`, "-c", "user.name=movas", "-c", "user.email=movas@local", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", ...a]);
const ensureHistory = async () => {
  try { await Deno.stat(`${HISTORY}/HEAD`); } catch {
    await Deno.mkdir(HISTORY, { recursive: true });
    await sh("git", ["init", "--quiet", "--bare", HISTORY]);
    await git("config", "core.bare", "false");
  }
};
// The history keeps the film. The tool has its own version control.
type An = { defects: Map<string, string>; warns: Map<string, string>; rows: Map<string, any> };
const versionRecord = (message: string, an: An, build: string) =>
  ({ message, build, defects: Object.fromEntries(an.defects), warnings: Object.fromEntries(an.warns), texts: Object.fromEntries([...an.rows].map(([k, r]) => [k, { text: r.text, sec: r.sec, px: r.px, clipped: r.clipped }])) });
const TRACKED = ["film"];
const save = async (msg: string, given?: { defects: Map<string, string>; warns: Map<string, string>; rows: Map<string, any> }) => {
  await ensureHistory();
  // A save from do (it passes its analysis) with nothing changed since the last version keeps that version.
  // Its known issues recorded by another build are replaced by the analysis do passes, which is of the same tree under this one.
  if (given && !(await git("status", "--porcelain", "--", ...TRACKED)).out.trim()) {
    const h = (await git("rev-parse", "--short=12", "--verify", "--quiet", "HEAD")).out.trim();
    if (h) {
      const known = readKnown() ?? {}, v = known.versions?.[h];
      if (v && v.build !== await buildId()) { known.versions[h] = versionRecord(v.message ?? msg, given, await buildId()); writeKnown(known); }
      return h;
    }
  }
  await git("add", "-A", ...TRACKED);
  const r = await git("commit", "--quiet", "--allow-empty", "-m", msg);
  if (!r.ok) throw new Error(r.err);
  const id = (await git("rev-parse", "--short=12", "HEAD")).out.trim();
  // The analysis `report --full` runs, kept with this version. A film the plan pass refuses is saved with no known issues.
  const now = given ?? await analysisNow();
  const known = readKnown() ?? {};
  known.versions ??= {};
  known.versions[id] = now ? versionRecord(msg, now, await buildId()) : { message: msg, defects: null, warnings: null, texts: null };
  writeKnown(known);
  // A save outside do keeps the version's picture hashes too (do keeps its own): the next hand do compares frames with them.
  if (!given) { const p = await planFor(null, "now", [], true); if (p?.picture) await Deno.writeTextFile(`${ROOT}/.movas/saved-picture.json`, JSON.stringify({ id, build: await buildId(), picture: p.picture, seen: p.seen ?? null, rests: Object.fromEntries((p.texts ?? []).filter((t: any) => t?.id && Array.isArray(t.rest)).map((t: any) => [t.id, { b: t.rest, t: String(t.text ?? "") }])) })).catch(() => {}); }
  return id;
};
/** Checks a stored version's score out to a temp dir so that it can be compiled beside the working one. */
const scoreAt = async (ref: string) => {
  const dir = await Deno.makeTempDir({ dir: WORK, prefix: "ref-" });
  const a = await new Deno.Command("git", { args: [`--git-dir=${HISTORY}`, "archive", ref, "film"], stdout: "piped", stderr: "piped" }).output();
  if (!a.success) throw new Error(new TextDecoder().decode(a.stderr));
  const tar = new Deno.Command("tar", { args: ["-x", "-C", dir], stdin: "piped" }).spawn();
  const w = tar.stdin.getWriter(); await w.write(a.stdout); await w.close(); await tar.status;
  return `${dir}/film`;
};
const compile = (dir = FILM) => solve(loadFilm(dir), PUBLIC);
/** An error in what the user typed: printed as one line, with no stack. */
class UserError extends Error {}
const userFail = (err: unknown, ev: Event) => { if (err instanceof UserError) { ev.preventDefault(); console.error(err.message); Deno.exit(1); } };
addEventListener("error", (e) => userFail((e as ErrorEvent).error, e));
addEventListener("unhandledrejection", (e) => userFail((e as PromiseRejectionEvent).reason, e));
const relPath = (from: string, to: string) => { const a = from.split("/").filter(Boolean), b = to.split("/").filter(Boolean); let i = 0; while (i < a.length && a[i] === b[i]) i++; return [...a.slice(i).map(() => ".."), ...b.slice(i)].join("/"); };
/** A failed render's stderr with the message first: Deno stack lines past the third are dropped, then the head is kept. */
const errText = (b: Uint8Array, n = 2000) => { let k = 0; return new TextDecoder().decode(b).split("\n").filter((l) => !/^\s+at /.test(l) || k++ < 3).join("\n").slice(0, n); };
const pageLogs = (b: Uint8Array) => new TextDecoder().decode(b).split("\n").filter((l) => l.startsWith("page log: "));
const resolveFrame = (s: any, q: string) => {
  if (/^\d+$/.test(q)) return parseInt(q);
  if (/^\d+:\d/.test(q)) return Math.round((parseInt(q) * 60 + parseFloat(q.split(":")[1])) * s.clock.fps);
  const m = /^(.+?)([+-]\d+)f$/.exec(q), id = m ? m[1] : q, e = s.events[id];
  // "start" and "end" name the film's first and last frames, as in the score's @start.
  if (!e && (id === "start" || id === "end")) return Math.max(0, Math.min(s.durationFrames - 1, (id === "start" ? 0 : s.durationFrames - 1) + (m ? parseInt(m[2]) : 0)));
  // A scene id stands for the scene's first frame.
  const sc = e ? null : s.scenes.find((x: any) => x.id === id);
  if (!e && !sc) throw new UserError(`no event or scene ${id}. Scenes: ${s.scenes.map((x: any) => x.id).join(", ")}. Run ./movas help <scene> for its event ids, or give a frame number.`);
  return Math.max(0, (e ? e.frame : sc.startFrame) + (m ? parseInt(m[2]) : 0));
};
// Runs a command as Command.output() does, but passes its "progress:" stderr lines through as they come, so a render
// whose output is redirected or watched shows that it is moving. The other stderr lines are kept for the caller.
const live = async (cmd: Deno.Command): Promise<Deno.CommandOutput> => {
  const child = cmd.spawn(), kept: Uint8Array[] = [], enc = new TextEncoder();
  const out = new Response(child.stdout).arrayBuffer();
  let rest = "";
  for await (const part of child.stderr.pipeThrough(new TextDecoderStream())) {
    const lines = (rest + part).split("\n"); rest = lines.pop()!;
    for (const l of lines) { if (l.startsWith("progress: ")) console.error(l); else kept.push(enc.encode(l + "\n")); }
  }
  if (rest) kept.push(enc.encode(rest));
  const st = await child.status, err = new Uint8Array(kept.reduce((a, b) => a + b.length, 0));
  let o = 0; for (const b of kept) { err.set(b, o); o += b.length; }
  return { ...st, stdout: new Uint8Array(await out), stderr: err } as Deno.CommandOutput;
};
// MOVAS_TRACE: stage times of a `do` for the profile. Unset, this does nothing.
const TRACE = Deno.env.get("MOVAS_TRACE");
const stamp = (o: Record<string, unknown>) => { if (TRACE) { try { Deno.writeTextFileSync(TRACE, JSON.stringify(o) + "\n", { append: true }); } catch { /* ignored */ } } };
stamp({ step: "cli.start", ms: Math.round(performance.now()) });
const render = async (args: string[]) => {
  const t0 = performance.now();
  const o = args.includes("--progress") ? await live(new Deno.Command(`${HERE}/render.sh`, { args: [`--port=${PORT}`, `--dbg=${DBG}`, `--work=${WORK}`, `--public=${PUBLIC}`, ...args], cwd: HERE, stdout: "piped", stderr: "piped" }))
    : await new Deno.Command(`${HERE}/render.sh`, { args: [`--port=${PORT}`, `--dbg=${DBG}`, `--work=${WORK}`, `--public=${PUBLIC}`, ...args], cwd: HERE, stdout: "piped", stderr: "piped" }).output();
  stamp({ step: "render.cli", args: args.filter((a) => /planOnly|stills|preview|--film/.test(a)).map((a) => a.slice(0, 18)), ms: Math.round(performance.now() - t0), code: o.code });
  return o;
};

// Known issues: each saved version keeps its defects and warnings, and `report` compares the working tree with them.
const KNOWN = `${ROOT}/.movas/known_issues.json`;
const readKnown = (): any | null => { try { return JSON.parse(Deno.readTextFileSync(KNOWN)); } catch { return null; } };
const writeKnown = (k: any) => Deno.writeTextFileSync(KNOWN, JSON.stringify(k, null, 1));
// film/direction.log: a dated line `<date> <id> source= recorded_by= applies_to=`, then an indented decision: line and an optional words: line.
type Decision = { date: string; id: string; appliesTo: string[]; decision: string; words?: string };
const readDirection = (): Decision[] => {
  let text = "";
  try { text = Deno.readTextFileSync(`${FILM}/direction.log`); } catch { return []; }
  const out: Decision[] = [];
  let cur: Decision | null = null;
  for (const line of text.split("\n")) {
    const head = /^(\d{4}-\d{2}-\d{2}) (\S+) (.*)$/.exec(line);
    if (head) { cur = { date: head[1], id: head[2], appliesTo: (/applies_to=(\S+)/.exec(head[3])?.[1] ?? "").split(",").filter(Boolean), decision: "" }; out.push(cur); continue; }
    const dec = /^\s+decision:\s?(.*)$/.exec(line);
    if (dec && cur) { cur.decision = dec[1]; continue; }
    const words = /^\s+words:\s?(.*)$/.exec(line);
    if (words && cur) cur.words = words[1];
  }
  return out;
};
// The build a plan pass runs under: every input outside the film that decides its frame hashes, text boxes and checks (the
// install's programs, runtime and tool, the fonts, the shell's version line, VERSION). Saved baselines keep it, so one made by
// another build is re-derived instead of read as the edit's change. Computed once a process; the shell's line is kept by its
// file's size and time, so a matching build costs no shell launch.
const SHELL_BIN = Deno.env.get("MOVAS_SHELL") ?? "";
const shellLine = async (): Promise<string> => {
  if (!SHELL_BIN) return "none";
  const st = await Deno.stat(SHELL_BIN).catch(() => null);
  if (!st) return `missing:${SHELL_BIN}`;
  const tag = `${SHELL_BIN}|${st.size}|${st.mtime?.getTime() ?? 0}`, kept = `${WORK}/shell-version.json`;
  try { const j = JSON.parse(await Deno.readTextFile(kept)); if (j.tag === tag && j.line) return j.line; } catch { /* probe it */ }
  let line = `unknown:${SHELL_BIN}`;
  try { const o = await new Deno.Command(SHELL_BIN, { args: ["--version"], stdout: "piped", stderr: "null" }).output(); line = new TextDecoder().decode(o.stdout).split("\n")[0].trim() || line; } catch { /* unknown */ }
  await Deno.mkdir(WORK, { recursive: true }).catch(() => {});
  await Deno.writeTextFile(kept, JSON.stringify({ tag, line })).catch(() => {});
  return line;
};
let buildMemo: Promise<string> | null = null;
const buildId = () => buildMemo ??= (async () => {
  const trees = [`${HERE}/programs`, `${HERE}/runtime`, `${HERE}/tool`, `${PUBLIC}/fonts`].map((d) => { try { return hashTree(d); } catch { return "none"; } });
  const version = await Deno.readTextFile(`${HERE}/VERSION`).then((t) => t.trim()).catch(() => "none");
  return (await sha256Hex(new TextEncoder().encode([version, ...trees, await shellLine()].join("|")))).slice(0, 16);
})();
/** `programs`: the film dir whose programs/ the pass draws with (a saved version's own); else the working film's. */
const planKey = async (film: string | null, extra: string[] = [], programs?: string) => {
  const trees = [film ?? FILM, `${programs ?? FILM}/programs`].map((d) => { try { return hashTree(d); } catch { return "none"; } });
  trees.push(await buildId());
  let score = "nocompile";
  try { score = JSON.stringify(compile(film ?? FILM)); } catch { /* a film that does not compile fails its plan pass anyway */ }
  // A timeout changes how long the pass may run, not what it returns.
  const parts = [...trees, score, JSON.stringify(extra.filter((a) => !a.startsWith("--timeout="))), Deno.env.get("MOVAS_SET") ?? ""];
  return (await sha256Hex(new TextEncoder().encode(parts.join("|")))).slice(0, 32);
};
const keepPlan = (from: string, key: string) => {
  try {
    const dir = `${WORK}/plan-cache`;
    Deno.mkdirSync(dir, { recursive: true });
    Deno.copyFileSync(from, `${dir}/${key}.json`);
    const all = [...Deno.readDirSync(dir)].map((e) => ({ p: `${dir}/${e.name}`, t: Deno.statSync(`${dir}/${e.name}`).mtime?.getTime() ?? 0 })).sort((a, b) => b.t - a.t);
    for (const old of all.slice(40)) Deno.removeSync(old.p);
  } catch { /* the cache never stops a plan */ }
};
/** Why the last plan pass that returned null did not run: the first useful line of its error text. */
let planWhy = "";
// A program that asks for an id the score lacks fails inside the program, at a line of programs/. The fix is in the score: name the
// line it most likely meant. An id that starts or ends the asked one first (a glued time, a renamed id), then the fewest edits.
const editDist = (a: string, b: string): number => {
  let row = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    const next = [i];
    for (let j = 1; j <= b.length; j++) next[j] = Math.min(row[j] + 1, next[j - 1] + 1, row[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    row = next;
  }
  return row[b.length];
};
const missingIdWhy = (why: string, dir: string): string => {
  const m = /\bno (text|event) ([^\s.]+)\.(\S+)/.exec(why);
  if (!m) return why;
  const [, kind, sid] = m, name = m[3].replace(/[.,;:]+$/, ""); // an id never ends in punctuation; the error text may
  try {
    const s = compile(dir);
    const rows = kind === "text"
      ? s.texts.filter((t) => t.scene === sid && !t.id.slice(sid.length + 1).includes(".")).map((t) => ({ id: t.id.slice(sid.length + 1), loc: t.loc }))
      : Object.values(s.events).filter((e) => e.id.startsWith(`${sid}.`)).map((e) => ({ id: e.id.slice(sid.length + 1), loc: e.srcLoc }));
    const rank = (id: string) => (id.startsWith(name) || name.startsWith(id) ? 0 : 1000) + editDist(id, name);
    const near = rows.sort((a, b) => rank(a.id) - rank(b.id))[0];
    const at = near ? ` Nearest id: ${near.id}${near.loc ? ` at ${near.loc.file}:${near.loc.line}` : ""}.` : "";
    return `the program asks for ${sid}.${name}; the score has no such ${kind} line.${at} (${why})`;
  } catch { return why; }
};
// Motion runs by content: a run of frames between scene starts whose list hashes match a stored run keeps its events, so a
// note tracks only the scenes it changed. The answer equals a full pass, so the store stays out of the plan key. Its name
// holds the runtime and the fonts, the inputs of the tracker that the list hashes do not cover.
const motionStore = async () => `${WORK}/motion-runs-${(await sha256Hex(new TextEncoder().encode([`${HERE}/runtime`, `${PUBLIC}/fonts`].map((d) => { try { return hashTree(d); } catch { return "none"; } }).join("|")))).slice(0, 16)}.json`;
const keepMotion = (store: string, runs: any[]) => {
  try {
    let old: any[] = [];
    try { old = JSON.parse(Deno.readTextFileSync(store)).motion.runs; } catch { /* first */ }
    const byH = new Map<string, any>(old.map((r) => [r.h, r]));
    for (const r of runs) { byH.delete(r.h); byH.set(r.h, { h: r.h, ev: r.ev, blind: r.blind, hooked: r.hooked }); }
    Deno.writeTextFileSync(`${store}.tmp`, JSON.stringify({ motion: { runs: [...byH.values()].slice(-600) } }));
    Deno.renameSync(`${store}.tmp`, store);
  } catch { /* the store never stops a plan */ }
};
/** One plan pass with no pixels. Returns null when it does not run, for example because the film has errors; quiet keeps the error text out. */
/** With `still`, the same browser draws that frame after the plan; the png path comes back as `stillPng` (absent on a
 * plan-cache hit, when no browser runs). */
const planFor = async (film: string | null, tag: string, extra: string[] = [], quiet = false, still?: { frame: number; dir: string }, programs?: string): Promise<any | null> => {
  const path = `${WORK}/checks-${PORT}-${tag}.json`;
  // A plan pass is a pure function of the film, its programs and the build. The same tree gives the same answer, with no shell.
  const key = await planKey(film, extra, programs), kept = `${WORK}/plan-cache/${key}.json`;
  try { const j = JSON.parse(Deno.readTextFileSync(kept)); stamp({ step: "plan.hit", tag }); return j; } catch { /* run it */ }
  const store = await motionStore();
  // do and report read the scan pass of the same tree next (meaning rules): one pass writes both, saving a browser launch.
  const scan = (cmd === "do" || cmd === "report") ? `${WORK}/film-scan-${key}.jsonl` : null;
  if (scan) await Deno.remove(`${scan}.tmp`).catch(() => {}); // rows are appended: a killed pass's rows must not stay
  // A stale png must not read as drawn; stale plan files must not read as a finished plan when the still draw fails.
  if (still) { await Deno.mkdir(still.dir, { recursive: true }); for (const f of [`${still.dir}/${String(still.frame).padStart(5, "0")}.png`, path, `${path}.pic`]) await Deno.remove(f).catch(() => {}); }
  const o = await render(["--planOnly", `--checksOut=${path}`, `--planOut=${path}.pic`, "--timeout=180", ...(film ? [`--film=${film}`] : []), ...(programs ? [`--programs=${programs}`] : []), ...extra, `--motionBase=${store}`, ...(scan ? [`--scanOut=${scan}.tmp`, "--motion"] : []), ...(still ? [`--still=${still.frame}`, `--stillOut=${still.dir}`] : [])]);
  // The plan and its checks are written before the still is drawn: a still that fails after them leaves a good plan (do then draws the still on its own).
  const planDone = () => { try { return Deno.statSync(path).isFile && Deno.statSync(`${path}.pic`).isFile; } catch { return false; } };
  if (!o.success && still && planDone()) (o as any).success = true;
  if (scan) {
    if (o.success) { try { Deno.copyFileSync(path, `${WORK}/film-checks-${key}.json`); Deno.renameSync(`${scan}.tmp`, scan); } catch { /* the scan pass runs on its own */ } }
    else await Deno.remove(`${scan}.tmp`).catch(() => {});
  }
  if (!o.success) {
    const err = new TextDecoder().decode(o.stderr);
    planWhy = missingIdWhy(firstErrorLine(err), film ?? FILM) || `the renderer stopped with code ${o.code} and printed nothing`;
    if (!quiet) console.error(err.slice(-1500));
    return null;
  }
  try {
    const j = JSON.parse(Deno.readTextFileSync(path));
    // The picture hash per frame lets do say which frames an edit changed, with no pixels drawn.
    try {
      const p = JSON.parse(Deno.readTextFileSync(`${path}.pic`));
      j.picture = { frames: p.frames, hashes: p.hashes };
      Deno.writeTextFileSync(path, JSON.stringify(j));
      Deno.removeSync(`${path}.pic`);
    } catch { /* the check that reads it is skipped */ }
    if (j.motion?.tracked) keepMotion(store, j.motion.runs);
    keepPlan(path, key);
    const png = still ? `${still.dir}/${String(still.frame).padStart(5, "0")}.png` : null;
    return png && (() => { try { return Deno.statSync(png).isFile; } catch { return false; } })() ? { ...j, stillPng: png } : j;
  } catch (e) {
    planWhy = `the plan result could not be read: ${(e as Error).message}`;
    return null;
  }
};

/** The plan of a saved version under this build, drawn with that version's own programs. Null when it does not run. */
const planAt = async (ref: string, tag = "base", extra: string[] = []): Promise<any | null> => {
  const dir = await scoreAt(ref);
  try { return await planFor(dir, tag, extra, true, undefined, dir); } finally { await Deno.remove(dir.replace(/\/film$/, ""), { recursive: true }).catch(() => {}); }
};
/** A scan pass (display-list rows per frame, no pixels), cached by the same key as the plan. */
const scanFor = async (film: string | null, extra: string[] = [], programs?: string): Promise<{ rows: Map<number, any[]>; checks: any } | null> => {
  const key = await planKey(film, extra, programs), path = `${WORK}/film-scan-${key}.jsonl`, checksPath = `${WORK}/film-checks-${key}.json`;
  await Deno.mkdir(WORK, { recursive: true });
  try { await Deno.stat(path); await Deno.stat(checksPath); } catch {
    const o = await render(["--planOnly", `--scanOut=${path}.tmp`, `--checksOut=${checksPath}`, "--timeout=180", ...(film ? [`--film=${film}`] : []), ...(programs ? [`--programs=${programs}`] : []), ...extra]);
    if (!o.success) { await Deno.remove(`${path}.tmp`).catch(() => {}); planWhy = missingIdWhy(firstErrorLine(new TextDecoder().decode(o.stderr)), film ?? FILM) || "the scan pass stopped"; return null; }
    await Deno.rename(`${path}.tmp`, path);
  }
  const { readScan } = await import("./film.ts");
  return { rows: readScan(path), checks: JSON.parse(Deno.readTextFileSync(checksPath)) };
};
/** The meaning-rule delta against the last saved version, for do and report. */
const meaningDeltaLines = async (extra: string[] = []): Promise<{ lines: string[]; newValidated: number }> => {
  const { meaningHits, meaningDelta } = await import("./meaning_delta.ts");
  const { MeaningError, readMeaning } = await import("./rules.ts");
  const at = async (film: string | null, programs?: string) => {
    const dir = film ?? FILM, s = compile(dir), fm = s.film.formats[s.film.defaultFormat];
    const meaning = readMeaning(dir, `${HERE}/tool`);
    const sc = await scanFor(film, extra, programs);
    return sc ? meaningHits({ s, checks: sc.checks, rows: sc.rows, meaning, W: fm.w, H: fm.h }) : null;
  };
  try {
    const now = await at(null);
    if (!now) return { lines: [`meaning rules: not checked, the scan pass did not run: ${planWhy}`], newValidated: 0 };
    await ensureHistory();
    const head = (await git("rev-parse", "--short=12", "--verify", "--quiet", "HEAD")).out.trim();
    if (!head) return { lines: ["meaning rules: no saved version to compare with."], newValidated: 0 };
    const dir = await scoreAt(head);
    let base: Awaited<ReturnType<typeof at>> = null;
    try { base = await at(dir, dir); } catch { base = null; } finally { await Deno.remove(dir.replace(/\/film$/, ""), { recursive: true }).catch(() => {}); }
    if (!base) return { lines: ["meaning rules: the saved version does not scan, so there is no baseline."], newValidated: 0 };
    return meaningDelta(now, base);
  } catch (e) {
    // The delta is a report, never a reason for do or report to stop: any failure here prints as not checked.
    return { lines: [`meaning rules: not checked: ${e instanceof MeaningError ? "" : "error: "}${String((e as Error).message).split("\n")[0]}`], newValidated: 0 };
  }
};

/** A page module url as a path for a reader: the film's own program file, or the install's. */
const programPathOf = (url: string) => { try { Deno.statSync(`${FILM}${url}`); return `film${url}`; } catch { return `${url.slice(1)} in the movas install`; } };
/** The motion defects of a plan's checks: `motion.<kind> <scene> <owner> <n>` and its line, which names the program that drew it. */
const motionLines = (m: any): [string, string][] => {
  const at = new Map<string, Map<number, any[]>>();
  for (const r of m?.runs ?? []) for (const e of r.ev ?? []) {
    const g = `${e.k} ${e.sc ?? "-"} ${e.owner}`, byF = at.get(g) ?? at.set(g, new Map()).get(g)!, f = r.from + e.f;
    (byF.get(f) ?? byF.set(f, []).get(f)!).push(e);
  }
  const out: [string, string][] = [];
  for (const [g, byF] of at) {
    const [kind, sc, owner] = g.split(" ");
    [...byF.keys()].sort((a, b) => a - b).forEach((f, n) => {
      const ev = byF.get(f)!, d = ev.map((e) => Math.abs(e.d)).sort((a, b) => a - b), px = Math.round(d[Math.floor(d.length / 2)]);
      const who = ev.length === 1 ? `1 element ${kind}s` : `${ev.length} elements ${kind}`;
      const path = kind === "spike" ? (ev.length === 1 ? "off its path" : "off their path") : ev.every((e) => e.still) ? "off a still path" : "off a steady path";
      const by = new Map<string, number>(); for (const e of ev) if (e.by) by.set(e.by, (by.get(e.by) ?? 0) + 1);
      const top = [...by].sort((a, b) => b[1] - a[1])[0]?.[0];
      out.push([`motion.${kind} ${sc} ${owner} ${n}`, `motion.${kind} ${sc} ${owner}: ${who} ${px} px ${path} at f${f}${top ? `, drawn by ${programPathOf(top)}` : ""}`]);
    });
  }
  return out;
};

// The two verbs whose reading floor the renderer holds, so a miss is a defect. Other verbs read their floor in the score.
const READ_VERBS = ["punch", "dock"];
const analyse = (s: any, c: any, lv: Level | null = null) => {
  const fps = s.clock.fps, defects = new Map<string, string>(), warns = new Map<string, string>(), rows = new Map<string, any>();
  const byId = new Map(s.texts.map((t: any) => [t.id, t]));
  const ruleOf = (id: string) => s.film.rules.find((r: any) => r.id === id);
  const edgePx = parseFloat(ruleOf("margin.edge")?.kv.px ?? "NaN"), minPx = parseFloat(ruleOf("min.text")?.kv.px ?? "NaN");
  for (const t of [...c.texts].sort((a: any, b: any) => a.first - b.first)) {
    const reg: any = byId.get(t.id), sec = t.full / fps;
    const read = reg && READ_VERBS.includes(reg.verb) ? ruleOf(`read.${reg.verb}`) : null;
    const need = read ? parseFloat(read.kv.base) + parseFloat(read.kv.per_word) * (reg.words ?? 0) : null;
    if (need !== null && sec < need - 0.02) defects.set(`read.visible ${t.id}`, `read.visible ${t.id}: fully visible ${sec.toFixed(2)} s, the rule needs ${need.toFixed(2)} s`);
    if (t.maxPx < minPx) warns.set(`min.text ${t.id}`, `min.text ${t.id}: largest ${t.maxPx.toFixed(1)} px, rule ${minPx}`);
    if (t.clipped) warns.set(`clip ${t.id}`, `clip ${t.id}: clipped in ${t.clipped} of ${t.frames} frames`);
    if (t.margin >= 0 && t.margin < edgePx && !c.offFrame?.[t.id]) warns.set(`margin.edge ${t.id}`, `margin.edge ${t.id}: ${t.margin.toFixed(0)} px, rule ${edgePx}`);
    rows.set(t.id, { sec, text: t.text, line: `${t.id}\tf${t.first}-${t.last}\tfull ${sec.toFixed(2)}s\t${t.minPx.toFixed(0)}-${t.maxPx.toFixed(0)}px\tmargin ${t.margin > 1e8 ? "-" : t.margin.toFixed(0)}px\t${String(t.text).slice(0, 40)}`, px: t.maxPx, margin: t.margin, clipped: t.clipped });
  }
  for (const [id, e] of Object.entries<any>(c.occluded)) (e.transition ? warns : defects).set(`${e.transition ? "cover" : "occluded"} ${id} ${e.by}`, `${e.transition ? "transition cover" : "occluded"} ${id} by ${e.by}: ${e.frames.length} frames from f${e.frames[0]}, up to ${(e.maxShare * 100).toFixed(0)}% covered`);
  for (const [id, e] of Object.entries<any>(c.offFrame)) defects.set(`off ${id}`, `off-frame ${id}: ${e.n ?? ""} frames from f${e.first ?? ""}`);
  // A text wider or taller than the plate it sits in, measured on its worst frame, with the plate width or the size that fits.
  for (const [id, e] of Object.entries<any>(c.overflow ?? {})) {
    const [l, t, r, b] = e.over, [px0, py0, px1, py1] = e.plate, tw = e.box[2] - e.box[0], th = e.box[3] - e.box[1], pw = px1 - px0, ph = py1 - py0;
    const sides = [[l, "left"], [r, "right"], [t, "top"], [b, "bottom"]].filter(([v]) => (v as number) > 4);
    const by = sides.length === 2 && Math.abs((sides[0][0] as number) - (sides[1][0] as number)) <= 1 ? `${sides[0][0]} px ${sides[0][1]} and ${sides[1][1]}` : sides.map(([v, n]) => `${v} px ${n}`).join(", ");
    const fix = l > 4 || r > 4 ? `widen the plate to at least ${Math.ceil((tw + 4) / 10) * 10} px or use size ${Math.floor(e.px * pw / tw)} px or less` : `make the plate at least ${Math.ceil(th)} px tall around the text, or move the text inside it`;
    defects.set(`text.overflow ${id}`, `text.overflow ${id}: ${Math.round(tw)} px wide in a ${Math.round(pw)}x${Math.round(ph)} plate, over by ${by}, f${e.first}-${e.last}; ${fix}`);
  }
  for (const p of c.collisions) (p.transition ? warns : defects).set(`pair ${p.a} ${p.b}`, `${p.transition ? "transition overlap" : "collision"} ${p.a} x ${p.b}: ${p.frames} frames from f${p.first}`);
  for (const d of c.deadKeys ?? []) warns.set(`key.dead ${d.id} ${d.key}`, `key.dead ${d.id} ${d.key}`);
  // A quoted string on a verb that takes no text comes from the compile. A hand edit shows it here too.
  for (const p of s.problems) if (p.code === "text.stray") warns.set(`text.stray ${p.id ?? `${p.loc?.file}:${p.loc?.line}`}`, `${p.code} ${p.msg}`);
  // A sound attached to a cue but written off it. Keyed by row and offset: known once saved, new when an edit adds or changes one.
  for (const r of s.sfx) if (r.at === `@${r.cause}` && r.offsetFrames) warns.set(`sound.offset ${r.key} ${r.offsetFrames}`, `sound.offset ${r.key}: ${r.file} lands ${Math.abs(r.offsetFrames)}f ${r.offsetFrames > 0 ? "after" : "before"} its cause ${r.cause}`);
  // Every string the frames draw must be a piece of a score text once markup and spacing are gone. Decor is exempt.
  const norm = (x: string) => x.replace(/[*/]/g, "").replace(/\s+/g, " ").trim();
  const scoreTexts: string[] = s.texts.map((t: any) => norm(String(t.text ?? ""))).filter(Boolean);
  // A panel line's title is the score's own word for a chat header.
  for (const sc of Object.values<any>(s.panels ?? {})) for (const k of Object.values<any>(sc)) if (k.title) scoreTexts.push(norm(String(k.title)));
  const sceneAt = (f: number) => s.scenes.find((x: any) => f >= x.startFrame && f < x.endFrame)?.id;
  const unreg = new Map<string, { name: string; text: string; first: number }>();
  // A count-up draws many numbers under one id whose score text is a number: one defect per id, not one per value.
  // `from=` on the line states where it counts from, and numbers between it and the score's number pass.
  const numeric = new Map<string, { n: number; lo: [number, string]; hi: [number, string]; first: number; score: string; seen: Set<string>; from: number }>();
  // The number each such id shows last: a count that stops off the score's number is its own defect, keyed by the number it ends on.
  const ends = new Map<string, { dn: number; text: string; last: number; sn: number; score: string }>();
  for (const d of c.drawn ?? []) {
    const text = norm(String(d.text ?? "")), reg: any = d.id && !d.decor ? byId.get(d.id) : null;
    const sn = reg ? numOf(norm(String(reg.text ?? ""))) : NaN, dn = numOf(text);
    if (!isNaN(sn) && !isNaN(dn) && !(d.last < (ends.get(d.id)?.last ?? -1))) ends.set(d.id, { dn, text, last: d.last, sn, score: norm(String(reg.text)) });
  }
  for (const d of c.drawn ?? []) {
    const text = norm(String(d.text ?? ""));
    if (d.decor || !text || scoreTexts.some((x) => x.includes(text))) continue;
    const reg: any = d.id ? byId.get(d.id) : null, sn = reg ? numOf(norm(String(reg.text ?? ""))) : NaN, dn = numOf(text);
    if (!isNaN(sn) && !isNaN(dn)) {
      const from = numOf(String(reg.kv?.from ?? ""));
      if (!isNaN(from) && dn >= Math.min(from, sn) && dn <= Math.max(from, sn)) continue;
      // With from= the line states its range, so a number outside it is its own key, apart from a count with no from=.
      const nk = isNaN(from) ? d.id : `${d.id}\u0000outside`;
      const e = numeric.get(nk) ?? { n: 0, lo: [dn, text] as [number, string], hi: [dn, text] as [number, string], first: d.first, score: norm(String(reg.text)), seen: new Set<string>(), from };
      if (!e.seen.has(text)) { e.seen.add(text); e.n++; }
      if (dn < e.lo[0]) e.lo = [dn, text];
      if (dn > e.hi[0]) e.hi = [dn, text];
      e.first = Math.min(e.first, d.first);
      numeric.set(nk, e);
      continue;
    }
    const name = d.id ?? d.scene ?? sceneAt(d.first) ?? "(no scene)", k = `${name}\u0000${text}`, cur = unreg.get(k);
    if (!cur || d.first < cur.first) unreg.set(k, { name, text, first: d.first });
  }
  // A `*` on screen from an accent span in the line's score text: markup handed to a program that draws it as typed. A lone `*` is the line's own text.
  for (const d of c.drawn ?? []) {
    const reg: any = d.id ? byId.get(d.id) ?? byId.get(String(d.id).split(".").slice(0, 2).join(".")) : null;
    if (!d.decor && reg && String(d.text ?? "").includes("*") && accentSpan(String(reg.text ?? ""))) defects.set(`text.markup ${reg.id}`, `text.markup ${reg.id} f${d.first}: draws "${String(d.text).slice(0, 40)}" with its \`*\`. \`*\` is markup for punch and dock lines; on a ${reg.verb} line the accent comes from the program`);
  }
  const banned = (ruleOf("truth.banned")?.kv.words ?? "").split(",").filter(Boolean);
  // Keyed by the id and its count, not the words: changing the words of a known unregistered string is not a new defect. One more such string under the id is.
  const perName = new Map<string, number>();
  for (const u of unreg.values()) {
    const nth = perName.get(u.name) ?? 0;
    perName.set(u.name, nth + 1);
    defects.set(`text.unregistered|${u.name}|${nth}`, `text.unregistered ${u.name} f${u.first}: "${u.text}"${/\.name$/.test(u.name) ? `. A panel line's title= sets a chat header` : ""}`);
    if (banned.some((w: string) => u.text.toLowerCase().includes(w.toLowerCase()))) defects.set(`truth.banned|${u.name}|${u.text}`, `truth.banned ${u.name} f${u.first}: "${u.text}"`);
    if (ruleOf("truth.digits") && /\d/.test(u.text)) defects.set(`truth.digits|${u.name}|${u.text}`, `truth.digits ${u.name} f${u.first}: "${u.text}"`);
  }
  for (const [nk, e] of numeric) {
    const [id, out] = nk.split("\u0000"), span = e.n === 1 ? `"${e.lo[1]}"` : `${e.n} numbers, ${e.lo[1]} to ${e.hi[1]}`;
    if (out) defects.set(`text.unregistered|${id}|outside`, `text.unregistered ${id} f${e.first}: draws ${span}, outside ${e.from} to ${e.score} that its from= and score state`);
    else defects.set(`text.unregistered|${id}|numeric`, `text.unregistered ${id} f${e.first}: draws ${span}, the score holds ${e.score}. from=<number> on the line passes a count from there`);
    if (ruleOf("truth.digits")) defects.set(`truth.digits|${id}|${out ? "outside" : "numeric"}`, `truth.digits ${id} f${e.first}: draws ${span}`);
  }
  for (const [id, e] of ends) if (e.dn !== e.sn) defects.set(`text.unregistered|${id}|end|${e.text}`, `text.unregistered ${id} f${e.last}: the count ends on ${e.text}, the score holds ${e.score}`);
  // A line in the score that no frame draws: the viewer never sees it, so a note on it changes nothing on screen. Text baked into an image reads as not drawn too.
  const drawnTexts: string[] = (c.drawn ?? []).map((d: any) => norm(String(d.text ?? ""))).filter(Boolean);
  for (const t of s.texts) {
    const x = norm(String(t.text ?? ""));
    if (x && !drawnTexts.some((d) => d.includes(x) || (d.length >= 3 && x.includes(d)))) warns.set(`text.notdrawn ${t.id}`, `text.notdrawn ${t.id}: no frame draws "${x.slice(0, 40)}"`);
  }
  // A score text first shown more than a frame from its cue: a program holds its own frame for it instead of v.ev.
  // Keyed by the offset, so a retime the picture follows keeps the key, and one it does not is new.
  const seen = Object.entries<number>(c.seen ?? {});
  for (const t of s.texts) {
    const cue = s.events[t.id]?.frame;
    if (cue === undefined) continue;
    let f = Infinity;
    for (const [id, g] of seen) if (id === t.id || id.startsWith(`${t.id}.`)) f = Math.min(f, g);
    if (f !== Infinity && Math.abs(f - cue) > 1) defects.set(`sync.drawn ${t.id} ${f - cue}`, `sync.drawn ${t.id}: score f${cue}, drawn from f${f}`);
  }
  // Spans with nothing on screen but the background. Keyed by scene and count, so a re-timing does not make them new.
  const deadPer = new Map<string, number>();
  for (const d of c.deadAir ?? []) {
    const sc = sceneAt(d.first) ?? "(no scene)", nth = deadPer.get(sc) ?? 0;
    deadPer.set(sc, nth + 1);
    warns.set(`dead.air ${sc} ${nth}`, `dead.air ${sc}: nothing on screen for ${(d.n / fps).toFixed(1)} s from f${d.first}`);
  }
  // A flat span inside a scene, shorter than the dead-air floor, with picture on both sides: a cut to nothing and back.
  // A scene that opens on its background is excluded, so is a span the frames do not bound. Keyed by scene and count, like dead air.
  const deadMin = Math.round(1.5 * fps), starts = new Set(s.scenes.map((x: any) => x.startFrame)), blankPer = new Map<string, number>();
  const spans = (c.blank ?? []).filter((b: any) => b.before && b.after && b.n < deadMin && !starts.has(b.first));
  // A span over the outgoing scene's last frames that runs up to the next scene's first drawn frame is a dip between scenes:
  // a warning. Its window is the dead-air floor, the longest span this check reads at all.
  const nextAfter = (b: any) => s.scenes.find((x: any) => [x.startFrame, x.startFrame - (x.pre ?? 0)].some((g) => b.first < g && g <= b.first + b.n && b.first >= g - deadMin));
  for (const b of spans) {
    const sc = sceneAt(b.first) ?? "(no scene)", nth = blankPer.get(sc) ?? 0, nx = nextAfter(b);
    blankPer.set(sc, nth + 1);
    if (nx) { warns.set(`blank.span ${sc} ${nth}`, `blank.span ${sc} f${b.first}-${b.first + b.n - 1} (${b.n} frames) into ${nx.id}: a dip to the background between scenes`); continue; }
    defects.set(`blank.span ${sc} ${nth}`, `blank.span ${sc} f${b.first}-${b.first + b.n - 1} (${b.n} frames) inside the scene${b.vanish ? `, ${b.vanish} texts vanish and return` : ""}`);
  }
  // A text that leaves and returns within 1 s on frames that are not flat. Gaps inside a flat span are the span's.
  const flatAt = (f: number) => (c.blank ?? []).some((b: any) => f >= b.first && f < b.first + b.n);
  const gapPer = new Map<string, number>();
  for (const g of c.gaps ?? []) {
    if (Array.from({ length: g.n }, (_, k) => g.first + k).every(flatAt)) continue;
    const nth = gapPer.get(g.id) ?? 0;
    gapPer.set(g.id, nth + 1);
    warns.set(`text.gap ${g.id} ${nth}`, `text.gap ${g.id}: absent f${g.first}-f${g.first + g.n - 1}`);
  }
  // Steps and spikes on element paths, one defect per frame of each owner (the first two id segments, the GL program, or -).
  // Keyed by kind, scene, owner and count, like dead air: a retime keeps the key, one more such frame is new.
  for (const [k, line] of motionLines(c.motion)) defects.set(k, line);
  // The float mix at or over full scale is a fact of the format, not a taste limit: a defect, keyed by its frame run.
  // Just under full scale the encoder can still overshoot (EBU R128 sets -1 dBTP): a warning.
  if (lv) {
    for (const [a, b] of lv.clipRuns) defects.set(`sound.clip f${a}-${b}`, `sound.clip f${a}-${b} in ${sceneAt(a) ?? "(no scene)"}: the mix reaches full scale; it peaks at ${dbText(lv.peakDb)} dBFS, ${lv.clipSamples} samples at or over 1.0 in the film. Lower the sounds that land here`);
    if (!lv.clipRuns.length && lv.peakDb !== null && lv.peakDb > -1) warns.set("sound.peak", `sound.peak: the mix peaks at ${dbText(lv.peakDb)} dBFS, above -1 dBFS: the encoder can clip it`);
  }
  return { defects, warns, rows };
};
const dbText = (d: number | null) => (d === null ? "silence" : `${d > 0 ? "+" : ""}${d.toFixed(1)}`);
const mixOptsOf = (s: any) => ({ root: PUBLIC, cache: `${WORK}/clips`, music: s.film.music, sfxGain: s.film.sfxGain, duckFloor: s.film.duck?.gain ?? 0.6, release: 8, capFrames: 90 });
/** The float mix's level for a score: kept by its key, else mixed in process when `force` or when a render has decoded the clips. Null when neither. */
const soundLevel = async (s: any, force = false): Promise<Level | null> => {
  if (!s.sfx.length && !s.film.music) return null;
  let run = force; if (!run) try { await Deno.stat(`${WORK}/clips`); run = true; } catch { /* no render yet */ }
  const t0 = performance.now();
  try { return await levelFor(s, mixOptsOf(s), `${WORK}/mix-level`, run); } catch { return null; } finally { stamp({ step: "mix.level", ms: Math.round(performance.now() - t0) }); }
};

/** The analysis of the working tree: what `report --full` prints, and what `save` records with the version. Null when the plan does not run. */
const analysisNow = async () => { const c = await planFor(null, "now", [], true); if (!c) return null; const s = compile(); return analyse(s, c, await soundLevel(s)); };

/** What do needs from the CLI. */
const doCtx = () => ({ HERE: ROOT, TOOL: HERE, FILM, WORK, PUBLIC, PORT, render, planFor, planError: () => planWhy, analyse, soundLevel, compile, readDirection, readKnown, git, ensureHistory, pictureNow: () => planFor(null, "pic0", [], true), planAt: (ref: string) => planAt(ref), buildId, meaningDelta: () => meaningDeltaLines([]), save });

// The bare brief's map: every score text by scene with its frame and source line, and the program lines that name its id in quotes.
const filmMap = (s: any): string => {
  const progs: { rel: string; lines: string[] }[] = [];
  const walk = (dir: string) => {
    let ents: Deno.DirEntry[];
    try { ents = [...Deno.readDirSync(dir)]; } catch { return; }
    for (const e of ents.sort((a, b) => a.name.localeCompare(b.name))) {
      const p = `${dir}/${e.name}`;
      if (e.isDirectory) walk(p);
      else if (/\.(js|mjs)$/.test(e.name)) progs.push({ rel: p.slice(ROOT.length + 1), lines: Deno.readTextFileSync(p).split("\n") });
    }
  };
  walk(`${FILM}/programs`);
  const rel = (f: string) => f.startsWith(`${ROOT}/`) ? f.slice(ROOT.length + 1) : f;
  const L: string[] = ["## Film map", "Score texts by scene: id, verb, first frame of its event, source line, text. `named in` lists program lines that quote the event's id: the program draws or moves it there."];
  // "a.js:1, a.js:5" prints as "a.js:1,5": the same file is named once per row.
  const byFile = (hits: string[]) => { const m = new Map<string, string[]>(); for (const h of hits) { const i = h.lastIndexOf(":"); const f = h.slice(0, i); m.set(f, [...(m.get(f) ?? []), h.slice(i + 1)]); } return [...m].map(([f, ls]) => `${f}:${ls.join(",")}`).join(", "); };
  const cap = 160, all = s.texts.length;
  let shown = 0;
  for (const sc of s.scenes) {
    const rows = s.texts.filter((t: any) => t.scene === sc.id);
    if (shown >= cap) { L.push(`${sc.id} "${sc.title}" frames ${sc.startFrame}-${sc.endFrame - 1}: ${rows.length} texts, not listed`); continue; }
    L.push(`${sc.id} "${sc.title}" frames ${sc.startFrame}-${sc.endFrame - 1}${sc.program ? `, program ${sc.program}` : ""}`);
    for (const t of rows) {
      if (shown++ >= cap) break;
      const strip = (x: string) => x.startsWith(`${sc.id}.`) ? x.slice(sc.id.length + 1) : x;
      const bare = strip(t.id), evBare = strip(t.at), ev = s.events[t.at];
      const q = new RegExp(`["'\`]${evBare.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}["'\`]`);
      const hits: string[] = [];
      for (const p of progs) p.lines.forEach((ln, i) => { if (q.test(ln)) hits.push(`${p.rel}:${i + 1}`); });
      const text = t.text.length > 70 ? `${t.text.slice(0, 67)}...` : t.text;
      L.push(`  ${sc.id}.${bare} ${t.verb} f${ev?.frame ?? "?"} ${t.loc ? `${rel(t.loc.file)}:${t.loc.line}` : ""} "${text}"${hits.length ? `  named in ${byFile(hits.slice(0, 4))}${hits.length > 4 ? ` +${hits.length - 4}` : ""}` : ""}`);
    }
  }
  if (all > cap) L.push(`${cap} of ${all} texts listed. \`./movas brief <scene>\` prints a scene's file.`);
  return L.join("\n");
};
const sceneFile = (id: string) => [...Deno.readDirSync(FILM)].map((e) => e.name).filter((n) => n === `${id}.movas` || (n.startsWith(`${id}-`) && n.endsWith(".movas"))).sort((a, b) => (a === `${id}.movas` ? -1 : b === `${id}.movas` ? 1 : a.localeCompare(b)))[0];
// Helpers for changed, compare, rebuild and apply.
const sha256File = async (p: string) => sha256Hex(await Deno.readFile(p));
const archiveTo = async (ref: string, paths: string[], dir: string) => {
  const a = await new Deno.Command("git", { args: [`--git-dir=${HISTORY}`, "archive", ref, ...paths], stdout: "piped", stderr: "piped" }).output();
  if (!a.success) throw new Error(new TextDecoder().decode(a.stderr));
  const tar = new Deno.Command("tar", { args: ["-x", "-C", dir], stdin: "piped" }).spawn();
  const w = tar.stdin.getWriter(); await w.write(a.stdout); await w.close(); await tar.status;
};
const stills = async (film: string | null, frames: number[], out: string) => {
  await Deno.mkdir(out, { recursive: true });
  const o = await render([...(film ? [`--film=${film}`] : []), `--stills=${frames.join(",")}`, `--out=${out}`, "--timeout=120", "--nochecks"]);
  if (!o.success) { for (const l of pageLogs(o.stdout)) console.log(l); console.error(errText(o.stderr)); Deno.exit(1); }
};

// A changed line's old words can repeat where nothing links them: another scene's chat, a wall's texture pool. Name those places, so a brief for one scene does not hide them.
const stillHolds = async (changed: { id: string; from: string; to: string }[]) => {
  const plain = (t: string) => t.replace(/\*|\\n/g, " ").replace(/\s*\/\s*/g, " ").replace(/\s+/g, " ").trim();
  const files: string[] = [];
  const walk = async (d: string) => { for await (const e of Deno.readDir(d)) { const p = `${d}/${e.name}`; if (e.isDirectory) await walk(p); else if (/\.(movas|js)$/.test(e.name)) files.push(p); } };
  for (const d of [`${ROOT}/film`, `${HERE}/programs`]) await walk(d).catch(() => {});
  const shown = (f: string) => f.startsWith(`${ROOT}/`) ? f.slice(ROOT.length + 1) : f.startsWith(`${HERE}/`) ? f.slice(HERE.length + 1) : f;
  files.sort();
  const out: string[] = [];
  for (const t of changed) {
    const to = plain(t.to), from = plain(t.from);
    const phrases = [from, ...from.split(/(?<=[.?!])\s+/)].filter((p, n, all) => p.split(" ").length >= 3 && !to.includes(p) && all.indexOf(p) === n);
    for (const p of phrases) {
      const hits: string[] = [];
      for (const f of files) (await Deno.readTextFile(f)).split("\n").forEach((l, n) => { if (!isCommentLine(l) && plain(l).includes(p)) hits.push(`${shown(f)}:${n + 1}`); });
      if (hits.length) out.push(`  old words of ${t.id} are still in other places, "${p}": ${hits.join(", ")}`);
    }
  }
  return out;
};
// A format's own page joins the brief of a film that uses the format.
const packPages = (s: any) => (s.film.uses ?? []).flatMap((u: string) => { try { return [Deno.readTextFileSync(`${HERE}/tool/packs/${u}.md`).trim()]; } catch { return []; } });
if (cmd === "help" && rest[0] === "rules") console.log(Deno.readTextFileSync(`${HERE}/tool/rules.md`).trim());
else if (cmd === "help" && rest[0] === "programs") {
  // The format pages come from the film's `use` lines. A film that does not load still gets the tool's page.
  let packs: string[];
  try { packs = packPages(compile()); } catch (e) { packs = [`The film does not load, so its format pages are left out: ${String((e as Error).message).split("\n")[0]}`]; }
  console.log([Deno.readTextFileSync(`${HERE}/tool/programs.md`).trim(), ...packs].join("\n\n"));
}
else if (cmd === "help" && rest[0] === "gl") {
  // The GL program contract needs no film: it is a section of programs.md.
  const doc = Deno.readTextFileSync(`${HERE}/tool/programs.md`);
  const a = doc.indexOf("## GL programs"), b = doc.indexOf("Helpers in `programs/lib.js`", a);
  console.log(a >= 0 ? doc.slice(a, b > a ? b : undefined).trim() : doc.trim());
}
else if (cmd === "help") {
  const s = compile();
  const rulesText = (() => { try { return Deno.readTextFileSync(`${FILM}/rules.movas`); } catch { return ""; } })();
  const L: string[] = [Deno.readTextFileSync(`${HERE}/tool/syntax.md`).trim(), ...packPages(s).flatMap((x: string) => ["", x]), "", "## Rules", rulesText.split("\n").filter((l) => l.startsWith("rule")).join("\n") || "None.", "", "## Timeline", timelineMd(s)];
  const open = s.problems.map((p: any) => `${p.level} ${p.code} ${p.msg}`);
  if (open.length) L.push("", "## Open problems", ...open);
  const id = rest[0];
  if (id) {
    const f = sceneFile(id);
    if (!f) throw new UserError(`no scene ${id}. Scenes: ${s.scenes.map((x: any) => x.id).join(", ")}. ./movas help gl prints the GL program contract.`);
    L.push("", `## film/${f}`, Deno.readTextFileSync(`${FILM}/${f}`).trim(), "", `## ${id}: derived times (frame, beat, position in bar)`);
    for (const e of Object.values<any>(s.events).filter((e) => e.id.startsWith(`${id}.`))) L.push(`${e.id} f${e.frame} b${e.beat} bar+${e.beatInBar}`);
    const fl = s.floors.filter((x: any) => x.id.startsWith(`${id}.`));
    if (fl.length) L.push("", "Reading slack:", ...fl.map((x: any) => `${x.id} ${x.slackFrames}f`));
    // Decisions in film/direction.log that name this scene, one of its events, or all scenes.
    const hits = readDirection().filter((d) => d.appliesTo.some((a) => a === "all" || a === id || a.startsWith(`${id}.`)));
    if (hits.length) {
      L.push("", "## Decisions touching this scene");
      for (const d of hits) L.push(`${d.date} ${d.id} (applies_to ${d.appliesTo.join(",")})`, `  decision: ${d.decision}`, ...(d.words ? [`  words: ${d.words}`] : []));
      L.push("", "A note that reverses one of these needs the director's confirmation. Say so in your report.");
    }
  } else {
    const n = readDirection().length;
    if (n) L.push("", "## Decisions", `${n} entries in ${FILM}/direction.log`);
  }
  console.log(L.join("\n"));
} else if (cmd === "brief") {
  // The short brief: the tool's page, then one scene's file and its decisions, or the scene list. `help` prints the score syntax.
  const s = compile(), parts = [Deno.readTextFileSync(`${HERE}/tool/brief_short.md`).trim(), ...packPages(s)];
  const id = rest[0];
  if (id) {
    const sc = s.scenes.find((x: any) => x.id === id), f = sc ? sceneFile(id) : undefined;
    if (!sc || !f) { console.error(`no scene ${id}. Scenes: ${s.scenes.map((x: any) => x.id).join(", ")}`); Deno.exit(1); }
    parts.push(`## film/${f}\n${Deno.readTextFileSync(`${FILM}/${f}`).trim()}`);
    const hits = readDirection().filter((d) => d.appliesTo.some((a) => a === "all" || a === id || a.startsWith(`${id}.`)));
    if (hits.length) {
      const L: string[] = ["## Decisions touching this scene"];
      for (const d of hits) L.push(`${d.date} ${d.id} applies to ${d.appliesTo.join(", ")}`, `  decision: ${d.decision.length > 240 ? `${d.decision.slice(0, 237)}...` : d.decision}`, ...(d.words && !d.decision.includes(d.words.replace(/^"|"$/g, "")) ? [`  words: ${d.words.length > 240 ? `${d.words.slice(0, 237)}...` : d.words}`] : []));
      L.push("A note that reverses one of these needs the director's confirmation. Say so in your report.");
      parts.push(L.join("\n"));
    }
  } else parts.push(`Scenes: ${s.scenes.map((x: any) => `${x.id} "${x.title}" ${((x.endFrame - x.startFrame) / s.clock.fps).toFixed(1)}s`).join(", ")}`, filmMap(s));
  console.log(parts.join("\n\n"));
} else if (cmd === "check") {
  // Errors, then the warnings the last saved version does not have. --full prints every problem and the counts as before.
  const full = rest.includes("--full");
  const t0 = performance.now(), s = compile(), errs = s.problems.filter((p: any) => p.level === "error"), warns = s.problems.filter((p: any) => p.level !== "error");
  const { MeaningError, readMeaning } = await import("./rules.ts");
  try { readMeaning(FILM, `${HERE}/tool`); } catch (e) { if (!(e instanceof MeaningError)) throw e; errs.push({ level: "error", code: "meaning", msg: e.message }); }
  // Every file the render will read from the public folder: a missing one fails here, not minutes into a render.
  const mediaFiles = new Set<string>([
    ...(s.film.music?.file ? [s.film.music.file] : []),
    ...s.sfx.map((x: any) => x.file),
    ...s.media.filter((m: any) => m.verb === "clip" && m.file).map((m: any) => m.file),
    ...s.film.assets.filter((a: any) => a.kv?.file).map((a: any) => a.kv.file),
  ].filter(Boolean));
  if (PUBLIC) for (const f of [...mediaFiles].sort()) { try { await Deno.stat(`${PUBLIC}/${f}`); } catch { try { await Deno.stat(`${ROOT}/${f}`); continue; } catch { try { await Deno.stat(`${ROOT}/film/${f}`); continue; } catch { /* in none of the three folders */ } } const rel = (() => { for (const d of [`${ROOT}/film`, PUBLIC]) { try { Deno.statSync(`${d}/${f}`); return relPath(ROOT, `${d}/${f}`); } catch { /* not there */ } } return null; })();
      errs.push({ level: "error", code: "media.missing", msg: `${f} is not in the public folder (${PUBLIC}); the render would stop on it. Media paths are relative to that folder, to the film folder or to its film/ folder${rel ? `: this file is at ${rel}` : ""}.` }); } }
  const ms = (performance.now() - t0).toFixed(1);
  await ensureHistory();
  // Compared with the last saved version, so one command answers "is it valid" and "what did it do".
  const old = (await git("rev-parse", "--verify", "--quiet", "HEAD")).ok ? await scoreAt("HEAD") : null;
  try {
    const sOld = old ? compile(old) : null;
    const saved = new Set((sOld?.problems ?? []).map((p: any) => `${p.code}\u0000${p.msg}`));
    const fresh = warns.filter((p: any) => !saved.has(`${p.code}\u0000${p.msg}`));
    const row = (p: any) => `${p.level} ${p.code} ${p.loc ? `${p.loc.file}:${p.loc.line} ` : ""}${p.msg}`;
    for (const p of full ? s.problems : [...errs, ...fresh]) console.log(row(p));
    const known = full ? "" : `${warns.length - fresh.length} known warnings, `;
    console.log(`${errs.length} errors, ${full ? warns.length : fresh.length} warnings; ${Object.keys(s.events).length} events, ${s.texts.length} texts, ${s.sfx.length} sounds, ${s.durationFrames} frames, ${known}${ms} ms`);
    if (sOld) {
      const i = impact(sOld, s);
      console.log(impactText(i));
      for (const line of await stillHolds(i.textChanged)) console.log(line);
    }
  } finally {
    if (old) await Deno.remove(old.replace(/\/film$/, ""), { recursive: true });
  }
  Deno.exit(errs.length ? 1 : 0);
} else if (cmd === "timeline") console.log(timelineMd(compile()));
else if (cmd === "at") {
  const s = compile(), q = rest[0];
  if (s.events[q]) console.log(JSON.stringify(s.events[q]));
  else {
    const f = resolveFrame(s, q), sc = s.scenes.find((x: any) => f >= x.startFrame && f < x.endFrame);
    const near = Object.values<any>(s.events).sort((a, b) => Math.abs(a.frame - f) - Math.abs(b.frame - f)).slice(0, 5).map((e) => `${e.id} (${e.frame - f >= 0 ? "+" : ""}${e.frame - f}f)`);
    const on = s.texts.filter((t: any) => t.scene === sc?.id).map((t: any) => t.id);
    console.log(`frame ${f} is in ${sc?.id} "${sc?.title}"; nearest events: ${near.join(", ")}; scene texts: ${on.join(", ")}`);
  }
} else if (cmd === "look") {
  const s = compile();
  // A bare event id shows the event landed: its reading floor when it has one, otherwise 20 frames in. A number or +Nf stays exact.
  const landed = (q: string) => {
    const e = s.events[q];
    // A bare scene id shows the scene's middle frame.
    const whole: any = e ? null : s.scenes.find((x: any) => x.id === q);
    if (whole) return Math.floor((whole.startFrame + whole.endFrame - 1) / 2);
    if (!e || /^\d/.test(q)) return resolveFrame(s, q);
    const sc = s.scenes.find((x: any) => e.frame >= x.startFrame && e.frame < x.endFrame), f = s.events[`${q}.floor`]?.frame ?? e.frame + 20;
    return sc ? Math.min(f, sc.endFrame - 1) : f;
  };
  const dir = `${WORK}/look`; await Deno.mkdir(dir, { recursive: true });
  // `a..b` puts evenly spaced frames of a range on one image, since one frame cannot show which way something moved.
  const range = rest.find((q) => q.includes(".."));
  // --sheet puts the frames it is given (numbers, events, scenes) on one image, in the order given, up to 24.
  const positional = rest.filter((q) => !q.startsWith("--"));
  const sheetList = rest.includes("--sheet") || (!rest.some((q) => q.includes("..")) && positional.length > 1) ? positional : null;
  if (sheetList && !sheetList.length) throw new UserError("look --sheet needs frames: ./movas look --sheet 60 120 s02.title");
  if (range || sheetList) {
    let picks: number[];
    if (sheetList) picks = [...new Set(sheetList.flatMap((q) => q.split(",")).filter(Boolean).map(landed))].slice(0, 24);
    else {
      const [a, b] = range!.split("..");
      const fa = resolveFrame(s, a), fb = resolveFrame(s, b);
      if (fb <= fa) { console.error(`${range}: the end must come after the start (frames ${fa} and ${fb}).`); Deno.exit(1); }
      const n = Math.max(2, Math.min(12, parseInt(rest.find((q) => q.startsWith("--n="))?.slice(4) ?? "6") || 6));
      picks = [...new Set(Array.from({ length: n }, (_, i) => Math.round(fa + (i * (fb - fa)) / (n - 1))))];
    }
    const o = await render([`--stills=${picks.join(",")}`, `--out=${dir}`, "--timeout=120", "--nochecks"]);
    if (!o.success) { for (const l of pageLogs(o.stdout)) console.log(l); console.error(errText(o.stderr)); Deno.exit(1); }
    const tmp = await Deno.makeTempDir({ dir, prefix: "sheet-" });
    for (const [i, f] of picks.entries()) await Deno.copyFile(`${dir}/${String(f).padStart(5, "0")}.png`, `${tmp}/${String(i).padStart(2, "0")}.png`);
    const fmt = s.film.formats[s.film.defaultFormat], cols = Math.min(picks.length > 9 ? 6 : 3, picks.length), rows = Math.ceil(picks.length / cols);
    const out = `${dir}/sheet-${picks[0]}-${picks[picks.length - 1]}${sheetList ? `-${picks.length}` : ""}.png`;
    const ff = await new Deno.Command("ffmpeg", { args: ["-y", "-loglevel", "error", "-framerate", "1", "-i", `${tmp}/%02d.png`, "-vf", `scale=${fmt.w >= fmt.h ? 540 : 360}:-2,tile=${cols}x${rows}:padding=6:color=white`, "-frames:v", "1", "-update", "1", out], stdout: "piped", stderr: "piped" }).output();
    await Deno.remove(tmp, { recursive: true });
    if (!ff.success) { console.error(new TextDecoder().decode(ff.stderr).slice(-500)); Deno.exit(1); }
    for (const l of pageLogs(o.stdout)) console.log(l);
    console.log(`Sheet of ${picks.length} frames, left to right, then top to bottom: ${picks.join(", ")}. Read the PNG to see it. For one at full size: ./movas look <frame number>`);
    console.log(out);
    Deno.exit(0);
  }
  const frames = rest.map(landed);
  const o = await render([`--stills=${frames.join(",")}`, `--out=${dir}`, "--timeout=120", "--nochecks"]);
  if (!o.success) { for (const l of pageLogs(o.stdout)) console.log(l); console.error(errText(o.stderr)); Deno.exit(1); }
  for (const l of pageLogs(o.stdout)) console.log(l);
  if (rest.some((q) => s.events[q] && !/^\d/.test(q))) console.log(`The frame shows the event landed. For its first frame: ./movas look <event>+0f`);
  for (const f of frames) console.log(`${dir}/${String(f).padStart(5, "0")}.png`);
} else if (cmd === "render") {
  // The shadow history's head and a dirty flag go into the manifest, so a file names the version it came from.
  await ensureHistory();
  const head = (await git("rev-parse", "--short=12", "--verify", "--quiet", "HEAD")).out.trim();
  const dirtyFlag = (await git("status", "--porcelain", "--", ...TRACKED)).out.trim() ? "1" : "0";
  // --out may be relative to the folder the command runs in. It must sit inside the film folder or the work folder: those are the only places the tool may write.
  const real = (p: string) => { try { return Deno.realPathSync(p); } catch { return p; } };
  const abs = (p: string) => { const parts: string[] = []; for (const x of (p.startsWith("/") ? p : `${Deno.cwd()}/${p}`).split("/")) { if (x === "..") parts.pop(); else if (x && x !== ".") parts.push(x); } return "/" + parts.join("/"); };
  const args = rest.map((a) => a.startsWith("--out=") ? `--out=${abs(a.slice(6))}` : a);
  const outArg = args.find((a) => a.startsWith("--out="))?.slice(6);
  const under = (p: string, d: string) => [abs(d), real(d)].some((x) => p.startsWith(x + "/"));
  if (outArg && ![ROOT, WORK].some((d) => under(outArg, d))) throw new UserError(`--out=${outArg} is outside the film folder (${ROOT}) and the work folder (${WORK}); the tool writes only there. Give a path inside the film folder, such as --out=out/master.mp4.`);
  if (outArg && !under(outArg, WORK) && [`${ROOT}/film`, `${ROOT}/.movas`].some((d) => under(outArg, d))) throw new UserError(`--out=${outArg} is inside film/ or .movas/, which hold the score and its history. Give a path elsewhere in the film folder, such as --out=out/master.mp4.`);
  // The renderer writes only inside the work folder. A path in the film folder is rendered there, then copied with its manifest.
  const inWork = !outArg || under(outArg, WORK);
  const tmp = `${WORK}/out/.copy-${Date.now()}.mp4`;
  const o = await render(["--timeout=600", "--progress", `--shadow=${head}`, `--dirty=${dirtyFlag}`, ...(inWork ? args : [...args.filter((a) => !a.startsWith("--out=")), `--out=${tmp}`])]);
  const out = new TextDecoder().decode(o.stdout);
  console.log(out.slice(-1800));
  if (!o.success) { console.error(errText(o.stderr)); Deno.exit(1); }
  const made = inWork ? outArg ?? `${WORK}/out/${rest.includes("--preview") ? "preview" : "master"}.mp4` : tmp;
  if (!inWork) {
    await Deno.mkdir(outArg!.replace(/\/[^/]*$/, ""), { recursive: true });
    for (const [a, b] of [[made, outArg!], [`${made}.manifest.json`, `${outArg}.manifest.json`]]) {
      try { await Deno.rename(a, b); } catch { await Deno.copyFile(a, b); await Deno.remove(a); }
    }
  }
  console.log(`written: ${outArg ?? made}`);
} else if (cmd === "report") {
  // What changed on screen since the last saved version, from a real plan pass with no pixels. --full prints every text.
  const full = rest.includes("--full"), flags = rest.filter((a) => a !== "--full");
  const planNow = await planFor(null, "now", flags);
  if (!planNow) { console.error("the plan pass did not run: fix the errors first (./movas check)"); Deno.exit(1); }
  const sNow = compile(), now = analyse(sNow, planNow, await soundLevel(sNow));
  await ensureHistory();
  const head = (await git("rev-parse", "--short=12", "--verify", "--quiet", "HEAD")).out.trim();
  const known = readKnown();
  const rec0 = head && known?.versions?.[head]?.defects ? known.versions[head] : null;
  // Known issues recorded by another movas build are re-derived under this one, so the delta holds only film changes.
  const rec = rec0 && rec0.build === await buildId() ? rec0 : null;
  const mark = (_k: string, msg: string) => msg;
  const countsLine = (d: number, w: number, note = "") => `known issues: ${d} defects, ${w} warnings: ${KNOWN}${note}`;
  const listAll = (notes: string[]) => {
    const list = (m: Map<string, string>) => [...m].map(([k, msg]) => `${mark(k, msg)}   key: ${k}`);
    console.log([...notes, "## defects", ...list(now.defects), "", "## warnings", ...list(now.warns), "", "## texts", ...[...now.rows.values()].map((r) => r.line)].join("\n"));
    console.log(`${now.defects.size} defects, ${now.warns.size} warnings, ${now.rows.size} texts`);
    console.log(rec ? countsLine(Object.keys(rec.defects).length, Object.keys(rec.warnings).length) : countsLine(now.defects.size, now.warns.size, " (no record for this version: counts from the working tree)"));
  };
  if (full || !head) listAll([]);
  else {
    let base: any = null, note = "";
    if (rec) base = { defects: migrateKnown(new Map<string, string>(Object.entries<string>(rec.defects)), sNow.texts), warns: new Map<string, string>(Object.entries<string>(rec.warnings)), rows: new Map<string, any>(Object.entries<any>(rec.texts)) };
    else {
      const dir = await scoreAt(head);
      let sb: any = null; try { sb = compile(dir); } catch { /* no baseline */ } finally { await Deno.remove(dir.replace(/\/film$/, ""), { recursive: true }); }
      const bp = sb ? await planAt(head, "base", flags) : null;
      if (bp) base = analyse(sb, bp, await soundLevel(sb));
      // A record from another build is replaced by this one, once; a pass with flags is not the record save keeps.
      if (bp && rec0 && !flags.length && known) { known.versions[head] = versionRecord(rec0.message ?? "save", base, await buildId()); writeKnown(known); }
      note = !bp ? `the saved version ${head} does not compile under the current rules, so there is no baseline: everything is listed.`
        : rec0 ? `the known issues of ${head} were recorded by another movas build: re-derived them under this build before comparing.`
        : `${known ? `no known issues recorded for ${head}` : `no ${KNOWN}`}: the baseline is re-derived from the saved version.`;
    }
    if (!base) listAll([note]);
    else {
      const delta = (a: Map<string, string>, b: Map<string, string>) => [...a.keys()].filter((k) => !b.has(k));
      const newD = delta(now.defects, base.defects), goneD = delta(base.defects, now.defects), newW = delta(now.warns, base.warns), goneW = delta(base.warns, now.warns);
      const L: string[] = note ? [note] : [];
      L.push(`Against the last saved version: ${newD.length} new defects, ${goneD.length} gone, ${now.defects.size - newD.length} known. ${newW.length} new warnings, ${goneW.length} gone, ${now.warns.size - newW.length} known. --full lists everything.`);
      for (const k of newD) L.push(`NEW DEFECT ${mark(k, now.defects.get(k)!)}`);
      for (const k of goneD) L.push(`gone defect ${base.defects.get(k)}`);
      for (const k of newW) L.push(`new warning ${mark(k, now.warns.get(k)!)}`);
      for (const k of goneW) L.push(`gone warning ${base.warns.get(k)}`);
      const changed = [...now.rows.entries()].filter(([id, r]) => { const o = base.rows.get(id); return !o || o.text !== r.text || Math.abs(o.sec - r.sec) > 0.04 || Math.abs(o.px - r.px) > 0.5 || o.clipped !== r.clipped; });
      if (changed.length) L.push("Texts whose content, visible time or size changed:", ...changed.map(([id, r]) => { const o = base.rows.get(id); return r.line + (o ? `\t(was full ${o.sec.toFixed(2)}s)` : "\t(new)"); }));
      for (const id of base.rows.keys()) if (!now.rows.has(id)) L.push(`text removed: ${id}`);
      L.push(rec ? countsLine(Object.keys(rec.defects).length, Object.keys(rec.warnings).length) : countsLine(base.defects.size, base.warns.size));
      console.log(L.join("\n"));
    }
  }
  const md = await meaningDeltaLines(flags);
  console.log(md.lines.join("\n"));
} else if (cmd === "windows") {
  // Stability windows for `./movas verify`: every punch line, with land, floor and out from the compiled film, and an ROI from its groups' boxes at land plus 40 px.
  const s = compile(), c = await planFor(null, "windows", [], true);
  if (!c) { console.error("the plan pass did not run: fix the errors first (./movas check)"); Deno.exit(1); }
  const fmtDef = s.film.formats[s.film.defaultFormat], M = 40, windows: any[] = [];
  for (const sid of s.film.order) for (const l of s.film.scenes[sid]?.lines ?? []) {
    if (l.verb !== "punch" || !l.id) continue;
    const eid = `${sid}.${l.id}`, land = s.events[`${eid}.land`], floor = s.events[`${eid}.floor`], end = s.events[`${eid}.out`];
    const boxes: number[][] = Object.entries<any>(c.landBoxes ?? {}).filter(([k]) => k.startsWith(`${eid}.g`)).map(([, g]) => g.box);
    if (!land || !floor || !end || !boxes.length) { console.error(`skip ${eid}: no land, floor, out or group boxes`); continue; }
    const x0 = Math.min(...boxes.map((b) => b[0])), y0 = Math.min(...boxes.map((b) => b[1])), x1 = Math.max(...boxes.map((b) => b[2])), y1 = Math.max(...boxes.map((b) => b[3]));
    windows.push({ id: eid, land: land.frame, floor: floor.frame, out: end.frame, box: [Math.floor(x0), Math.floor(y0), Math.ceil(x1), Math.ceil(y1)], roi: [Math.max(0, Math.floor(x0 - M)), Math.min(fmtDef.w, Math.ceil(x1 + M)), Math.max(0, Math.floor(y0 - M)), Math.min(fmtDef.h, Math.ceil(y1 + M))] });
  }
  console.log(JSON.stringify({ durationFrames: s.durationFrames, fps: s.clock.fps, w: fmtDef.w, h: fmtDef.h, windows }, null, 1));
} else if (cmd === "compare") {
  // Same event, not same time: each version's own frame for the event id, shown side by side with the ref on the left.
  await ensureHistory();
  const [ref, ...ids] = rest;
  if (!ref || !ids.length) throw new Error("usage: ./movas compare <ref> <event>...");
  const old = await scoreAt(ref);
  try {
    const sOld = compile(old), sNow = compile();
    const pairs = ids.map((id) => {
      const a = sOld.events[id], b = sNow.events[id];
      if (!a) throw new Error(`no event ${id} in ${ref}`);
      if (!b) throw new Error(`no event ${id} in the working copy`);
      return { id, a: a.frame as number, b: b.frame as number };
    });
    await stills(old, pairs.map((p) => p.a), `${WORK}/compare/ref`);
    await stills(null, pairs.map((p) => p.b), `${WORK}/compare/now`);
    for (const p of pairs) {
      const out = `${WORK}/compare/${p.id}.png`;
      const x = await sh("ffmpeg", ["-v", "error", "-nostdin", "-y", "-i", `${WORK}/compare/ref/${String(p.a).padStart(5, "0")}.png`, "-i", `${WORK}/compare/now/${String(p.b).padStart(5, "0")}.png`, "-filter_complex", "hstack", "-frames:v", "1", out]);
      if (!x.ok) throw new Error(x.err.slice(0, 300));
      console.log(`${p.id}: ${ref} f${p.a}, now f${p.b}, ${out}`);
    }
  } finally { await Deno.remove(old.replace(/\/film$/, ""), { recursive: true }); }
} else if (cmd === "rebuild") {
  // Checks a saved version of the film out under .work, renders it with this tool and --nocache, and says whether the bytes equal --expect.
  await ensureHistory();
  const [ref, out, ...flags] = rest;
  if (!ref || !out) throw new Error("usage: ./movas rebuild <ref> <out> [--expect=sha256] [render flags]");
  const expect = flags.find((f) => f.startsWith("--expect="))?.slice("--expect=".length);
  const renderFlags = flags.filter((f) => !f.startsWith("--expect="));
  const commit = (await git("rev-parse", "--verify", "--quiet", `${ref}^{commit}`)).out.trim();
  if (!commit) throw new Error(`no saved version ${ref}`);
  const dir = `${WORK}/rebuild/${commit.slice(0, 12)}`;
  await Deno.remove(dir, { recursive: true }).catch(() => {});
  await Deno.mkdir(dir, { recursive: true });
  await archiveTo(commit, TRACKED, dir);
  const outAbs = out.startsWith("/") ? out : `${Deno.cwd()}/${out}`;
  const t0 = performance.now();
  const o = await new Deno.Command(`${HERE}/render.sh`, { args: [`--port=${PORT}`, `--dbg=${DBG}`, `--work=${WORK}`, `--public=${PUBLIC}`, "--nocache", "--timeout=600", `--out=${outAbs}`, ...renderFlags], cwd: dir, stdout: "piped", stderr: "piped", env: { MOVAS_WORK: WORK, MOVAS_FILM: dir } }).output();
  const secs = (performance.now() - t0) / 1000;
  if (!o.success) { for (const l of pageLogs(o.stdout)) console.log(l); console.error(errText(o.stderr)); Deno.exit(1); }
  const got = await sha256File(outAbs);
  console.log(`rebuilt ${commit.slice(0, 12)} in ${secs.toFixed(1)} s: ${outAbs} sha256 ${got}`);
  if (expect !== undefined) {
    if (got === expect) console.log("MATCH: the bytes equal --expect.");
    else { console.log(`DIFFER: expected ${expect}.`); Deno.exit(1); }
  }
} else if (cmd === "doctor") {
  Deno.exit(await doctor(rest));
} else if (cmd === "probe") {
  // Writes film/probe.json: the length and size of every vo and clip file, read from the file. Clips also get their frames extracted.
  const film = loadFilm(FILM), out: Record<string, any> = {};
  const used = Object.values<any>(film.scenes).flatMap((sc: any) => sc.lines.filter((l: any) => (l.verb === "vo" || l.verb === "clip") && l.kv.file).map((l: any) => [l.verb, l.kv.file]));
  for (const [verb, file] of used as [string, string][]) {
    const full = `${PUBLIC}/${file}`, o = await sh("ffprobe", ["-v", "error", "-show_entries", "format=duration:stream=width,height,r_frame_rate,codec_type", "-of", "json", full]);
    if (!o.ok) { console.error(`cannot read ${full}: ${o.err.slice(0, 200)}`); Deno.exit(1); }
    const j = JSON.parse(o.out), v = j.streams.find((x: any) => x.codec_type === "video");
    const e: any = { duration: parseFloat(j.format.duration) };
    if (v) {
      const [a, b] = v.r_frame_rate.split("/").map(Number);
      e.w = v.width; e.h = v.height; e.fps = a / (b || 1);
      const hash = [...new Uint8Array(await crypto.subtle.digest("SHA-256", await Deno.readFile(full)))].slice(0, 8).map((x) => x.toString(16).padStart(2, "0")).join("");
      const dir = `${WORK}/frames/${hash}`; e.frames = `/frames/${hash}`;
      try { await Deno.stat(`${dir}/00001.jpg`); } catch {
        await Deno.mkdir(dir, { recursive: true });
        const x = await sh("ffmpeg", ["-v", "error", "-nostdin", "-y", "-i", full, "-q:v", "2", "-fps_mode", "passthrough", `${dir}/%05d.jpg`]);
        if (!x.ok) { console.error(x.err.slice(0, 300)); Deno.exit(1); }
      }
    }
    out[file] = e;
  }
  Deno.writeTextFileSync(`${FILM}/probe.json`, JSON.stringify(out, null, 1));
  console.log(`probe.json: ${Object.keys(out).length} files, ${Object.values<any>(out).reduce((n, e) => n + e.duration, 0).toFixed(2)} s in all`);
} else if (cmd === "save") {
  const t0 = performance.now(), id = await save(rest.join(" ") || "save");
  console.log(`${id}   saved with its known issues in ${((performance.now() - t0) / 1000).toFixed(1)} s (${KNOWN})`);
}
else if (cmd === "log") { await ensureHistory(); console.log((await git("log", "--format=%h %cI %s", "-n", "20")).out.trim()); }
else if (cmd === "undo") {
  await ensureHistory();
  // With nothing unsaved (a clean do saves its version), undo goes back to the version before the last save.
  if (!(await git("status", "--porcelain", "--", ...TRACKED)).out.trim()) {
    const prev = (await git("rev-parse", "--short=12", "--verify", "--quiet", "HEAD~1")).out.trim();
    if (!prev) { console.error("nothing to undo: the last saved version is the first one."); Deno.exit(1); }
    const last = (await git("rev-parse", "--short=12", "HEAD")).out.trim();
    const r = await git("reset", "--hard", prev);
    if (!r.ok) throw new Error(r.err);
    console.log(`film is back at ${prev}, the version before the last save, programs included (the undone version is kept as ${last}). Run ./movas do to check it; ./movas undo again goes back one more version.`);
    Deno.exit(0);
  }
  // The film, programs included, goes back to the last saved version. Uncommitted work is saved first, so undo cannot lose it.
  const keep = await save("autosave before undo");
  const back = (await git("rev-parse", "--short=12", `${keep}~1`)).out.trim();
  const r = await git("reset", "--hard", back);
  if (!r.ok) throw new Error(r.err);
  console.log(`film is back at ${back}, the last saved version, programs included (the unsaved work is kept as ${keep}). ./movas undo again goes back one more version.`);
} else if (cmd === "diff") {
  await ensureHistory();
  const [a = "HEAD", b] = rest, da = await scoreAt(a), db = b ? await scoreAt(b) : FILM;
  console.log(impactText(impact(compile(da), compile(db))));
} else if (cmd === "options") {
  console.error("options is now ./movas do <scene>.<id> --why");
  Deno.exit(2);
} else if (cmd === "do" && rest.includes("--why")) {
  // The choices for one line, each with its cost against the saved version, ranked. Nothing changes unless --take= picks one. The logic is in options.ts.
  const { options } = await import("./options.ts");
  const { doCmd } = await import("./do.ts");
  Deno.exit(await options(rest.filter((a) => a !== "--why"), { FILM, WORK, PUBLIC, hasSaved: async () => { await ensureHistory(); return (await git("rev-parse", "--verify", "--quiet", "HEAD")).ok; }, scoreAt, planFor, analyse, runDo: (a) => doCmd(a, doCtx()) }));
} else if (cmd === "film") {
  // The film as text: outline, meaning facts, motion, sound, claims. No model. --file= names the encoded film, otherwise the last preview. --section=outline,flags,facts,motion,sound,ledger.
  const { buildReport, readScan } = await import("./film.ts");
  const { MeaningError, readMeaning } = await import("./rules.ts");
  let meaning: any;
  try { meaning = readMeaning(FILM, `${HERE}/tool`); } catch (e) { if (e instanceof MeaningError) { console.error(`film/meaning.txt or a pack it names: ${e.message}`); Deno.exit(2); } throw e; }
  const opt = (k: string) => rest.find((a) => a.startsWith(`--${k}=`))?.slice(k.length + 3);
  const s = compile(), errs = s.problems.filter((p: any) => p.level === "error");
  if (errs.length) { console.error("the film has errors: run ./movas check first"); Deno.exit(1); }
  const key = await planKey(null), scan = `${WORK}/film-scan-${key}.jsonl`, checksPath = `${WORK}/film-checks-${key}.json`;
  await Deno.mkdir(WORK, { recursive: true });
  try { await Deno.stat(scan); } catch {
    const o = await render(["--planOnly", `--scanOut=${scan}.tmp`, `--checksOut=${checksPath}`, "--timeout=180"]);
    if (!o.success) { await Deno.remove(`${scan}.tmp`).catch(() => {}); console.error(new TextDecoder().decode(o.stderr).slice(-1500)); Deno.exit(1); }
    await Deno.rename(`${scan}.tmp`, scan);
  }
  const fm = s.film.formats[s.film.defaultFormat], file = opt("file") ?? `${WORK}/out/preview.mp4`;
  let px: any = null;
  if (!rest.includes("--nofile")) {
    let fileOk = false; try { await Deno.stat(file); fileOk = true; } catch { /* none yet */ }
    if (fileOk) {
      // A sound attached to an event is measured against the event's frame, so an offset written on the sound counts as off its cue.
      // The bed alone, from the render's own mix and options (runtime/render.ts startAudio), so the onset pass can subtract it. Cached by its inputs.
      const mixOpts = mixOptsOf(s);
      let bed: string | undefined;
      if (s.film.music) {
        const bedKey = (await sha256Hex(new TextEncoder().encode(JSON.stringify({ ducks: s.ducks, duckSpans: s.duckSpans ?? [], clock: s.clock, trim: s.trimBeats, n: s.durationFrames, o: { ...mixOpts, root: "", cache: "" }, bed: await sha256File(`${PUBLIC}/${s.film.music.file}`), mix: await sha256File(`${HERE}/runtime/mix.ts`) })))).slice(0, 24);
        bed = `${WORK}/film-bed-${bedKey}.f32`;
        try { await Deno.stat(bed); } catch {
          const { mix } = await import("../runtime/mix.ts");
          const { stems } = await mix({ ...s, sfx: [] }, mixOpts);
          await Deno.writeFile(`${bed}.tmp`, new Uint8Array(stems.bed.buffer)); await Deno.rename(`${bed}.tmp`, bed);
        }
      }
      const spec = { fps: s.clock.fps, scenes: s.scenes.map((x: any) => ({ id: x.id, from: x.startFrame, to: x.endFrame })), sfx: s.sfx.map((x: any) => ({ key: x.key, frame: x.frame, cue: s.events[x.at.slice(1)]?.frame ?? x.frame, cls: x.cls, file: x.file, path: `${PUBLIC}/${x.file}`, gain: x.vol * mixOpts.sfxGain })), bed, capFrames: mixOpts.capFrames, ...(s.clock.isBeat ? { beat: { first: s.clock.first, fpb: s.clock.fpb, perBar: s.clock.beatsPerBar } } : {}) };
      const pxKey = (await sha256Hex(new TextEncoder().encode(JSON.stringify(spec) + await sha256File(file) + await sha256File(`${HERE}/tool/film_px.py`)))).slice(0, 24), out = `${WORK}/film-px-${pxKey}.json`;
      try { await Deno.stat(out); } catch {
        const specPath = `${out}.spec`; Deno.writeTextFileSync(specPath, JSON.stringify(spec));
        const r = await sh("python3", ["-B", `${HERE}/tool/film_px.py`, file, `--spec=${specPath}`, `--out=${out}`]);
        if (!r.ok) { console.error(`pixel and sound pass failed: ${r.err.slice(-600)}`); Deno.exit(1); }
      }
      px = JSON.parse(Deno.readTextFileSync(out));
    }
  }
  const sections = new Set((opt("section") ?? "all").split(","));
  const text = buildReport({ s, checks: JSON.parse(Deno.readTextFileSync(checksPath)), rows: readScan(scan), meaning, px, sections, W: fm.w, H: fm.h });
  console.log(text);
  console.error(`film report: ${text.length} characters, about ${Math.round(text.length / 3.5)} tokens by characters over 3.5.`);
} else if (cmd === "do") {
  const { doCmd } = await import("./do.ts");
  Deno.exit(await doCmd(rest, doCtx()));
} else console.log("usage: movas version | brief [scene] | help [scene|programs|rules] | check [--full] | report | probe | timeline | at <q> | look <q>... | render | save <msg> | log | undo | diff <a> [b] | do <scene>.<id> [words|key=value|--why] | compare <ref> <event>... | rebuild <ref> <out> [--expect=sha256] | doctor [--freeze|--restore] | windows | film [--section=] [--file=] | leak | test-rules | test-ops");
