// Runs as the page's frame sender, in a worker. Blink pumps a large WebSocket message into the network service from the
// thread that sent it, a slice each time the pipe drains. On the page's main thread those slices waited behind every
// draw and readback, so the transfer ran in lockstep with the drawing. Here they run on a thread of their own.
// Each frame arrives as a transferred buffer. Only the 16 KB blocks that differ from the previous frame go on the socket, after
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
const ws = new WebSocket(`ws://${location.host}/frames`);
ws.binaryType = "arraybuffer";
const open = new Promise((resolve) => (ws.onopen = resolve));
ws.onerror = () => postMessage({ error: "the frame socket failed" });
// A closed socket drops what it is sent without an error, and the page would wait for acks until the render times out.
ws.onclose = () => postMessage({ error: "the frame socket closed" });
onmessage = async (e) => {
  await open;
  const cur = new Uint8Array(e.data);
  ws.send(delta(cur));
  if (prev) postMessage(prev.buffer, [prev.buffer]);
  prev = cur;
};
