## Summary

<!-- What changes, in one or two sentences. One logical change per PR. -->

## Why

<!-- The problem this solves or the goal it serves. Link an issue if there is one. -->

## Test evidence

<!-- Tick what applies and paste results, screenshots or numbers. -->

- [ ] `scripts/verify.sh` passes
- [ ] Host tests and replays:
- [ ] Panel run against the fake Moonraker (`:7199`). Screens and states exercised:
- [ ] Perf numbers (method, samples, before and after):

## Printer-safety impact

- **Printer commands:** does this send any new or changed command to Moonraker or Klipper? <!-- none / list them -->
- **Print behaviour:** can this affect a running print, the supervisor's restart or reboot policy, or the way back
  to the stock screen? <!-- no / explain -->
- **CPU / priority:** <!-- impact on UI CPU, nice levels, gklib -->
- **Memory:** <!-- impact on RSS and MemAvailable, new caches and their shed path -->

## Rollback

<!-- How to undo this: revert the PR and redeploy, `deploy/rollback.sh`, an env flag that disables it, etc. -->

## Checklist

- [ ] `CHANGELOG.md` updated under `[Unreleased]`
- [ ] Docs updated (README, `docs/`) where behaviour or setup changed
- [ ] `app/SHA256SUMS` regenerated if `app/` changed, `native/SHA256SUMS` if binaries changed
- [ ] No secrets, LAN addresses, hostnames or personal data in code, docs or screenshots
