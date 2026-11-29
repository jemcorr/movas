const n = 1080*1920*3/2/4, a = new Uint32Array(n), b = new Uint32Array(n);
for (let i = 0; i < n; i++) { a[i] = b[i] = (i * 2654435761) >>> 0; }
const B = 4096; // words per block (16 KB)
const flags = new Uint8Array(Math.ceil(n / B));
function cmp(x, y) { let c = 0; for (let k = 0, o = 0; o < n; k++, o += B) { const e = Math.min(n, o + B); let i = o; for (; i < e; i++) if (x[i] !== y[i]) break; flags[k] = i < e ? 1 : 0; c += flags[k]; } return c; }
for (let w = 0; w < 50; w++) cmp(a, b);
let t0 = performance.now(); for (let r = 0; r < 200; r++) cmp(a, b); console.log("equal frames ms/frame", ((performance.now() - t0) / 200).toFixed(3));
