# Private Design and 3D preparation

The trial lives in `preport/app`. The published rebase target stays `integ/app` until the lead releases the gates. Refresh the source patches before the real port.

The current Design diff replays cleanly in `reference-design`, and the combined Design3D `INTEGRATE.diff` replays at zero fuzz on that reference in `reference-3d`. The three-way comparison against the current integration base finds 81 conflicts in `main.py`. `moon.py` merges at the line level. These references contain prototype code for layout comparison.

The trial port carries the Design tokens and asset packs, retained chrome, revised Home, Files and Start layout, Filament, Controls, Settings, Print, Done, Offline and Error layouts. The host smoke checked navigation, persistent Files grid identity, Print, modal close, Done, Error and startup. The trial was built on the ordered-evdev tree. Rebase it against the accepted KMS tree after Design r5 sign-off, then reconcile the two thumbnail caches and rerun the Design pixel matrix. [Private smoke](evidence/harness.log)

The copied 3D modules take the shared widget event and deletion functions. The native ACE suite passed lifetime and failure recovery and matched all four scene hashes and all 16 occupancy hashes from the original. The Hero copy uses the shared flick, settle and timer values. Its retained Home attachment and eligibility checks still need the final port. [ACE host evidence](host-widget.json)

| Surface | Port boundary |
| --- | --- |
| Foundations | Keep `set_fill`, `widget_event`, `delete_widgets`, `Motion` and `LinearFill`. Port final fonts and measurements into label builders. Use the icon recolor API for state changes. |
| Home and ACE | Attach each widget once in its retained root. Gate hero animation on actual Home activation, an open modal and dim state. Pass widget lifecycle helpers into both modules. Reuse `ui_motion` timing and review the prototype intro against the sprint's no-entrance-cue requirement. |
| Thumbnails | Carry forward Design's well, band, gamma and missing-image treatment. Select the upstream source using Pipeline's size policy. Run conversion off the UI thread and update the retained contents when a converted descriptor is ready. Apply one decoded memory budget before activating both caches. |
| Files and Start | Keep the persistent grid and current tile paths. Rebuild only thumbnail and footer content when measured chip inputs change. Reserve Start's two tool-count layouts inside retained regions and keep the slot dialog controls live over the frozen backdrop. |
| Filament and Controls | Keep slot selection and control subtabs as in-place updates. Feed ACE from Render's retained gate snapshot and Filament busy state. Route bay and row selection to the same guarded handler. |
| Print family and system | Keep active labels and small structural regions. Port final geometry and error/QR layout. Preserve cancellation and recovery paths, modal freeze and Pipeline's eventual present-before-wake order. |
