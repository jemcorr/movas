# T1: each encoder reads its frames from a loopback TCP socket instead of its stdin pipe.
import sys
root = sys.argv[1]; p = f"{root}/runtime/render.ts"; s = open(p).read()
def rep(old, new):
    global s
    assert s.count(old) == 1, old[:80]
    s = s.replace(old, new, 1)
rep('''const encoder = (out: string) => {
  const c = new Deno.Command("ffmpeg", { args: ["-v", "error", "-nostdin", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", `${tw}x${th}`, "-r", String(film.fps), "-i", "-", ''',
'''// Each encoder reads its raw frames from a loopback TCP connection, not from a stdin pipe. A macOS pipe moves at most 64 KB a
// step, so a 3.1 MB frame cost about 50 write and read wakeups on each side; a socket with a 4 MB receive buffer takes it in a
// few. Same frames, same encoder arguments. The writer is a promise: frames queue on it while ffmpeg starts and connects.
const encoder = (out: string) => {
  const l = Deno.listen({ hostname: "127.0.0.1", port: 0 });
  const c = new Deno.Command("ffmpeg", { args: ["-v", "error", "-nostdin", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", `${tw}x${th}`, "-r", String(film.fps), "-i", `tcp://127.0.0.1:${(l.addr as Deno.NetAddr).port}?recv_buffer_size=4194304`, ''')
rep('''"-an", out], stdin: "piped", stdout: "null", stderr: "piped" }).spawn();
  return c;
};''',
'''"-an", out], stdin: "null", stdout: "null", stderr: "piped" }).spawn();
  // An ffmpeg that exits before it connects fails the render with its own words, instead of leaving accept() waiting.
  let connected = false;
  const died = c.status.then(async (st) => { if (!connected) throw new Error(`the encoder exited (code ${st.code}) before it connected: ${new TextDecoder().decode((await c.output()).stderr).trim()}`); return new Promise<never>(() => {}); });
  const writer = (async () => { try { const conn = await Promise.race([l.accept(), died]); connected = true; conn.setNoDelay(true); return conn.writable.getWriter(); } finally { l.close(); } })();
  writer.catch(() => {}); // the frame writes and close() report a failure
  return { child: c, writer };
};''')
rep('''let cur: { child: Deno.ChildProcess; writer: WritableStreamDefaultWriter<Uint8Array>; tmp: string; path: string } | null = null;''',
'''let cur: { child: Deno.ChildProcess; writer: Promise<WritableStreamDefaultWriter<Uint8Array>>; tmp: string; path: string } | null = null;''')
rep('''    const c = chunks[ci], tmp = `${c.path}.tmp.mp4`, child = encoder(tmp), writer = child.stdin.getWriter();''',
'''    const c = chunks[ci], tmp = `${c.path}.tmp.mp4`, { child, writer } = encoder(tmp);''')
rep('''      await k.writer.close();''', '''      await (await k.writer).close();''')
rep('''const wp = cur!.writer.write(buf);''', '''const wp = cur!.writer.then((w) => w.write(buf));''')
open(p, "w").write(s)
print("tcp ok")
