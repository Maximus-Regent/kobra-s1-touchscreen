# Home boot handoff merge

The retained [Home adapter](hero3d.py) supersedes the bootscreen track's [PATCH-HERO.diff](../../../perf/bootscreen/PATCH-HERO.diff). The [app and supervisor delta](../../../perf/bootscreen/PATCH-INTEG.diff) supplies ownership and reveal wiring. [Home hooks](HOOKS.md)

- Merged adoption into the single-rest-frame loader. The receipt's angle and decoded light-off SHA-256 are checked before freezing, with explicit guards in draw, update, timer and touch paths.
- Read `HOME_HERO_RECT` and `BOOT_FRAME_PERIOD` from the bootscreen team's [shared module](hero_layout.py). `attach_home()` keeps L8's retained lifecycle hooks, including cleanup when the temporary loading root is deleted.
- Keep the next three consecutive indices at 125 ms each. After the third frame, hold for 300 ms and ease by the shortest path to frame 0. Canceling the reveal makes the held angle eligible for a live redraw. Ordinary Home intro stays off.
- `wake_deadline()` connects the boot beat and the regular six-second idle dwell to L8's scheduler. A touch cancels motion and restarts the regular dwell on release.

[Boot host checks](check-boot.py) verified zero changed pixels on first Home paint in both modes, the fade hold, frame order and retained KMS handoff. [Idle deadline check](check-wake.py)
