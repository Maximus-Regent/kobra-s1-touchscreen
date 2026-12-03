# Kobra S1 thumbnail converter

**Default filter — area.** The silver shaft and blue lid show a dark outline with Lanczos at 4×, especially with unsharp enabled. The 136×136 silver sample has 0, 321, and 484 pixels darker than the well in all three channels for area, Lanczos, and Lanczos with unsharp, respectively. Area leaves the smallest dark perforations a little softer. The [4× comparison](compare_4x.png) shows all three filters at both target sizes. The [out directory](out/) has the 18 actual-size PNGs and six BMP sidecars for area. The samples use `WELL=111316`, `OUTSIDE=1c1f24`, and radius 8 from the design spec.

## Decoder selection

Both paths decoded the same 512×512 RGBA `Metadata/plate_1.png` from sample t0. They returned byte-identical straight-alpha BGRA data. The decoded SHA-256 is `71a872739ceb2c967d2e5f5963ef943065a481550b5d01b3bc98c13909677b71`.

| Decoder | Process wall (s) | Python CPU (s) | Decode-stage wall (s) | Python VmHWM (KiB) |
| --- | ---: | ---: | ---: | ---: |
| Python zlib + unfilter | 5.7056 | 0.6716 | 0.7297 | 11,816 |
| Headless LVGL LodePNG | 16.4576 | 1.9481 | 14.0680 | 17,196 |

Each row is one fresh Python 3.11.6 process at nice 19. Process wall starts at the first Python timer and includes imports, the source read, and output hashing. CPU is process user + system time from `getrusage(RUSAGE_SELF)`. VmHWM is the process high-water mark from `/proc/self/status`. The decode stage starts after the PNG bytes and dimensions are read. For LVGL it includes the binding import, shared-library identity check, and `lv.init()`. The sweeps ran while other printer work was active, so wall times include scheduler delay.

The Python decoder is the shipped path because the worker starts a fresh process per thumbnail. It uses zlib with bounded inflation, per-row bytearray loops for Sub, Average, and Paeth, and packed integer addition for Up. It handles PNG color types 0, 2, 3, 4, and 6 at their standard bit depths, `tRNS`, and Adam7. Sources are capped at 8 MiB encoded and 1,048,576 pixels.

The native experiment used a cffi `lv_image_dsc_t` with `RAW_ALPHA` over the PNG bytes, `lv.init()`, and decoder open and close with `no_cache=1` and `premultiply=0`. The installed binding declares the decoder session and argument types opaque. The installed ARM library sets the session size to 76 bytes and writes the decoded draw-buffer pointer at byte 44. Its five argument bytes place `no_cache` at byte 2. The experiment used aligned cffi storage after checking the printer library's SHA-256, `fe8fa09c0d1fb2fab57e72bed25db7181220b8f7e895295d989e451dcbcbf501`, and copied ARGB8888 using `ffi.buffer` before closing the decoder. [Upstream LVGL decoder layout](https://github.com/lvgl/lvgl/blob/v9.4.0/src/draw/lv_image_decoder_private.h)

## Printer conversions

The test matched all three host sample PNGs byte-for-byte to the corresponding archive members on the printer.

| Sample | Print archive |
| --- | --- |
| t0 | `0915-1922-Lid_plate(01)_PETG_0.2_47m51s.gcode.3mf` |
| t1 | `0928-1723-Shaft_plate(01)_ABS_0.2_1h15m40s.gcode.3mf` |
| t2 | `1201-1646-Base plinth (top face down)_plate(01)_PLA_0.2_1h5m23s.gcode.3mf` |

Each run used the CLI entry point in a fresh nice-19 process and a single FFmpeg n5.1.3 child. Wall time covers the converter from its first Python timer through atomic rename. Child CPU is from `getrusage(RUSAGE_CHILDREN)`.

| Sample | Target (r8) | Wall (s) | Python CPU (s) | FFmpeg CPU (s) | Python VmHWM (KiB) | File (bytes) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| t0 | 136×136 | 3.3934 | 1.0555 | 0.0675 | 11,452 | 73,996 |
| t0 | 200×96 | 1.2122 | 0.9666 | 0.0576 | 11,432 | 76,812 |
| t1 | 136×136 | 1.2743 | 0.9588 | 0.0529 | 11,500 | 73,996 |
| t1 | 200×96 | 2.0878 | 0.9623 | 0.0548 | 11,476 | 76,812 |
| t2 | 136×136 | 1.8402 | 1.0433 | 0.0651 | 11,440 | 73,996 |
| t2 | 200×96 | 1.5234 | 1.0045 | 0.0555 | 11,468 | 76,812 |

One attempt was deferred when `MemAvailable` dropped below 40 MiB. The completed benchmark checked memory before each job. The BusyBox columns below are the raw `free -m` values, which this firmware reports in KiB. `MemAvailable` is from `/proc/meminfo`.

| Check | Free | Buffers | Cached | Free after buffers/cache | MemAvailable |
| --- | ---: | ---: | ---: | ---: | ---: |
| Before decoder runs | 23,592 | 3,396 | 80,924 | 107,912 | 81,368 |
| After decoder runs | 21,008 | 3,028 | 82,924 | 106,960 | — |
| Before production sweep | 4,416 | 2,080 | 100,056 | 106,552 | 80,124 |
| After production sweep and headless load checks | 12,840 | 4,660 | 92,988 | 110,488 | 83,768 |

## Use from the metadata worker

After `_meta_3mf()` or `_meta_moonraker()` returns, take the full-size plate PNG or largest available metadata PNG. Derive the destination using `thumbs.cache_path(cache_dir, relative_gcode_path, source_mtime_ns, w, h, radius, well, outside)`. Use the source print's `st_mtime_ns` for a stable key even when its extracted PNG is regenerated. The path tag includes a digest of the original relative path so files with the same basename in different folders have separate entries. Create the cache directory before scheduling work.

Prewarm cache misses for the newest six files after the list is available. Promote the visible selection and viewport rows if they change, deduplicate by destination, and queue the remaining files lazily. Keep one converter in flight and launch it at nice 19, for example:

```sh
nice -n 19 python3 thumbs.py SRC.png DST.bin 136 136 8 111316 1c1f24
```

Keep the thumbnail placeholder while the job runs. Publish the path to the UI on exit 0, and retry failed jobs through the worker's normal request flow. Defer background conversions during a print or limit them to visible misses with a delay between jobs. Check available memory before starting work when the printer is busy. Run `thumbs.prune(cache_dir, keep_prefixes)` in the idle worker, using `thumbs.cache_prefix(relative_gcode_path, source_mtime_ns)` for each live source revision.

Set `THUMBS_FILTER` to `area`, `lanczos`, or `lanczos-unsharp`. The unsharp variant uses 4:4:4 YUV for the 3×3 luma pass at amount 0.3. Clear the v1 thumbnail entries when changing the app's filter so they are recreated with that filter. `THUMBS_FFMPEG` can point to a host FFmpeg executable. The converter discovers the printer executable and sets its library path for the child.

The converter crops around alpha > 8, adds 6% padding, and expands to the target aspect ratio within source bounds. It composites onto WELL before scaling. A crop that fits at 1:1 is centered at its original size. When the source limits aspect expansion, the scaled crop is centered on a WELL canvas. Output corners blend to the immediate parent surface with 4×4 supersampling. The binary contains a 12-byte little-endian header and B,G,R,X pixels.

Call `thumbs_lv.show(parent, x, y, thumbs_lv.load(path))` on the UI thread. Supply the parent surface color as OUTSIDE when baking each thumbnail. The loader retains the pixel buffer and descriptor while an image uses them, including after LRU eviction. A delete callback releases the image's reference. The payload is 73,984 bytes per 136×136 entry and 76,800 bytes per 200×96 entry, plus a 56-byte cffi descriptor array and small Python objects. Twelve cached payloads total 867–900 KiB. Visible images can keep further entries alive until deletion.

## Verification

- `python3 -B test_host.py` in WSL with Pillow, DejaVu Sans, and FFmpeg on PATH or at `THUMBS_FFMPEG` reproduces the comparison sheet and previews. Verified all 18 output headers, sizes, and corner pixels. Compared the decoder with Pillow on six plate PNGs and generated grayscale, RGB, indexed, alpha, and Adam7 inputs. Checked all five scanline filters, 1:1 centering, semi-transparent compositing, cache pruning, and preservation of an existing output after a failed conversion.
- The printer's cffi structs confirm the 12-byte header and XRGB8888 format value `0x11`. LVGL's decoder-info call accepted all six in-memory descriptors. Each descriptor exposed the expected stride and byte-for-byte pixel data. Loading past 12 entries evicted old entries and preserved separately held handles. The binding's descriptor registry retained zero extra entries.
- Both alternate filters also ran on the printer for the 200×96 silver sample. The six area outputs and the one Lanczos output matched the WSL FFmpeg 9.0.2 previews pixel-for-pixel. The sharpened output differed in 3,176 of 19,200 pixels, with a maximum channel difference of 5 out of 255.
- The application-side display test remains for integration. Printer verification used no display or input device. The printer's `/tmp/design-thumbs` directory was removed after verification.
