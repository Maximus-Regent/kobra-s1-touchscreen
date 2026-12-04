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

## Hosted checks

The [Verify workflow](.github/workflows/verify.yml) runs on pull requests and pushes to `main`. It runs
`bash scripts/verify.sh` and the UX, live status, stock watchdog, Home pack and native transition tests
on Ubuntu 24.04. Run the same tests locally with `python3 -B tools/tests/run-unit-tests.py` and the
`check-*.py` commands in the workflow's unit test step. The Home pack tests need Pillow and liblz4.
The native transition fixtures need CFFI and a C compiler.

Checkout fetches the LFS assets used by verification under `app/` and `docs/media/`. GitHub Actions restores
the LFS object cache first so Git LFS only downloads missing objects. A cold run downloads the relevant assets
and saves a new cache after repository verification. The release workflow uses the same LFS cache and shares
the pinned LVGL binding cache.

The workflow builds and caches the pinned headless LVGL binding and host hero codec, then runs
the host smoke suite. Pull requests compare screenshots with the PR base commit and fail on new or worse
layout findings. Pushes to `main` render the current screens to catch rendering errors, tracebacks and
unexpected network access. The FFmpeg thumbnail benchmark runs in the full local suite. See the
[host test guide](tools/README.md#host-tests) for local setup and screenshot comparisons.

Run the longer host resource-growth check from GitHub Actions by manually running Verify with `soak` enabled.
With the host dependencies in place, run the same check locally with
`nice -n 19 python3 -B tools/tests/soak.py --check`.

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
