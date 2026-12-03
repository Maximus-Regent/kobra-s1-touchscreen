# Project notes

Historical working notes from building the app: the lead's decision log, briefs, reviews, walkthroughs and track
reports. They're kept for context and provenance, not as current documentation. Where they disagree with
[ARCHITECTURE](../ARCHITECTURE.md), [DESIGN](../DESIGN.md), [PERFORMANCE](../PERFORMANCE.md) or the code, the code
and those docs win.

The notes were written in a local workspace before the repository existed, so they cite workspace paths. Map them
like this:

| Workspace path | Repository path |
|---|---|
| `project/app/` | [`app/`](../../app/) |
| `project/model3d/` | [`model3d/`](../../model3d/) |
| `scratch/perf/<track>/` | [`tools/perf/<track>/`](../../tools/perf/) (scripts, `REPORT.md`, result summaries) |
| `scratch/perf/stockload/retirement/` | [`tools/retirement/`](../../tools/retirement/) |
| `scratch/design/` | [`tools/design/`](../../tools/design/) (scripts), [`design/`](design/) (reports) |
| `scratch/design3d/` | [`tools/design3d/`](../../tools/design3d/) (scripts), [`design3d/`](design3d/) (reports) |
| `scratch/integ/` | [`tools/integ/`](../../tools/integ/) (panel and host checks), [`integ/`](integ/) (reports) |
| `scratch/review/<name>/` | [`review/<name>/`](review/) (reports), [`tools/review/<name>/`](../../tools/review/) (harnesses) |
| `scratch/ux-fix1/`, `scratch/ux-fix2/` | [`tools/ux/`](../../tools/ux/), [`ux/`](ux/) |
| `scratch/deploy/` | [`deploy/`](../../deploy/) |
| `scratch/fakemoon*.py`, `kfake.sh`, `ktouch.py`, `moonwire.py` | [`tools/fakemoon/`](../../tools/fakemoon/) |

Captures, logs, evidence bundles, staged app copies and integration patches stayed in the workspace. Links to them in
these notes don't resolve. LAN addresses are rewritten to the `192.0.2.0/24` documentation range, and home paths
to `<user>`.

## Start here

| Note | What |
|---|---|
| [lead/STATE.md](lead/STATE.md) | The lead's running decision log: delegates, integration layers L1–L17.11, panel sessions, verdicts |
| [lead/appendix.md](lead/appendix.md) | Appendix to the decision log |
| [../HANDOFF.md](../HANDOFF.md) | The Mac-to-Windows handoff brief that started the lead role |
| [../PRODUCT-BAR.md](../PRODUCT-BAR.md), [../SPEED-BAR.md](../SPEED-BAR.md) | The owner's product bar and the hard speed targets every track was held to |
| [plans/2026-12-01-phase-0-1-safe-open-stack.md](plans/2026-12-01-phase-0-1-safe-open-stack.md) | The original phase 0–1 plan: Rinkhals, backups, safe open stack |
| [report/](report/) | End-of-sprint report: [numbers](report/NUMBERS.md), [incidents](report/INCIDENTS.md), [open items](report/OPEN-ITEMS.md), [owner choices](report/OWNER-CHOICES.md). Representative before/after crops are in [docs/media/before-after/](../media/before-after/) |
| [../drafts/](../drafts/) | Proposed rewrites of the runbook, versions and operating-rules notes, not yet merged into `docs/` |

## Briefs

Task briefs given to the delegated tracks.

- Perf: [common rules](briefs/perf-common.md), [sprint](briefs/perf-sprint.md), [bench](briefs/perf-bench.md),
  [pipeline](briefs/perf-pipeline.md), [render](briefs/perf-render.md), [motion](briefs/perf-motion.md),
  [LVGL build](briefs/perf-lvglbuild.md), [FX60 transitions](briefs/perf-fx60.md)
- 3D: [original model brief](briefs/model3d-original-brief.md), [Blender port](briefs/design3d-codex-blender-port.md),
  [hero runtime](briefs/design3d-codex-hero-runtime.md), [status faces r4.2](briefs/design3d-codex-a-faces-r42.md),
  [faces r4.3 runout](briefs/design3d-codex-a-faces-r43-runout.md), [ACE dark spool](briefs/design3d-codex-b-ace-dark-spool.md)
- [Wave 3](briefs/wave3.md): the worktree-per-task brief for the post-repository wave

## Reviews and walkthroughs

| Note | What |
|---|---|
| [review/round1-report.md](review/round1-report.md), [round2-report.md](review/round2-report.md) | Cross-track review rounds |
| [review/fable-walk1](review/fable-walk1/WALKTHROUGH.md), [walk2](review/fable-walk2/WALKTHROUGH.md), [walk3](review/fable-walk3/WALKTHROUGH.md) | Full UX walkthroughs on the host build, with step logs; harnesses in `tools/review/fable-walk*/` |
| [review/design-r1](review/design-r1/REVIEW.md) … [design-r4](review/design-r4/REVIEW.md) | Design reviews, rounds 1–4 |
| [review/bench](review/bench/REVIEW.md), [pipeline](review/pipeline/REVIEW.md), [render](review/render/REVIEW.md), [motion](review/motion/REVIEW.md), [lvglbuild](review/lvglbuild/REVIEW.md) | Reviews of the perf tracks |
| [review/neon-display](review/neon-display/ADVICE.md), [neon-firstframe](review/neon-firstframe/ADVICE.md), [neon-vblank](review/neon-vblank/ADVICE.md) | Second opinions on the NEON display path |
| [review/opus-deploy](review/opus-deploy/REPORT.md), [r2](review/opus-deploy-r2/REPORT.md) | Deploy tooling reviews |
| [review/opus-stack](review/opus-stack/REPORT.md), [r2](review/opus-stack-r2/REPORT.md) | Integration stack reviews |
| [review/opus-retirement](review/opus-retirement/REPORT.md), [r2](review/opus-retirement-r2/REPORT.md), [r3](review/opus-retirement-r3/REPORT.md) | Stock-UI retirement reviews |

## Track reports

| Area | Reports |
|---|---|
| Design | [audit](design/AUDIT.md), [report](design/REPORT.md), [apply notes](design/APPLY.md), [thumbnails](design/thumbs-REPORT.md) |
| 3D | [report](design3d/REPORT.md), [runtime report](design3d/RUNTIME-REPORT.md), [Filament layout](design3d/FILAMENT-LAYOUT.md), [Blender port](../../tools/design3d/port/PORT.md), [ACE prototype](../../tools/design3d/filament_mock/REPORT.md), [display bake](../../tools/design3d/integ3d/home/DISPLAY-BAKE.md), [tint worker](../../tools/design3d/integ3d/home/TINT-WORKER.md) |
| Integration | [report](integ/REPORT.md), [changelog](integ/CHANGELOG.md), [conflicts](integ/CONFLICTS.md), [art r4.1](integ/art-r4.1/REPORT.md), [growth-deadline bug](integ/bugs/OVERFLOW-GROWTH-DEADLINE.md), [stack layer notes](integ/stack/) |
| UX fixes | [round 1](ux/ux-fix1-REPORT.md), [round 2](ux/ux-fix2-REPORT.md) |
| Stock-UI retirement | [README](../../tools/retirement/README.md), [K3SysUi duties](../../tools/retirement/K3SYSUI-DUTIES.md), [panel plan](../../tools/retirement/PANEL-PLAN.md) |
| Perf | One `REPORT.md` per track in [`tools/perf/`](../../tools/perf/): bench, bootscreen, files-fast, fx60-kms, fx60-neon, fx60-rga, hotpath, idle, instant-nav, kernel, kms-tune, lvglbuild, memory, moonclient, motion, perf-lab, pipeline, print-live, render, rga, startup, stockload, tabswitch, touch-feel |
