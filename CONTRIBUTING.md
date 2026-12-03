# Contributing

`main` is always releasable. Every change, from the first one after the initial import on, lands through a
reviewed pull request. Nothing is pushed directly to `main`.

## Workflow

1. **Branch** from an up-to-date `main` and name the branch after the kind of change:

   | Prefix | Use for |
   |---|---|
   | `feat/…` | New behaviour or screens (`feat/files-search`) |
   | `fix/…` | Bug fixes (`fix/wake-swallows-tap`) |
   | `docs/…` | Documentation only (`docs/runbook-recovery`) |
   | `media/…` | Renders, screenshots, README media (`media/hero-r4-lighting`) |

   Use `chore/…`, `perf/…` or `native/…` when they describe the change better.

2. **Keep each PR to one logical change.** Split refactors from behaviour changes, and app changes from media
   swaps.

3. **Update [`CHANGELOG.md`](CHANGELOG.md)** under `## [Unreleased]` in the same PR.

4. **Fill in the PR template** ([`.github/pull_request_template.md`](.github/pull_request_template.md)): summary,
   why, test evidence, printer-safety impact, rollback.

5. **Review.** A reviewer who didn't write the change reviews it and merges it.

6. **Squash-merge only.** The PR title becomes the commit subject, so write it as one imperative sentence
   (`Fix wake swallowing the first tap after dim`). Head branches are deleted on merge.

## Before you open a PR

- Run `scripts/verify.sh`. It checks the app manifest and compiles every Python file.
- If you changed anything under `app/`, regenerate the manifest with `scripts/verify.sh --update` and commit it.
- If you changed native code, rebuild with the scripts in [`native/`](native/) and update `native/SHA256SUMS`.
- Test interactive behaviour against the fake Moonraker ([`tools/fakemoon`](tools/fakemoon/)), never against the
  real printer API. Follow the hardware rules in [docs/RUNBOOK.md](docs/RUNBOOK.md#testing-on-the-hardware).
- Attach evidence: host test output, panel screenshots, or perf numbers with their method (see
  [docs/PERFORMANCE.md](docs/PERFORMANCE.md#how-to-measure)).

## Printer safety is a review gate

A PR that sends a new printer command, changes the supervisor's crash or reboot policy, changes scheduling
priority, or raises steady memory use must say so in the safety section, with numbers. Reviewers reject changes
that could interrupt a running print, starve `gklib`, or remove the way back to the stock screen.

## Large files

Render packs, raw boot frames and other binary runtime assets go through Git LFS (see
[`.gitattributes`](.gitattributes)). Render documentation art natively at 3840 px wide or larger. Publish
800 × 480 captures as 3200 × 1920 nearest-neighbour PNGs and retain the originals. Use LFS for media over
2 MB when GitHub displays it inline, and confirm the PR branch renders the images at the intended widths.
See [docs/media/README.md](docs/media/README.md) for formats and animation budgets.

## Releases

Tag releases from `main` with annotated tags (`vMAJOR.MINOR.PATCH[-rcN]`). Move the `Unreleased` entries into a
new version section in the same PR that prepares the release.
