// Does a rebuilt bed follow the cut? A film whose sound is one premixed file it builds itself (a bed with its cues baked
// in) has no sound rows, so the row checks cannot see a cue that stayed behind when its moment moved. When a hand edit
// changes such a bed, the saved bed is compared with the new one in 512-sample blocks, each block moved as the score
// events around it moved: between two events that moved by the same frames, the sound should be the same samples. A
// stretch between events that moved apart (squeezed or stretched by hand) is not compared.
const SR = 48000, N = 512;

const run = async (cmd: string[]) => { const p = await new Deno.Command(cmd[0], { args: cmd.slice(1), stdout: "piped", stderr: "piped" }).output(); if (!p.success) throw new Error(new TextDecoder().decode(p.stderr)); return p.stdout; };
/** A sound file as mono float32 at 48 kHz. */
export const decodeMono = async (file: string): Promise<Float32Array> => {
  const raw = new Uint8Array(await run(["ffmpeg", "-v", "error", "-nostdin", "-i", file, "-ar", String(SR), "-ac", "1", "-f", "f32le", "-"]));
  return new Float32Array(raw.buffer, 0, raw.byteLength >> 2);
};

export type Anchor = { id: string; frame: number };
/** A run of blocks where the new bed differs from the saved one moved with its events. Sample positions in each bed. */
export type Run = { near: string; shift: number; was: number; want: number; len: number; lost: boolean; diff: Float32Array };
export type Follow = { blocks: number; skipped: number; runs: Run[]; moves: { from: Run; to: Run; by: number }[] };

/** The first sample whose magnitude passes a quarter of the run's peak: where its sound starts. */
const start = (d: Float32Array) => { let p = 0; for (const x of d) p = Math.max(p, Math.abs(x)); let i = 0; while (i < d.length && Math.abs(d[i]) < p / 4) i++; return i; };

export const follow = (a: Float32Array, b: Float32Array, before: Anchor[], now: Anchor[], fps: number): Follow => {
  const spf = SR / fps, nowAt = new Map(now.map((e) => [e.id, e.frame]));
  const ev = before.filter((e) => nowAt.has(e.id)).map((e) => ({ id: e.id, was: e.frame, d: nowAt.get(e.id)! - e.frame })).sort((x, y) => x.was - y.was);
  const res: Follow = { blocks: 0, skipped: 0, runs: [], moves: [] };
  if (!ev.length) return res;
  let cur: Run | null = null;
  // Segments: before the first event (moved with it), between each pair, after the last (moved with it).
  const end = a.length / spf;
  const seg = [{ p: { ...ev[0], was: 0 }, q: ev[0] }, ...ev.slice(0, -1).map((p, i) => ({ p, q: ev[i + 1] })), { p: ev[ev.length - 1], q: { ...ev[ev.length - 1], was: end } }];
  for (const { p, q } of seg) {
    const lo = Math.round(p.was * spf), hi = Math.round(q.was * spf);
    cur = null;
    if (hi <= lo) continue;
    if (p.d !== q.d) { res.skipped += Math.max(0, Math.floor((hi - lo) / N)); continue; }
    const D = Math.round((p.was + p.d) * spf) - lo;
    for (let s = lo; s + N <= Math.min(hi, a.length); s += N) {
      res.blocks++;
      let ea = 0, eb = 0, ed = 0;
      for (let k = s; k < s + N; k++) { const x = a[k], y = b[k + D] ?? 0; ea += x * x; eb += y * y; ed += (x - y) * (x - y); }
      // Different: the residual is above -80 dBFS and above -30 dB of the block. A rebuild from the same formulas is exact.
      if (!(ed / N > 1e-8 && ed > 1e-3 * Math.max(ea, eb))) { cur = null; continue; }
      if (cur && cur.was + cur.len === s && cur.shift === p.d) { cur.len += N; continue; }
      cur = { near: p.id, shift: p.d, was: s, want: s + D, len: N, lost: ea >= eb, diff: new Float32Array(0) };
      res.runs.push(cur);
    }
  }
  // Each run's difference (new minus saved), from its start: a sound that moved shows as a lost run and a found run
  // whose differences cancel.
  const W = 2048;
  for (const r of res.runs) { const d = new Float32Array(W); for (let k = 0; k < W; k++) d[k] = (b[r.want + k] ?? 0) - (a[r.was + k] ?? 0); r.diff = d; }
  const used = new Set<Run>();
  for (const l of res.runs.filter((r) => r.lost)) {
    let best: { to: Run; by: number; e: number } | null = null;
    for (const f of res.runs) {
      if (f.lost || used.has(f)) continue;
      const sl = start(l.diff), sf = start(f.diff); let e = 0, n = 0;
      for (let k = 0; k + Math.max(sl, sf) < W; k++) { const x = l.diff[sl + k], y = f.diff[sf + k]; e += (x + y) * (x + y); n += x * x + y * y; }
      const by = (f.want + sf) - (l.want + sl);
      if (n && e / n < 0.1 && Math.abs(by) <= 4 * SR && (!best || e / n < best.e)) best = { to: f, by, e: e / n };
    }
    if (best) { used.add(best.to); used.add(l); res.moves.push({ from: l, to: best.to, by: best.by }); }
  }
  return res;
};

/** The lines `do` prints, and how many places differ. `name` is the bed's path as the score writes it. */
export const followLines = (f: Follow, name: string, fps: number): { lines: string[]; misses: number } => {
  const spf = SR / fps, fr = (x: number) => `f${Math.floor(x / spf)} (${(x / SR).toFixed(2)} s)`;
  const sh = (d: number) => `${d >= 0 ? "+" : ""}${d} f`;
  const skip = f.skipped ? ` Between events that moved apart, ${(f.skipped * N / SR).toFixed(1)} s are not compared.` : "";
  const paired = new Set(f.moves.flatMap((m) => [m.from, m.to]));
  const lone = f.runs.filter((r) => !paired.has(r));
  const misses = f.moves.length + lone.length;
  if (!f.blocks) return { lines: [`  bed: ${name} changed, and no stretch of it could be compared with the saved bed: every stretch lies between events that moved apart.`], misses: 0 };
  if (!misses) return { lines: [`  bed: ${name} changed; ${(f.blocks * N / SR).toFixed(1)} s of it compared with the saved bed, moved as the score events moved, and it matches.${skip}`], misses };
  const out = [`  bed: ${name} changed, and in ${misses} place${misses > 1 ? "s" : ""} its sound is not where the score events around it moved (the saved bed, moved with its events, against the new one).${skip}`];
  if (f.blocks >= 40 && f.runs.reduce((s, r) => s + r.len / N, 0) > f.blocks / 2) out.push(`  bed: most of the bed differs. Fine for music that runs free of the cut or was remade; a cue baked into the bed may be out of place.`);
  const rows = [
    ...f.moves.map((m) => `  bed: the sound by ${m.from.near} (${sh(m.from.shift)}) should be at ${fr(m.from.want + start(m.from.diff))}; the new bed has it at ${fr(m.from.want + start(m.from.diff) + m.by)}, ${m.by > 0 ? "+" : ""}${m.by} samples (${(m.by / spf).toFixed(1)} f) off.`),
    ...lone.map((r) => `  bed: by ${r.near} (${sh(r.shift)}), at ${fr(r.want)} for ${((r.len) / SR * 1000).toFixed(0)} ms, the new bed ${r.lost ? "lacks a sound the saved bed had there" : "has a sound the saved bed did not"}.`),
  ];
  out.push(...rows.slice(0, 5));
  if (rows.length > 5) out.push(`  bed: ${rows.length - 5} more.`);
  out.push(`  bed: if the note changed these sounds, this is expected; if not, put them where their events are and run ./movas do again.`);
  return { lines: out, misses };
};
