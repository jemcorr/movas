# tricky-v030 A-movas-1/2/3: fault-call diagnosis

Source: `bench/lean-runs/tricky-v030/A-movas-{1,2,3}/stream.jsonl`, `telemetry.json`, `work/RETRO.md`, `work/REPORT.md`.
Scope: read-only diagnosis. Counts are from the transcripts; "turns wasted" are estimates (one failing call plus the calls spent recovering).

## 1. The telemetry "fault_calls" number does not measure faults

`bench/lean/telemetry.py` (`fault_matcher`, `fault_calls`) does not count failed calls. It takes the distinctive words (5+ letters) of the agent's own `FAULTS:` line in `REPORT.md`, builds a regex, and counts every call whose input or first 4,000 characters of result matches any of those words.

Consequences, verified by re-running the matcher on the three streams:

- Run 1: 28 of 49 calls matched. Pattern words included `program`, `inside`, `texts`, `float`, `drawn`, `measured`. Matches include the first `./movas brief`, every Write of a `.js` file under `film/programs/` (the path contains "program"), reading FILM.md, and writing REPORT.md/RETRO.md themselves.
- Run 2: 23 of 54 matched (`image`, `share`, `texts`, `layer`, `instead`, `exact`, ...). Run 3: 11 of 48 matched (`canvas`, `spark`, `layer`, `inside`, `clamp`, ...).
- Only 2 of the 62 matched calls in run 1 and run 2 combined are also real errors (run 2 #29 only). The three numbers (28, 23, 11) track how many distinctive words the agent put in its FAULTS line, not how many calls failed.
- Real failing calls (`is_error` true): run 1 = 1, run 2 = 3, run 3 = 2. Total 6 in 151 calls.

Recommendation for the telemetry (not a movas fix): count `is_error` plus calls whose result contains `Error:`/`Traceback`/`Exit code` and are followed by a call that edits the same file. Do not use the REPORT.md word match. Until then, treat `fault_calls` in these runs as noise.

Below, the table lists (A) all 6 `is_error` calls, (B) calls with a non-error result that still cost recovery turns (found from the transcripts and the RETROs). The 62 word-match false positives are not listed one by one; their breakdown is in section 3.

## 2. Fault table

Category key: (a) movas CLI usage error or unclear behaviour, (b) movas missing feature or doc gap, (c) sandbox/harness restriction, (d) agent's own code bug, (e) other.

### A. Calls with `is_error`

| Run | # | Tool | Input (excerpt) | Error (excerpt) | Cat |
|---|---|---|---|---|---|
| 1 | 34 | Bash | `sleep 45; tail -c 600 .work/render.log` | `Blocked: sleep 45 followed by: tail...  use Monitor with an until-loop` | c |
| 2 | 29 | Bash | `cd .../.work/look && ffmpeg -v error -y -i 00135.png ... m1.png` (output in the session scratchpad under /private/tmp) | `Could not open file : /private/tmp/claude-501/.../scratchpad/m1.png ... Operation not permitted` | c (b: no contact-sheet command) |
| 2 | 30 | Read | `/private/tmp/claude-501/.../scratchpad/m1.png` | `File does not exist.` (follow-up of #29) | c |
| 2 | 40 | Bash | `sleep 60; cd .../work && tail -c 600 .work/render1.log; ls .work/cache/*` | `Blocked: sleep 60 followed by ...` | c |
| 3 | 25 | Bash | `cat > tools/sheet.py <<EOF ... S.save(out)` (out path in the scratchpad) | `PermissionError: Operation not permitted` from PIL `Image.save` | c (b: no contact-sheet command) |
| 3 | 31 | Bash | `sleep 45; cat .../.work/render1.log \| tail -5` | `Blocked: sleep 45 followed by ...` | c |

### B. Non-error calls that cost recovery turns

| Run | # | Tool | Input (excerpt) | Result (excerpt) | Cause | Cat |
|---|---|---|---|---|---|---|
| 1 | 6 | Bash | throwaway GL probe program that throws `JSON(gl extensions, fonts, ...)` then `./movas look` | page error dump listing `EXT_texture_norm16`, `KHR_parallel_shader_compile`, ... | No documented way to print page values, so the agent throws them as an Error to read them | b |
| 1 | 19 | Bash | `./movas look 60 2>&1 \| tail -15` | `... at sh (.../core.js:73:61) at link ... at makeScenes` (shader compile failed, log cut off by the agent's own source dump) | shader compile error shown as a stack trace; the useful `ERROR: 0:108` line was lost | d (b: error format) |
| 1 | 21 | Bash | `./movas look 60 \| grep -v "^[0-9]*: " \| head -20` | stack only, no info log | same chain | d |
| 1 | 22 | Bash | python patch to `core.js` to throw only the info log | `SHADER ERROR: 0:108: '=' : dimension mismatch` | agent bug: local `vec3 o` shadowed output `o` | d |
| 1 | 23 | Bash | python patch to `scenes.js` rename `o` to `ro`, then `look` | png path printed (fixed) | recovery | d |
| 2 | 19 | Bash | `film/programs/scenes/probe.js` that throws `PROBE {href, fonts, "/fonts/Inter-Regular.ttf":200, "/public/...":404, ...}` | `Error: Uncaught Error: PROBE {...}` | Agent probes which URL serves fonts; `help programs` does not say how to load a weight-400 face | b |
| 2 | 24-26 | Bash | `./movas look s01.s1t1` | `film: uniform type 35667 for dir` (INT_VEC2 not handled by the agent's uniform setter) | agent bug in its own GL helper | d |
| 2 | 28-31 | Bash | loop of `./movas look s01.start+Nf`, then ffmpeg montage | see #29 above | no multi-frame `look` list; sandbox blocks the scratchpad | b + c |
| 3 | 4-9 | Bash | `music bed file=audio/test.wav` then `../film/audio/nope.wav` then `check` | `error media.missing ../film/audio/nope.wav is not in the public folder (.../work/assets)` | bed paths resolve against the public folder (`assets/`), which the task makes read-only. The agent probed with a deliberate bad path to learn the root | a/b (the path rule is learnt only from an error) |
| 3 | 10-13 | Bash, Read | `./movas look s01.p60` | frame 29/80 instead of 60 ("The frame shows the event landed. For its first frame: ./movas look <event>+0f") | agent expected `look <event>` to show the event's first frame | a |
| 3 | ~16 | - | text op `weight:400` | drew SemiBold; found by eye. Agent loaded Regular itself via `FontFace("/fonts/Inter-Regular.ttf")` | text op accepts a weight the page has no face for, with no warning | b |
| 3 | 26-33 | Bash | `tools/sheet.py .work/sheet1.png ...`, cropping | recovery after #25 | contact sheet via own script | b + c |
| 1,2 | 10-11 / 15-16 | Bash | deliberate `nope.wav` check (run 1 #11, run 2 #16) | `error media.missing ...` | same probe as run 3; each run spent 1 call learning the bed path root | b |

## 3. Breakdown of the 62 word-match "faults" (not real faults)

Run 1 (28): 14 Write/Edit of `film/programs/**` files, 5 `./movas help|brief` reads, 4 `look`/sheet calls, 2 `check`, 3 others.
Run 2 (23): 5 Write of program files, 4 `help`/`brief`/FILM.md reads, 6 `check`/`render` outputs with `texts`, 8 others.
Run 3 (11): 2 Writes, 2 FILM.md reads, 7 others. None was a failure.
So in the 62 calls, 0 are fault calls in the sense "the tool or the agent got an error". Taking the real-fault list (A + B), run 1 spent roughly 11 calls, run 2 roughly 12, run 3 roughly 14 on recovery of some kind, of 49, 54, 48 calls.

## 4. Turns wasted per category (estimate)

| Cat | Run 1 | Run 2 | Run 3 | Total | Notes |
|---|---|---|---|---|---|
| (a) movas usage / unclear behaviour | 0 | 0 | 4 (look offset, 4 calls: #10-13) | 4 | Also first-`do` baseline-only output was noted in RETRO 1 and 2 (0 extra calls in the transcripts: they re-ran `do`, about 1 call each, so 2 more) |
| (b) missing feature or doc gap | 3 (page-values probe, nope.wav check) | 6 (font probe, bed path check, no frame-list `look`) | 6 (font weight probe, bed path probe, no `look --frame`) | 15 | Largest bucket |
| (c) sandbox / harness | 1 (sleep) | 4 (scratchpad write x2, sleep, Read) | 3 (scratchpad write, sleep) | 8 | |
| (d) agent code bug | 5 (shader dimension error chain) | 3 (uniform type 35667) | 0 | 8 | Error format made run 1 cost more (trace hid the log) |
| (e) other | 0 | 0 | 0 | 0 | |

Turn estimates are based on the number of calls from the failing call to the first call that no longer needed the fix. They are not wall time.

## 5. Ranked generic tool fixes for (a)/(b)

1. **`look` accepts a frame list or `--frames=a,b,c` and writes one contact sheet** (and `look --frame N` for an absolute frame). Evidence: 3 of 3 runs wrote their own sheet script or ffmpeg loop (run 1 `.work/sheet.sh`, run 2 ffmpeg montage, run 3 `tools/sheet.py`); the 3 retros each ask for it; 2 of those recoveries also hit the scratchpad sandbox (c). Also, run 3 lost 4 calls to `look <event>` showing frame 80 when the agent wanted 60. Estimated saving: 5 to 8 calls per run on parity-frame films.
2. **Document and enforce the font rule: which weights the page loads, and warn on a text op whose `weight`/`family` has no loaded face.** Evidence: runs 2 and 3 each spent a probe round (run 2 probe.js with 404/200 URL map; run 3 `FontFace` test) after `weight:400` was silently drawn as SemiBold; both retros ask for it. Fix: `help programs` lists loaded faces and the URL for adding another; `check` emits `font.weight.missing` for the op.
3. **State the bed/sfx path root in `brief` and `help`, and allow a path under `film/` (or print the root in a successful `check`).** Evidence: 3 of 3 runs wrote a deliberate bad path (`nope.wav`) to learn that paths resolve against `assets/` (run 1 #11, run 2 #16, run 3 #9); run 3's retro says the task makes `assets/` read-only. Estimated saving: 1 to 2 calls per run.
4. **Give programs a documented debug channel** (for example `log(...)` in the program API, printed by `look` and `render`, or a `./movas probe` command that prints page environment: GL extensions, loaded fonts, URL roots). Evidence: runs 1 and 2 each wrote a throwaway program that throws a JSON object (run 1 #6, run 2 #19); run 1's retro asks for it. Saving: about 2 calls per run.
5. **Shader and page errors: print the compile info log first, then at most a few stack lines, and skip source dumps.** Evidence: run 1 spent 4 calls (#19-#23) because the log line was buried under a trace; the error came from the agent's code (d), so only the format is a tool matter. Run 2's `uniform type 35667` error also showed only after `grep -v "^    at"` (#25).
6. **First `./movas do` with no baseline prints a verdict (or says in one line what the next run will compare).** Evidence: run 1 and run 2 retros both say the first `do` only saved a baseline. Cost: 1 extra call per run. Low priority.
7. **`do` warning "34 of 34 score texts are drawn by no text op" and its follow-ups.** Evidence: runs 1 and 2 report that all text was drawn inside GL, so the text checks read 0 texts; both retros ask for a text op that renders into a GL texture or a GL op that reads the composited frame. This is a feature request that affects film quality more than turn count; no turn count attached.

## 6. Category (c) items a tool change could avoid

- **Blocked `sleep N; cmd` (run 1 #34, run 2 #40, run 3 #31: 3 of 3 runs).** The agents waited for a render. A tool change that avoids it: `./movas render` could run in the foreground with a progress line (the agents ran it as a background job with `time`), or the brief could say "use `run_in_background` and an until-loop on `.work/render.log`". Cost per hit: 1 call plus 1 retry; the 3 hits wasted about 3 calls total.
- **Writes to the session scratchpad (`/private/tmp/claude-501/.../scratchpad`) fail with "Operation not permitted" (run 2 #29-30, run 3 #25: 2 of 3 runs).** The agents wrote contact sheets there by habit. Fix 1 above (built-in contact sheet written to `.work/look/`) removes the need. Alternatively, `brief` can say that only the work folder is writable.
- No other sandbox hits appear in the three transcripts.

## 7. Caveats

- The evidence is 3 runs of one film (the "Sand That Thinks" film card), one model. Counts of 2 or 3 are consistent across runs but are small samples.
- Retros are the agents' own account. Where a transcript did not show a failing call (for example the weight 400 finding in run 3), the count rests on the retro text plus a probe call.
- Turn estimates are by inspection of call order, not measured.
