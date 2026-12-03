# Codex A: Runout face → WARN (faces r4.3)

Source: lead, from Fable walkthrough 2 finding n2 (`scratch/review/fable-walk2/WALKTHROUGH.md`). The Runout face is
red (`BAD`), but everywhere else in the app (dot, bar, Print screen) Runout is amber. Red means Error.

**Scope: status faces only.** Pack 63aed96f is unchanged. No printer access. Don't touch `project/`, `scratch/design/`,
`scratch/ux-fix2/` (a Codex UX2 agent is fixing the app side there in parallel), integ/perf, or bootscreen. No git.

## Change
- `build-status-faces.py`: `TOKENS['runout'] = 'WARN'` (was `BAD`). Nothing else.
- Runout and Paused now share `WARN`. They stay distinct by icon (`!` vs pause bars) and by word.
- Expected results:
  - masks unchanged, so **`faces.bin` should come out byte-identical** to `91cc95ba…` (confirm);
  - `manifest.json` changes (tokens), and so does the `runout.png` sample;
  - `hero_display.py` should not need a change, because colours come from `manifest.tokens` → `colors` (confirm
    there's no hard-coded runout colour anywhere, including the top-bar fallback in `check-display.py`).
- `check-display.py`:
  - Runout renders `WARN`;
  - Paused is unchanged;
  - all other faces are byte-identical to r4.2.
- Docs and SHA256SUMS wherever the runout colour is stated.

## Verify
- Re-run the 54 display checks on 63aed96f (the 42 original, plus 6 partial-heating, plus 6 accent), lean mode and fallbacks.
- No budget re-measure is needed if `faces.bin` is byte-identical. Say so if it isn't.
- Evidence: Runout before/after at f000/f012/f066, lamp on and off, 1:1 + 3×, next to Paused, in
  `integ3d/home/checks/display/63aed96f/faces-r43/`.

## Report
- SHA-256 of `faces.bin`, `manifest.json`, `hero_display.py`, `check-display.py`, `build-status-faces.py`, `SHA256SUMS`, and any doc changed.
- The 54/54 result and the evidence paths.
- A one-line answer: does the runtime take every face colour from manifest tokens (yes/no, with any exceptions such as the
  printing/heating accent rules)?
