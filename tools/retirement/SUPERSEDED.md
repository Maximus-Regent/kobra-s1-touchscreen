# Superseded retirement artifacts

- `SUPERSEDED-L14-stock-retirement.tar.gz` and `RETIREMENT.diff` are historical L14 experiments. The L14 archive did not include the later native ACE dryer remaining-time check.
- The unversioned `L17-stock-retirement.tar.gz`, `RETIREMENT-L17.diff` and `host-rehearsal-L17.log` predate the Opus fix round. The Wi-Fi-only rehearsal used those unversioned paths. The Opus review records its own earlier archive checksum.
- The dated L17 R2 archives, including the initial R2 attempt, are review evidence. They predate the temperature limits, the timed hold flag and the deploy-backup fallback.
- `20261203T035212Z.HYu4LI/` and `20261203T035555Z.b9IxNP/` are failed R3 attempts preserved as evidence. Neither directory contains a release archive.
- `20261203T035751Z.PGes6m/` contains the reviewed L17.2 R3 implementation and the pinned deploy kit. The matching `panel-kit-20261203T042047Z.ZLF1qC/` targets L17.2.
- `L17.10-REL-20261203T125508Z.SnAew9/` is a failed rehearsal preserved as evidence. Any `L17.10-REL-fixture-r5-*/` output is a synthetic successor test.
- The old `L17.10-REL-20261203T125548Z.zl69ky/` and `L17.11-REL-20261203T133506Z.e1k8wc/` packages omit the required ARM snapshot helper. The latter contains the b9114c09 audit baseline. `L17.11-REL-20261203T133318Z.E9iPI1/` is an earlier rehearsal.
- Use `L17.11-REL-20261203T135700Z.JNlalQ/` for the release artifacts with the pinned helper. Use the artifact directory printed by a successful `rebase-retirement.sh` run when the lead selects a newer base.
