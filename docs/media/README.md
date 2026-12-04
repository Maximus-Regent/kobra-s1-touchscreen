# Documentation media

The top-level README links each preview to the full-resolution file. Use the published paths below when refreshing the art.

| Files | Source and display | Publication format |
|---|---|---|
| `renders/{front_right,front_left,rear_right,front_right_light_off,front_right_red}.png` | Printer studio views, including the rear filament hub, lamp-off view and red filament | Native 3840 px wide or larger, lossless PNG |
| `renders/ace.png` | Blender Cycles still of the ACE Pro with coloured spools | Native 3840 px wide or larger, lossless PNG |
| `renders/{front_right,front_left,rear_right,front_right_light_off,front_right_red}.webp`, `renders/ace.jpg` | Inline README previews from the corresponding PNG masters | Same native dimensions, WebP quality 98 and JPEG quality 96 with full chroma resolution. The README banner and gallery share the front-right preview. |
| `renders/turntable.webp` | Complete rotation of the Blender printer scene | 3840 px wide, looping animated WebP at quality 100 with Sharp YUV conversion, target 25 MB or less |
| `screens/*.png` | Host LVGL captures from the app and an isolated Moonraker fixture. The Wi-Fi screen comes from a host run of the native boot player. | 3200 × 1920 PNG, exact 4× nearest-neighbour. The 800 × 480 originals are in [`screens/1x/`](screens/1x/). |
| `screens/filament-editor/*.png` | Filament entry, editor, unsupported material, pending, error and confirmed states from `tools/tests/check-filament-edit.py --shots`. | 3200 × 1920 PNG, exact 4× nearest-neighbour. |
| `panel/l1711-rel/*.png` | Physical KMS scanout from the L17.11-REL panel hold | 3200 × 1920 PNG, exact 4× nearest-neighbour. The 800 × 480 originals are in [`panel/l1711-rel/1x/`](panel/l1711-rel/1x/). |
| `renders/{home-r41-before-after,status-faces-r41-states,status-faces-r42-progress}.png` | Archived r4.1 and r4.2 comparisons in Design. Both status-face plates also have lossless WebP previews in the README. | Integer nearest-neighbour PNG, at least 3840 px wide. Source plates are in [`renders/1x/`](renders/1x/). |
| `thumbnail-comparison/{native-1x,nearest-4x}.png` | Before and after crops for the Home, Files, Start and Print thumbnail update | 3840 px-wide comparison canvases with 1:1 crops and exact 4× nearest-neighbour crops |
| `screens/icon-rendering.png`, `screens/live-type-comparison.png` | Panel icon and live readout comparisons | 3840 px wide, integer nearest-neighbour PNG |
| `screens/ux2-*.png`, `before-after/*-compare.png` | Walkthrough-2 strips and archived Home, ACE, Files and icon comparisons. The four `before-after/` plates also appear in the README. | PNG at least 3840 px wide. Enlarge with integer nearest-neighbour if needed and retain the source plate. |

## Publishing a refresh

1. Render Blender artwork at the intended pixel dimensions. Use PNG for lossless stills and quality 92 or higher for WebP or JPEG. For the loop, render each frame at the publication dimensions and encode as animated WebP to play inline on GitHub.
2. Capture LVGL screens at 800 × 480. Store the original in `1x/` and save a PNG at 3200 × 1920 with Pillow's `Image.Resampling.NEAREST`. Keep older comparisons tied to the original captured pixels.
3. Put images over 2 MB through Git LFS when they display inline on GitHub. Add the paths to [`.gitattributes`](../../.gitattributes), and open the affected page on the PR branch to check that the image decodes. If the inline viewer cannot load an LFS image, keep an inline Git copy within GitHub's size limit.
4. Keep the image's natural dimensions in the asset and set a readable display width using `<img width="…">` in Markdown. Update the table when a path or format changes.

Strip image text, EXIF and XMP metadata before publishing and confirm that the decoded pixels match.
Run `python3 tools/image-privacy.py docs/media` to check the published files for metadata, paths and email addresses. Use synthetic files and network information in new captures. Redact real addresses, network names, serial numbers and installation details from any evidence you publish.
