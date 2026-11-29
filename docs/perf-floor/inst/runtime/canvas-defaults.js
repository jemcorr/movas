// Classic script, run before any module: every 2D context made on the page starts with the text defaults movas's own
// text op uses. With Blink's default fontKerning ("auto") canvas text is shaped word by word, so kerning and contextual
// alternates never reach across a space (Inter's raised + and = between digits, for one). A program that wants other
// defaults sets them on its context; this runs once per context, at creation and after reset().
(() => {
  const made = new WeakSet();
  const apply = (ctx) => { ctx.fontKerning = "normal"; return ctx; };
  for (const C of [globalThis.HTMLCanvasElement, globalThis.OffscreenCanvas]) {
    if (!C) continue;
    const get = C.prototype.getContext;
    C.prototype.getContext = function (type, ...rest) {
      const ctx = get.call(this, type, ...rest);
      if (ctx && (type === "2d") && !made.has(ctx)) { made.add(ctx); apply(ctx); }
      return ctx;
    };
  }
  for (const P of [globalThis.CanvasRenderingContext2D, globalThis.OffscreenCanvasRenderingContext2D]) {
    if (!P || !P.prototype.reset) continue;
    const reset = P.prototype.reset;
    P.prototype.reset = function () { reset.call(this); apply(this); };
  }
  // A font asking for a weight or style the public fonts/ folder lacks draws the browser's nearest face, which looks
  // right at a glance. Warn once per family, weight and style (as a "page log:" line); the faces are known once page.js
  // has the job (globalThis.__movasFonts).
  const warned = new Set(), named = { normal: 400, bold: 700, lighter: 300, bolder: 700 };
  for (const P of [globalThis.CanvasRenderingContext2D, globalThis.OffscreenCanvasRenderingContext2D]) {
    const d = P && Object.getOwnPropertyDescriptor(P.prototype, "font");
    if (!d?.set) continue;
    Object.defineProperty(P.prototype, "font", { ...d, set(v) {
      d.set.call(this, v);
      const faces = globalThis.__movasFonts; if (!faces?.length || warned.has(v)) return;
      warned.add(v);
      const m = /^\s*((?:italic|oblique|normal|small-caps|\d{3}|bold|bolder|lighter|\s)*)\s*[\d.]+(?:px|pt|em|rem)(?:\/\S+)?\s+["']?([^,"']+)/i.exec(v); if (!m) return;
      const norm = (x) => x.toLowerCase().replace(/[\s_-]+/g, "");
      const toks = m[1].toLowerCase().split(/\s+/), fam = norm(m[2].trim());
      const weight = +(toks.find((t) => /^\d{3}$/.test(t)) ?? named[toks.find((t) => t in named && t !== "normal") ?? "normal"]);
      const style = toks.includes("italic") || toks.includes("oblique") ? "italic" : "normal";
      const have = faces.filter((f) => [f.family, ...(f.aliases ?? [])].some((n) => norm(n) === fam));
      if (!have.length || have.some((f) => f.weight === weight && f.style === style)) return;
      const key = `${fam}|${weight}|${style}`; if (warned.has(key)) return; warned.add(key);
      console.warn(`font: ${m[2].trim()} ${weight}${style === "italic" ? " italic" : ""} is not in the public fonts/ folder, so the browser draws the nearest face. Faces there: ${have.map((f) => f.weight + (f.style === "italic" ? " italic" : "")).join(", ")}.`);
    } });
  }
  // Two program-canvas pitfalls no check sees, each warned as a "page log:" line. The compositor's own contexts are in
  // __movasOwnCtx and are skipped; nothing is warned before page.js has the job.
  // 1. Text drawn across the left or right edge of its canvas is cut off there (a textAlign left over from an earlier
  //    draw, a wrong anchor). Text wholly outside is not drawn at all and is not warned; text across the top or bottom
  //    edge is not warned either, as scrolling text crosses those on purpose. At most 8 warnings, one per anchor (alignment and x on the canvas).
  // 2. "lighter" on a 2D canvas adds in 8 bits per channel and clips at 255, so light summed past white is lost before
  //    any later blur or bloom reads it. Warned once.
  const own = globalThis.__movasOwnCtx = new WeakSet(), cut = new Set(), metrics = new Map();
  let lighterWarned = false;
  const short = (s) => (s.length > 40 ? s.slice(0, 39) + "…" : s);
  for (const P of [globalThis.CanvasRenderingContext2D, globalThis.OffscreenCanvasRenderingContext2D]) {
    if (!P) continue;
    for (const name of ["fillText", "strokeText"]) {
      const draw = P.prototype[name];
      P.prototype[name] = function (text, x, y, maxWidth) {
        draw.apply(this, arguments);
        if (cut.size >= 8 || own.has(this) || !globalThis.__movasFonts) return;
        try { audit(this, text, +x, +y, maxWidth); } catch { /* the audit never fails a draw */ }
      };
    }
    const audit = (ctx, text, x, y, maxWidth) => {
      const s = String(text); if (!s.trim()) return;
      const k = `${ctx.font}|${ctx.textAlign}|${ctx.direction}|${ctx.letterSpacing}|${s}`;
      let m = metrics.get(k);
      if (!m) { const r = ctx.measureText(s); m = [r.actualBoundingBoxLeft, r.actualBoundingBoxRight, r.width]; if (metrics.size > 4000) metrics.clear(); metrics.set(k, m); }
      const sq = maxWidth !== undefined && m[2] > maxWidth ? maxWidth / m[2] : 1;
      const l = x - m[0] * sq, r = x + m[1] * sq, T = ctx.getTransform();
      const xs = [T.a * l + T.c * y + T.e, T.a * r + T.c * y + T.e];
      const lo = Math.min(...xs), hi = Math.max(...xs), W = ctx.canvas.width;
      if (hi <= 0 || lo >= W || (lo >= -1 && hi <= W + 1)) return;
      const at = `${ctx.textAlign}|${Math.round(xs[0] - (l - x) * T.a)}|${W}`; if (cut.has(at)) return;
      cut.add(at);
      console.warn(`text: "${short(s)}" drawn with textAlign ${ctx.textAlign} at x ${+x.toFixed(1)} spans x ${Math.round(lo)} to ${Math.round(hi)} on a canvas ${W} px wide, so the part past the ${lo < 0 ? "left" : "right"} edge is cut off.${cut.size === 8 ? " Further texts past an edge are not listed." : ""}`);
    };
    const d = Object.getOwnPropertyDescriptor(P.prototype, "globalCompositeOperation");
    if (!d?.set) continue;
    Object.defineProperty(P.prototype, "globalCompositeOperation", { ...d, set(v) {
      d.set.call(this, v);
      if (lighterWarned || v !== "lighter" || own.has(this) || !globalThis.__movasFonts) return;
      lighterWarned = true;
      console.warn(`canvas: "lighter" on a 2D canvas adds in 8 bits per channel and clips each channel at 255, so light summed past white is lost before a later blur or bloom reads it. Where many additive marks overlap (particles, sparks, glows), add them in a float GL target instead: see ./movas help gl.`);
    } });
  }
})();
