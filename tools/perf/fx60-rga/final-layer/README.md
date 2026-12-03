# FX60 integration layer

This set targets `scratch/integ/stack/L13-review-prefix/app`. Its parent `SHA256SUMS` is `20445ef5fceb9d73ed2371d5cd8a8b1f2e2c0c12fa7e4b3d94e42b8dfef80be2`. The base `main.py` is `b3e3ba5512eccadd226362ee26db945279be85b6e919eef36a75e70a56edf7de`.

Apply after the r5.1 port and before the BUDGET and PRINTMODE layers. Work in a writable private copy of the app and set `APP` and `BUNDLE` to absolute paths before running these commands.

```sh
(cd "$BUNDLE" && sha256sum -c SHA256SUMS)
for layer in PATCH-INTEG.diff PATCH-INTEG-DELTA.diff PATCH-INTEG-FIXES-DELTA.diff; do
    patch --batch --fuzz=0 -p1 -d "$APP" < "$BUNDLE/$layer"
done
install -D -m 0644 "$BUNDLE/artifacts/ui_transition.so" "$APP/artifacts/ui_transition.so"
```

The supplied ARMv7 NEON library is the same binary loaded under QEMU from the extracted release archive. To rebuild it with the RV1106 uClibc toolchain, run `bash build-transition.sh` in the patched app. `PATCH-INTEG.diff` adds that script and the C source.

The rail defaults to a primed slide. `KOBRA_TRANSITION=fade` selects the primed fade. Add `KOBRA_FADE=cut` to use the cached cut for a fade selection. The watchdog may cut before the first page is submitted. Once the first page is queued, the fade follows the KMS timeline and skips expired intermediate frames. A deliberate press during either transition is consumed and requests the endpoint.

The exact host archive `joint-l13-release-clock.tar` is `3ad5d308fef3484871d9032e010ab7addd9a0a603e1d3a7aee7e7f231df2f51a`. Its checks include 12 transition regressions, 10 KMS ownership tests, ARM QEMU, both navigation effects, the cut override, no-player startup with a first flip pending, and the rollback replay at 50, 150 and 280 ms into a Controls slide. Integration owns the 20-trial post-r5 panel check of the corrected watchdog. [Report](../REPORT.md) · [Host archive checks](../results/l13-release-clock/archive-check.log) · [Controls rollback replay](../results/l13-release-clock/controls-host.log)
