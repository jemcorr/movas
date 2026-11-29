# X: frames cross the page's frame socket as deltas: only the 16 KB blocks that differ from the previous frame.
import sys
root = sys.argv[1]
p = f"{root}/runtime/sender.js"; s = open(p).read()
old = '''// Each frame arrives as a transferred buffer. send() copies it, so the buffer goes straight back to the page for the next frame.
'''
new = '''// Each frame arrives as a transferred buffer. Only the 16 KB blocks that differ from the previous frame go on the socket, after
// a header: frame length, block size, one flag byte a block. render.ts rebuilds the whole frame from the one before, so the
// encoder gets the same bytes. In the benchmark film 18% of the blocks change from frame to frame. The buffer of the frame
// before goes back to the page for its next frame; this one is kept to compare the next frame with.
const BLOCK = 16384; // a multiple of 4
let prev = null;
const delta = (cur) => {
  const n = cur.length, nb = Math.ceil(n / BLOCK), W = BLOCK >>> 2, flags = new Uint8Array(nb);
  let bytes = 0;
  if (prev && prev.length === n) {
    const a = new Uint32Array(cur.buffer, cur.byteOffset, n >>> 2), b = new Uint32Array(prev.buffer, prev.byteOffset, n >>> 2);
    for (let k = 0; k < nb; k++) {
      const o = k * W, e = Math.min(a.length, o + W); let i = o;
      while (i < e && a[i] === b[i]) i++;
      let diff = i < e;
      if (!diff && k === nb - 1) for (let j = a.length * 4; j < n; j++) if (cur[j] !== prev[j]) { diff = true; break; }
      if (diff) { flags[k] = 1; bytes += Math.min(BLOCK, n - k * BLOCK); }
    }
  } else { flags.fill(1); bytes = n; }
  const head = 8 + nb, msg = new Uint8Array(head + bytes), dv = new DataView(msg.buffer);
  dv.setUint32(0, n, true); dv.setUint32(4, BLOCK, true); msg.set(flags, 8);
  for (let k = 0, o = head; k < nb; k++) if (flags[k]) { const a0 = k * BLOCK, a1 = Math.min(n, a0 + BLOCK); msg.set(cur.subarray(a0, a1), o); o += a1 - a0; }
  return msg;
};
'''
assert s.count(old) == 1; s = s.replace(old, new, 1)
old = '''  ws.send(e.data);
  postMessage(e.data, [e.data]);
};'''
new = '''  const cur = new Uint8Array(e.data);
  ws.send(delta(cur));
  if (prev) postMessage(prev.buffer, [prev.buffer]);
  prev = cur;
};'''
assert s.count(old) == 1; s = s.replace(old, new, 1)
open(p, "w").write(s)

p = f"{root}/runtime/render.ts"; s = open(p).read()
old = '''  sockets["/frames"] = (fs) => {
    fs.binaryType = "arraybuffer";
    fs.onmessage = (e) => { if (typeof e.data === "string") reject(new Error("protocol: text on the frame socket")); else onFrame(new Uint8Array(e.data)); };'''
new = '''  // Frames arrive as deltas from the page's sender (runtime/sender.js): frame length, block size, a flag byte a block, then the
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
    fs.onmessage = (e) => { if (typeof e.data === "string") { reject(new Error("protocol: text on the frame socket")); return; } let f: Uint8Array<ArrayBuffer>; try { f = undelta(new Uint8Array(e.data)); } catch (err) { reject(err); return; } onFrame(f); };'''
assert s.count(old) == 1; s = s.replace(old, new, 1)
open(p, "w").write(s)
print("delta ok")
