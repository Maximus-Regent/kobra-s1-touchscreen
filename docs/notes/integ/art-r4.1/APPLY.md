# ART-r4.1 integration package

The reference base is frozen L17.9, manifest digest 1a5977370df125a74e2c0f80769a08cc116d96fd5b8de4171c38e90d56ca9800. The staged L17.9-ART app manifest digest is b5151d32ee26dab499f18b1d6dd2f85f3270432a88260f44ec9e890f6f18d6cc. The same source patch also replayed at zero fuzz on the earlier L17.8.

Verify the bundle with sha256sum -c SHA256SUMS. Apply PATCH-ART-r4.1.diff with patch --fuzz=0 -p1 in a private copy of the app. Then replay FILES.tsv. Copy each copy row from files/ to its app-relative path, keeping file modes. The remove rows describe three inherited host bytecode files. Remove them from the private copy after checking the listed hashes if they exist.

The printer pack is 63aed96f15af30542b8431b8c878de7e6cf9e94ae288125f7e75346030a96a89 and the ACE pack is ce53f18d015ae8dd2257b34299b8ed52acaef4f1d40cb91fb1d9ee366e610b61. Keep boot-assets/hero.index, hero.raw and startup.raw paired with the printer pack. The regenerated boot assets keep the existing boot player and waiting overlays.

The separately shipped status face manifest and faces.bin are the updated r4.2 pair. The matching hero_display.py reads that pair. To update the faces in a later art handoff, replace hero_display.py and the entire status_faces/ pair together. The r4.2 runtime requires the manifest track key. The native display helper rebuilds to SHA-256 344a4bf6bacc2a8f1b0194f14be0455b75088632926f10d6ffa70cb31071c571 from the staged C source.

The adapter preserves the frozen app's mmap buffers, Memory r4 and PRINTMODE. An active print can update the display tile while the angle, lamp pose, and base image bank stay fixed. The Home fallback uses the compact status when its face is out of view. Startup holds the outgoing frame before showing live status.
