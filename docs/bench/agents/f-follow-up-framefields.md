# Block F, follow-up: Framefields

For the driver, not sent to the agent:

- block: F
- arm: framefields
- model: claude-sonnet-5-5, effort low
- This is a resume of the arm's N1 session, sent 60 s after its hand-back. It is not a new session
- `{{TASK}}`: the `wording` of card F1, which is wording v2 of `evidence/prereg-v2.md` with the note replaced. The driver sends that text and nothing else, the same on every arm
- No retro instruction is added, because any added word would change wording v2. The retro instruction is in the N1 prompt that started this session
- Caps: 5 minutes and 20,000 output tokens, counted from the first entry of the follow-up

=====PROMPT BEGIN=====
{{TASK}}
=====PROMPT END=====
