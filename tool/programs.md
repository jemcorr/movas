# Writing a scene program

A scene program is a pure JavaScript function from a local frame number to a display list of drawing operations. One WebGL2 compositor draws the list. There is no React. HTML and CSS exist through one op, `html`, below. `Math.random`, `Date.now`, `performance.now`, `new Date()` with no time, `crypto.getRandomValues` and `crypto.randomUUID` throw. That blocks the common clocks and random sources; it does not prove a program pure, so plain `./movas do` runs the purity check after a program edit. three.js calls `Math.random`, so load it with `const { THREE, addons } = await loadThree(1, ["three/addons/loaders/GLTFLoader.js"])` from `../lib.js`, and build objects inside `withSeeded(1, () => ...)`. Elsewhere, use `rand(n)` from `programs/lib.js` for chance.

A module lives at `film/programs/scenes/<name>.js` and joins the film by being there. It imports `../lib.js` as written below, and the renderer finds the tool's `programs/lib.js`. A file in `film/programs/` wins over one of the same name in `programs/`:

```js
import { punch, dock, dimFilter, prog, pop, leave, lerp, clamp01, bezier, EXPO_OUT, BACK_OUT, EXPO_IN, IN_OUT, rand, mul3, translate3, scale3, rotate3, about3, persp3, wrap, clipOp, INK } from "../lib.js";
export async function install({ gl, programs, extra, solved, fmt }) {
  extra.s02 = (v, f, ctx) => [ /* ops */ ];
}
```

`film.js` calls `extra.sNN(v, f, ctx)` for each frame of that scene. A scene with no entry plays as blocking.

- `f` is the scene-local frame. It runs from `-pre` to `length + post`.
- `v.start` is the scene's absolute start frame, `v.end` its length, plus `v.id` and `v.title`.
- `v.ev("name")` is the local frame of an event and throws on an unknown id. `v.has(name)` tests. `./movas brief s02` prints a scene's source and derived times.
- `v.text("name")` returns `{ id, text, verb, words, kv }`. `v.texts` lists them all, with sub-rows such as `s02.status.flip`: a loop that draws each line once skips ids with more than 2 parts. `kv` holds the line's `key=value` pairs, so numbers and data can live in the score: `cue chart @t values=12,40,31`.
- `v.comp.measure({ text, size, weight, tracking })` returns `{ width }`.
- `ctx.W`, `ctx.H` and `ctx.fmt` are the format. Derive layout from them, so a format change does not need a rewrite.

Times come from `v.ev`. Durations of an animation, in frames, are fine (`prog(f, at, 9)`). Every on-screen string comes from the score through `v.text(name).text`. Give each meaningful `text` op `id: v.text(name).id`, because the checks read that id. Mark decoration `decor: true`.

## Drawing operations

`frame coordinates are design pixels, y down`. Colors are CSS strings. `m` is a 3x3 row-major matrix: use `mul3(translate3(x, y), about3(cx, cy, scale3(s)))`. `about3(cx, cy, M)` applies M around a point. `rotate3(radians)`. `persp3(cx, cy, d, ryDeg, rxDeg)` matches CSS `perspective(d) rotateY() rotateX()` around (cx, cy).

- `{op:"fill", stops:[[0,"#000"],[1,"#111"]], g:[x0,y0,x1,y1], kind:"linear"|"radial", opacity, screen:true}`. Radial `g` is `[cx,cy,rx,ry]`. Fills the whole frame.
- `{op:"shadow", x,y,w,h, r, blur, dy, dx, color}`. CSS box-shadow of a rounded rect. `blur` as in CSS.
- `{op:"rect", x,y,w,h, r or radii:[tl,tr,br,bl], color, stroke:{w,color}, opacity, id}`.
- `{op:"text", id, text, spans, weight:600|800, size, tracking, family, color, align:"left"|"center"|"right", x, y, opacity, m, blur, shadow:{blur,dy,dx,color}, decor}`. `y` is the baseline. `tracking` is in em. For CSS text in a line box of height L at top T, the baseline is about `T + (L - size) / 2 + size * 0.86` for Inter. Check against the master. `spans:[{text,color},...]` colours parts of a line.
- `{op:"image", key, bake, x,y,w,h}`. `bake` is a function returning a canvas, called once for a `key`. `ICONS` in lib.js holds the ported icons by key.
- `{op:"words", id, text, x, y, size, align, weight, family}`. Draws nothing: it tells the checks where a program drew words itself (in a GL program or its own canvas), so they read them as a text op. See "Text inside a program" under GL programs.
- `{op:"html", html, x,y,w,h, scale, decor}`. Real HTML and CSS in a box of `w` by `h`: flex, grid, gradient, radius, shadow, rotate, opacity. It bakes once per distinct `html` string, at 2x (`scale`), about 4 to 16 ms, then moves as a texture under `m`, `opacity` and groups, so animate it from outside and keep the string still. Fonts: every face in the public `fonts/` folder, by the family, weight and style in its file name. No outside files: an image needs a `data:` URL. Put score words in with `htmlText(v, "name", "font:800 80px Inter;color:#fff")` from lib.js, so `report` and `truth` read them, with `esc()` for anything else. An element with `data-id="<score id>"` reports words and box as a text op does. Words with no `data-id` are still read, and they count as unregistered unless the score holds them. The bake clips at its box, so a CSS `box-shadow` needs padding inside the box, or a `shadow` op behind it. The checks do not see words drawn as images, and they read a CSS transform inside the HTML by its box only.
- `{op:"gl", program, params}`. Draws a GL program: GL programs a film installs in `programs`. The motion check sees a GL op as one image. To have it check what moves inside, give the program a `track(params)` beside `draw` or `texture`: it returns `{items:[{id, x, y, w, h, a}], cut}`, where `x, y` is an item's centre in frame space (as the program draws it, before group matrices), `w, h` its size, `a` its opacity, `id` stable across frames, and `cut` true on a frame where the program's own camera cuts. It runs in plan passes only, stays out of the hashes, and must use the same maths as the drawing; sample a subset if items are many. With no hook, `do` prints "motion inside <program> not checked".
- `{op:"group", m, opacity, isolate:true, clip:{x,y,w,h,r,fadeTop}, filter:{brightness, blur, blurX, shift:[dx,dy], split:[dx,dy]}, children:[...]}`. `isolate` makes the opacity apply to the group as a whole, like CSS opacity. A `filter` isolates too.

## GL programs

A module can install GL programs beside scene functions: `install({ gl, programs, extra, solved, fmt })` receives the page's one WebGL2 context, and `programs.<name> = { draw(params) }` (or `texture(params)`) makes `{op:"gl", program:"<name>", params}` draw it. Put a program in its own folder, `film/programs/<name>/install.js`, named as the program: the render cache keys each program by its folder, with every file under it and every file those import. Scene modules and what they import join the key of every frame, so an edit there redraws the whole film.

- `draw(params)` runs with a cleared, transparent RGBA8 framebuffer of the format's size bound and the viewport set. Write premultiplied RGBA. Row 0 is the bottom (GL is y-up): flip y in the shader when you think in frame pixels. The result is composited with normal alpha under the op's `m`, opacity and clip.
- `texture(params)` is for a program with a renderer of its own (three.js): draw anywhere, return a y-up, premultiplied texture of the format's size.
- Leave no state the next draw depends on, and set every state you depend on: blend, depth, scissor, framebuffer, `UNPACK_FLIP_Y`. The compositor resets its own after each op. Float render targets need `gl.getExtension("EXT_color_buffer_float")` first.
- Precision: the framebuffer `draw` gets is RGBA8, and so is every 2D canvas, so each clamps every channel to 0..1 in 1/255 steps. A 2D canvas with `globalCompositeOperation = "lighter"` clips light summed past white, and a later blur or bloom of that layer then reads the clipped values. Where values pass 1 before a later step reads them (many overlapping additive marks such as particles or glows; HDR before a bloom), keep them in a float texture (`RGBA16F` or `RGBA32F`, after `EXT_color_buffer_float`), draw the marks there with `gl.blendFunc(gl.ONE, gl.ONE)` (a quad per mark whose fragment shader computes its coverage), and write RGBA8 only at the end. A 2D canvas is fine for marks that never sum past 1.
- `params` must hold everything the picture depends on: it is part of the frame's hash. A value read from a closure the hash does not see (a frame counter, a cache filled on a different frame) makes cached frames wrong; the purity check that plain `./movas do` runs finds that.
- Minimal program:

```js
export async function install({ gl, programs }) {
  const vs = `#version 300 es
  in vec2 p; void main(){ gl_Position = vec4(p, 0, 1); }`;
  const fs = `#version 300 es
  precision highp float; uniform float t; out vec4 o;
  void main(){ o = vec4(vec3(t), 1.0); }`;
  const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); return s; };
  const pr = gl.createProgram(); gl.attachShader(pr, sh(gl.VERTEX_SHADER, vs)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, fs)); gl.bindAttribLocation(pr, 0, "p"); gl.linkProgram(pr);
  const vao = gl.createVertexArray(), buf = gl.createBuffer();
  gl.bindVertexArray(vao); gl.bindBuffer(gl.ARRAY_BUFFER, buf);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
  programs.grey = { draw({ t }) { gl.useProgram(pr); gl.bindVertexArray(vao); gl.disable(gl.BLEND); gl.uniform1f(gl.getUniformLocation(pr, "t"), t); gl.drawArrays(gl.TRIANGLES, 0, 3); } };
}
// in a scene: { op: "gl", program: "grey", params: { t: f / 60 } }
```

Text inside a program: draw it on a 2D canvas with `drawTextLine(ctx, { text, spans, color, weight = 600, size, tracking = 0, family = "Inter", align = "left", x = 0, y = 0 })` from lib.js and upload the canvas as a texture. It returns the shaped width; `y` is the baseline, `tracking` is in em, `spans` is [{text, color}]. It shapes the whole line as the `text` op does. Every 2D context on the page already starts with `fontKerning = "normal"`: Blink's default shapes word by word, so kerning and contextual alternates would not reach across spaces. The checks do not see words drawn this way, so declare them: push `{op:"words", id:"<score id>", text, x, y, size, align, weight, family}` in the frame's list with the same position and font as you drew them (`y` is the baseline). It draws nothing; the checks read it as a text op (size, margins, collisions, overflow, reading time). `do` says how many score texts no text op or `words` op draws.

`console.log`, `info` and `warn` in a program print as `page log:` lines in the output of `look`, `render` and `do`: use them to inspect program state. A canvas font whose weight is not in `fonts/` prints a `page log: font:` warning; text drawn across the left or right edge of its canvas prints a `page log: text:` warning, and the first "lighter" on a 2D canvas prints a `page log: canvas:` note.

Helpers in `programs/lib.js`:
- `punch(v, name, {size, top, highlight, out, W, lineHeight})`: a headline with word groups that slam in.
- `dock(v, name, {size, dockLeft, dockTop, W, H, centerY, highlight, comp})`: the DOCK caption.
- In a group filter, `blurX` is a one-direction blur that runs before `blur`, up to sigma 70, for whip moves. `shift` moves the filtered result after the blur, as CSS translate moves a filtered element. A rect, gradient or image op with `screen:true` blends as CSS `mix-blend-mode: screen`.
- `dimFilter(v)`: the filter for the action layer while a headline is up. Put it on a group around the action, and keep headlines outside of it.
- `wrap(comp, text, o, maxW)`: greedy line wrap. `prog(f, from, dur, easing)`, `pop(f, at, dur)`, `leave(f, at, dur)`, `lerp`, `clamp01`, `bezier`, the easings `EXPO_OUT, BACK_OUT, EXPO_IN, IN_OUT`, `smoothDim`.

- `clipOp(v, name, f, W, H)`: one frame of a `clip` line as an image op, or null outside its time.
