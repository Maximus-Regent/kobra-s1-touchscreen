# Deploy tooling (release candidate)

| File | Runs on | Purpose |
|---|---|---|
| `build-package.sh`, `package.py` | build host | Build a verified `kobra-ui-<stamp>.tar` + `.sha256` from `app/` |
| `deploy.sh`, `rollback.sh`, `transaction.py` | printer | Preflight, verified backup, atomic swap, health check, rollback |
| `tree.py`, `journal.py`, `printer_idle.py` | both | Manifests and verification, the build journal, the Moonraker idle preflight |
| `stock-screen.sh` | printer | Prints the steps to switch to the stock screen (`--dry-run`) |
| `dry-run.py` | build host | Full host rehearsal against a fake printer root and a fake Moonraker |

The full procedure is in [docs/DEPLOY.md](../docs/DEPLOY.md).
