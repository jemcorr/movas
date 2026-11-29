// Deno -> ffmpeg (rawvideo -> null) transport micro-benchmark. mode: pipe | file
const mode = Deno.args[0], N = parseInt(Deno.args[1] ?? "300"), FB = 1080 * 1920 * 3 / 2;
const bufs = Array.from({ length: 4 }, (_, i) => { const b = new Uint8Array(FB); for (let j = 0; j < FB; j += 4096) b[j] = (i * 7 + j) & 255; return b; });
const ffArgs = (inp: string) => ["-hide_banner", "-v", "info", "-benchmark", "-nostdin", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", "1080x1920", "-r", "30", "-i", inp, "-f", "null", "-"];
const t0 = performance.now();
if (mode === "pipe") {
  const c = new Deno.Command("ffmpeg", { args: ffArgs("-"), stdin: "piped", stdout: "null", stderr: "piped" }).spawn();
  const w = c.stdin.getWriter(); const q: Promise<void>[] = [];
  for (let i = 0; i < N; i++) { while (q.length >= 60) await q.shift(); q.push(w.write(bufs[i & 3])); }
  await Promise.all(q); await w.close(); const o = await c.output(); console.log(new TextDecoder().decode(o.stderr).trim());
} else if (mode === "tcp") {
  const l = Deno.listen({ hostname: "127.0.0.1", port: 0 }); const port = (l.addr as Deno.NetAddr).port;
  const c = new Deno.Command("ffmpeg", { args: ffArgs(`tcp://127.0.0.1:${port}?recv_buffer_size=${Deno.args[3] ?? 4194304}`), stdout: "null", stderr: "piped" }).spawn();
  const conn = await l.accept(); l.close(); conn.setNoDelay(true);
  const w = conn.writable.getWriter(); const q: Promise<void>[] = [];
  for (let i = 0; i < N; i++) { while (q.length >= 60) await q.shift(); q.push(w.write(bufs[i & 3])); }
  await Promise.all(q); await w.close(); const o = await c.output(); console.log(new TextDecoder().decode(o.stderr).trim());
} else {
  const p = `${Deno.args[2]}/raw.yuv`; const f = Deno.openSync(p, { write: true, create: true, truncate: true });
  for (let i = 0; i < N; i++) { let off = 0; const b = bufs[i & 3]; while (off < b.length) off += f.writeSync(b.subarray(off)); }
  f.close(); const t1 = performance.now();
  const o = await new Deno.Command("ffmpeg", { args: ffArgs(p), stdout: "null", stderr: "piped" }).output(); console.log(new TextDecoder().decode(o.stderr).trim(), `write ${(t1 - t0).toFixed(0)} ms`);
  Deno.removeSync(p);
}
console.log(`${mode} wall ${(performance.now() - t0).toFixed(0)} ms`);
