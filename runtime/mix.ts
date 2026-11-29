// Audio as data. The mix is arithmetic over decoded clips: one bed, stems by class, gains from the solved score.
// Numbers from the audio lab: mono sources play at 0 dB; SFX rows are cut at sfxcap; one bed gain per film frame.
const SR = 48000;
const run = async (cmd: string[]) => { const p = await new Deno.Command(cmd[0], { args: cmd.slice(1), stdout: "piped", stderr: "piped" }).output(); if (!p.success) throw new Error(new TextDecoder().decode(p.stderr)); return p.stdout; };
async function decode(file: string, cacheDir: string): Promise<Float32Array> {
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", await Deno.readFile(file)));
  const key = `${file.replace(/[^a-z0-9._-]/gi, "_")}.${[...digest.slice(0, 8)].map((x) => x.toString(16).padStart(2, "0")).join("")}.f32`;
  const cached = `${cacheDir}/${key}`;
  try { const b = await Deno.readFile(cached); return new Float32Array(b.buffer, b.byteOffset, b.byteLength / 4); } catch { /* decode below */ }
  const probe = new TextDecoder().decode(await run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=channels", "-of", "csv=p=0", file])).trim();
  const af = probe === "1" ? ["-af", "pan=stereo|c0=c0|c1=c0"] : [];
  const raw = await run(["ffmpeg", "-v", "error", "-nostdin", "-i", file, ...af, "-ar", String(SR), "-ac", "2", "-f", "f32le", "-"]);
  await Deno.mkdir(cacheDir, { recursive: true }); await Deno.writeFile(cached, raw);
  const copy = new Uint8Array(raw); return new Float32Array(copy.buffer, 0, copy.byteLength / 4);
}
/** A media path: the public folder first, then the film's own folder (film/audio/mix.wav and the like). */
export const at = (o: { root: string; alt?: string }, f: string) => { const p = `${o.root}/${f}`; if (!o.alt) return p; for (const q of [p, `${o.alt}/${f}`, `${o.alt}/film/${f}`]) { try { Deno.statSync(q); return q; } catch { /* next candidate */ } } return p; };
export type MixOpts = { root: string; alt?: string; cache: string; music: any; sfxGain: number; duckFloor: number; release: number; capFrames: number; gains?: Record<string, number> };
/** Returns stems and their sum as interleaved float32 stereo. A changed row costs only its own addition. */
export async function mix(solved: any, o: MixOpts) {
  const fps = solved.clock.fps ?? 30, spf = SR / fps, n = solved.durationFrames, L = Math.round(n * spf);
  const stems: Record<string, Float32Array> = { bed: new Float32Array(L * 2), impact: new Float32Array(L * 2), ui: new Float32Array(L * 2), synth: new Float32Array(L * 2), vo: new Float32Array(L * 2) };
  // Bed: one gain per frame. A film may have no music at all.
  const bed = o.music ? await decode(at(o, o.music.file), o.cache) : new Float32Array(0);
  const fin = Math.round((o.music?.fadein ?? 0) * fps), fout = Math.round((o.music?.fadeout ?? 0) * fps);
  const duck = new Float64Array(n); for (const h of solved.ducks) for (let f = Math.max(0, h - 1); f < Math.min(n, h + o.release * 5); f++) { const t = f - h; duck[f] = Math.max(duck[f], t < 1 ? 1 : Math.exp(-(t - 1) / o.release)); }
  for (const sp of solved.duckSpans ?? []) for (let f = Math.max(0, sp.from - 3); f < Math.min(n, sp.to + o.release); f++) duck[f] = 1;
  const trim = Math.round(solved.trimBeats * (spf * (solved.clock.fpb ?? 15)));
  const B = stems.bed;
  for (let f = 0; f < n; f++) {
    const fade = Math.min(1, fin ? f / fin : 1) * Math.min(1, fout ? (n - 1 - f) / (fout - 1) : 1);
    const g = (o.music?.gain ?? 1) * fade * (1 - (1 - o.duckFloor) * duck[f]);
    const a = Math.round(f * spf), z = Math.round((f + 1) * spf);
    for (let s = a; s < z; s++) { const j = (s + trim) * 2; if (j >= 0 && j + 1 < bed.length) { B[s * 2] = bed[j] * g; B[s * 2 + 1] = bed[j + 1] * g; } }
  }
  // Rows.
  const capS = Math.round(o.capFrames * spf);
  const clips = new Map<string, Float32Array>();
  for (const r of solved.sfx) {
    let c = clips.get(r.file); if (!c) { c = await decode(at(o, r.file), o.cache); clips.set(r.file, c); }
    const T = stems[r.cls] ?? stems.ui, s = Math.max(0, Math.round(r.frame * spf) + (r.nudge ?? 0)), len = Math.min(r.cls === "vo" ? Infinity : capS, c.length / 2, L - s), g = r.vol * o.sfxGain * (o.gains?.[r.cls] ?? 1);
    for (let i = 0; i < len * 2; i++) T[s * 2 + i] += c[i] * g;
  }
  const sum = new Float32Array(L * 2); for (const k in stems) { const t = stems[k]; for (let i = 0; i < L * 2; i++) sum[i] += t[i]; }
  return { stems, sum, L, ...levelOf(sum, fps) };
}
export type Level = { peakDb: number | null; clipRuns: number[][]; clipSamples: number };
/** The sum's peak in dBFS and the frame runs where it reaches full scale. The format cannot carry |x| >= 1, so the encoder clips there. */
export const levelOf = (sum: Float32Array, fps: number): Level => {
  const spf = SR / fps, clipRuns: number[][] = []; let p = 0, clipSamples = 0;
  for (let i = 0; i < sum.length; i++) {
    const a = Math.abs(sum[i]); if (a > p) p = a;
    if (a >= 1) { clipSamples++; const f = Math.floor((i >> 1) / spf), r = clipRuns[clipRuns.length - 1]; if (r && f <= r[1] + 1) r[1] = f; else clipRuns.push([f, f]); }
  }
  return { peakDb: p ? Math.round(200 * Math.log10(p)) / 10 : null, clipRuns, clipSamples };
};
/** What the sum reads, as a key: rows by frame, file, volume and class (not by line), the bed's ducks, the options, the files' sizes, this code. */
export const mixKey = async (solved: any, o: MixOpts) => {
  const files = [...new Set([...solved.sfx.map((r: any) => r.file), o.music?.file].filter(Boolean))].sort();
  const sized = await Promise.all(files.map(async (f) => `${f}:${(await Deno.stat(at(o, f))).size}`));
  const code = await Deno.readFile(new URL(import.meta.url));
  const j = JSON.stringify({ sfx: solved.sfx.map((r: any) => [r.frame, r.file, r.vol, r.cls, ...(r.nudge ? [r.nudge] : [])]), ducks: solved.ducks, duckSpans: solved.duckSpans ?? [], clock: solved.clock, trim: solved.trimBeats, n: solved.durationFrames, o: { ...o, root: "", alt: "", cache: "" }, sized });
  const hex = async (b: BufferSource) => [...new Uint8Array(await crypto.subtle.digest("SHA-256", b))].map((x) => x.toString(16).padStart(2, "0")).join("");
  return (await hex(new TextEncoder().encode(j + await hex(code)))).slice(0, 24);
};
/** A mix's level, kept by its key in `dir`. A miss mixes in process only when `run` allows it: the clips' first decode costs ffmpeg calls. */
export const levelFor = async (solved: any, o: MixOpts, dir: string, run: boolean): Promise<Level | null> => {
  const path = `${dir}/${await mixKey(solved, o)}.json`;
  try { return JSON.parse(await Deno.readTextFile(path)); } catch { /* mix below */ }
  if (!run) return null;
  const { peakDb, clipRuns, clipSamples } = await mix(solved, o);
  await putLevel(path, { peakDb, clipRuns, clipSamples });
  return { peakDb, clipRuns, clipSamples };
};
/** Written by rename, so a reader never sees half a file. */
export const putLevel = async (path: string, lv: Level) => {
  await Deno.mkdir(path.slice(0, path.lastIndexOf("/")), { recursive: true });
  await Deno.writeTextFile(`${path}.tmp`, JSON.stringify(lv)); await Deno.rename(`${path}.tmp`, path);
};
