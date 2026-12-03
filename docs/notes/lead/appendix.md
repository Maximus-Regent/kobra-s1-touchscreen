
---
LEAD NOTES (added 2026-12-02 on the Windows workstation — they override anything older):
- You are on Windows. Run everything Linux-side through WSL: put commands in a .sh in your track folder and run `wsl -d Ubuntu-24.04 --cd ~ -- bash /home/z/kobra/scratch/perf/<track>/<script>.sh` (PowerShell mangles nested quotes in `bash -lc '...'`; Git-Bash paths like /home/z do not exist on Windows). Windows ssh has no printer key; use WSL ssh.
- Any `scratchpad/...` path in older notes/READMEs means `/home/z/kobra/scratch/...`. Port Mac-only bits (COPYFILE_DISABLE, /opt/homebrew, macOS paths) to WSL.
- SIX agents share the one panel today (5 perf tracks + a 3D-model track). Lock fairness: do all prep before taking the lock, hold it ≤10 min, always restore the normal app, release, then wait ≥3 min before retaking. Never break a lock younger than 15 min.
- PATCH.diff format: unified diff with `--- a/main.py` / `+++ b/main.py` paths relative to the app dir, so `cd <copy of perf/baseline> && patch -p1 < PATCH.diff` applies it. Keep your change surface minimal and well separated (render, motion and pipeline all touch main.py and the lead merges them by hand). New files: list them in REPORT.md and keep them in your folder.
- Bench tools: check `/home/z/kobra/scratch/perf/bench/README.md` for a `READY (WSL)` marker and use those tools for before/after numbers when available; don't block on them.
- Time budget: aim to be done in ~3–4 hours. Keep REPORT.md current as you go (so partial work is usable if you're stopped).
- Your final message: what changed, measured before/after numbers (method), PATCH.diff path, risks/known issues, what you couldn't do. An Opus reviewer will re-measure your claims on the panel, then you or a fix round address its findings.
