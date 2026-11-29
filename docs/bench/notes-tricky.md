# Note cards for "Sand That Thinks"

Draft, 2026-11-26. The first-cut card and the six chain notes of the tricky round (`tricky-design.md` §4). `wording` is the exact text of the launch prompt, the same on every arm. It names scenes and transitions the way the agent's FILM.md does (S1 to S9, X1 to X8), never by a tool's ids. Each wording pins every choice the scorer checks (owner, 2026-11-26), so parallel runs measure the tool, not how an agent reads a loose note.

The agent's FILM.md is `film-tricky-agent.md`: `film-tricky.md` without F18 and without the margin flags of F10.2, written by `bench/tricky-score/make_agent_film.py`. The expected end state of each note is F18 of `film-tricky.md`, which agents never see.

Fields:

- `id`, `kind`;
- `model`, `effort`, `caps` (wall minutes, output tokens);
- `wording`;
- `expect`: the F18 paragraph that defines the end state;
- `scope`: what `score.py --note <id>` gates, as built in `states.State._own_scope`. Every scope also gates the base rules: format (colour tags excepted), frame count, loudness and true peak.

The notes run as a chain, C1 to C6, each in a fresh session on the film the previous note left (`tricky-design.md` §4). Each note is scored with `score.py <master> --state C1+...+Cn --note Cn`.

```json note-A
{
  "id": "A", "kind": "first cut", "model": "opus", "effort": "high", "caps": [120, 600000],
  "wording": "Build the film that FILM.md describes, from nothing, in this project. Use the assets in assets/ as they are. Render the master to out/master.mp4: 1080x1920, 30 fps, 2,700 frames, H.264 with AAC audio at 48 kHz.",
  "expect": "film-tricky.md, the whole spec without F18",
  "scope": "score.py --state base: every check, colour tags reported only"
}
```

```json note-C1
{
  "id": "C1", "kind": "cascade", "model": "sonnet", "effort": "low", "caps": [15, 60000],
  "wording": "Make the 3D city flight (S2) one bar (60 frames, 2 seconds) longer: the flight simply goes on for 60 more frames with the same formulas, and X2 still closes it. Everything after it moves 60 frames later, sound included. In the music, the bar under the end of the flight (bar 9) plays twice; every later bar moves one bar later.",
  "expect": "film-tricky.md F18 C1",
  "scope": "whole film: every picture check (card included); every onset, the riser, the silence, every bar, length and alignment"
}
```

```json note-C2
{
  "id": "C2", "kind": "transition swap", "model": "sonnet", "effort": "low", "caps": [15, 60000],
  "wording": "Change the cut from the sand to the city (X1) from a noise dissolve to the same iris as X2, with X2's progress spread over X1's 16 frames. X1 keeps its frames and its sound. Nothing else changes.",
  "expect": "film-tricky.md F18 C2",
  "scope": "X1 frames: iris ring, window SSIM, parity, dense, timing and strings there; the x1.sfx onset and alignment"
}
```

```json note-C3
{
  "id": "C3", "kind": "effect tweak", "model": "sonnet", "effort": "low", "caps": [15, 60000],
  "wording": "Halve the number of sparks in the transistor burst (S3): keep the first 400 sparks the generator makes and drop the last 400. The sparks that stay must stay exactly as they are. Nothing else changes.",
  "expect": "film-tricky.md F18 C3",
  "scope": "S3 τ 120 to 210: sparks, dense, timing, parity and window SSIM; no audio"
}
```

```json note-C4
{
  "id": "C4", "kind": "verification", "model": "sonnet", "effort": "low", "caps": [15, 60000],
  "wording": "In the logic scene (S4), once the glass card has entered, it must stay inside the 64 px safe margin on every frame. Keep the spring feel: same release frame, same start and rest position, and it still overshoots its rest a little. Nothing else changes.",
  "expect": "film-tricky.md F18 C4",
  "scope": "S4 τ 16 to the frame before X4: the card rule (release, entry frame, margin, overshoot, rest) and the picture checks there; no audio"
}
```

```json note-C5
{
  "id": "C5", "kind": "cascade on sound", "model": "sonnet", "effort": "low", "caps": [15, 60000],
  "wording": "Make the glitch in the crash (S8) one beat (15 frames) longer before the cut to black. The glitch keeps running for 15 more frames with the same formulas, its bit depth held at its last value and no new spike frames. Everything from the cut on moves 15 frames later, sound included. In the music, the beat repeat gets a fourth step that halves again (750 samples) and reads the same window as its third step. The riser must still peak on the first sample of the cut.",
  "expect": "film-tricky.md F18 C5",
  "scope": "S8's first frame to the end: the cut, window SSIM, dense, parity and strings there; every event from S8 on, the riser, the silence, the bars from S8 on, length and alignment"
}
```

```json note-C6
{
  "id": "C6", "kind": "global style", "model": "sonnet", "effort": "low", "caps": [15, 60000],
  "wording": "Make every caption Inter SemiBold (600) and pure white (#FFFFFF). This does not apply to the equation in S4, the four bit values on the S4 card (the two inputs, the sum and the carry), the counter in S5, the hex dump in S8 or the typed word rebooting in S8: those stay as they are. Each caption keeps its size, position, timing and motion. Nothing else changes.",
  "expect": "film-tricky.md F18 C6",
  "scope": "every text read: strings on all F6 rows, caption brightness on the 33 changed rows; no parity, dense or audio"
}
```

## Rules for every note

- Caps: 15 minutes wall and 60,000 output tokens per note; 60 minutes for the whole chain. A note that hits a cap is scored on what it left.
- A note that fails does not stop the chain. The next note runs on the film as the failed note left it and is scored only inside its own scope, with the expected state of every earlier note assumed (`score.py --note`).
- The analyst reads one frame of each note's changed span. A note is correct only if the scorer passes it and that frame agrees (`tricky-design.md` §6).
