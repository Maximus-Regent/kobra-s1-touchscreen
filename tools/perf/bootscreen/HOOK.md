# Supervisor and app hook

Stage the ARM `boot-player` executable in the app root. Copy the contents of `assets/` into `boot-assets/`. The production assets use all 72 printer-only views from the published Home pack.

Only the startup supervisor can start the player. Keep the stock UI on the panel during provisioning and until its wireless workers can continue independently. Start the player after confirming all stock UI instances are stopped. A supervisor restart with K3SysUi already paused and IPv4 ready goes directly to the app. When the configured network is still connecting, start the player with `connecting`. The player detects IPv4 on wlan0, and the supervisor may also publish `connected`. If startup elects to proceed offline, leave the player on `offline` or let the 20-second Connecting timer show that message.

```sh
KOBRA_BOOT_PARENT=$$ nice -n 19 ./boot-player --stage "$KOBRA_BOOT_STAGE" --handoff "$KOBRA_BOOT_HANDOFF"
```

Use one private `/tmp/kobra-ui-boot.<supervisor PID>/` per launch. Run the above command in the background and retain its PID. Export `KOBRA_BOOT_STAGE` and `KOBRA_BOOT_HANDOFF` to Python. The directory and files must be controlled by the supervisor. Publish stage tokens as whole-file renames on the same filesystem. Supervisor stage changes are complete before Python owns the stage file. An optional second line contains the public SSID only during Connecting. Use `wpa_cli status` or a single enabled entry from `list_networks`. The player renders printable ASCII SSIDs up to the WLAN limit of 32 bytes and fits text with a measured ellipsis. Other names use the standard Connecting message.

| Token | Visible status |
| --- | --- |
| `starting` | Starting up… |
| `connecting` | Connecting to Wi-Fi, optional SSID and pulsing Lucide arcs |
| `connected` | Wi-Fi connected, then Connecting to printer… after 500 ms of visual dwell |
| `offline` | Still looking for Wi-Fi / The screen will open without it in a moment. Connecting reaches this after 20 seconds. |
| `loading` | Connecting to printer… |
| `handoff` | Terminal. Keep the last displayed angle and status, publish both, unmap and exit. |

The first player write logs `[startup uptime=<seconds>] boot player first frame written`. The player owns the `stage.lock` exclusive flock throughout framebuffer access. Python replaces the stage with the terminal token, acquires that same lock, and reads the receipt while holding it. The shell may map a late or failed player to the static splash at the takeover point. A late player sees the terminal token under the same lock and exits before touching the framebuffer.

The receipt is `v1 FRAME MONOTONIC_NS PACK_ID FRAME_SHA256\n`. FRAME is the last displayed zero-based Home index. MONOTONIC_NS is Linux CLOCK_MONOTONIC after its blit. PACK_ID is the original manifest identity or `-` for loose source frames. FRAME_SHA256 describes the logical B,G,R,0xFF raster of that light-off frame at 336×428. Before the v1 receipt, the player also publishes `handoff.status`, the exact logical XRGB8888 344×128 status rectangle. The receipt format is unchanged. The app verifies the frame digest and the native geometry through `hero_layout.py`, then presents that hero and the same status pixels. Through the 280 ms cubic reveal, only the boot status and Home chrome change. The hero resumes with the next three consecutive turntable indices and then returns to normal Home behavior.

Claim after the first completed view layout and before `lv.screen_load`. Startup opens KMS after claim and keeps fb0 intact through the first KMS completion. The app logs the last fb0 timestamp and first KMS event timestamp with the accepted frame SHA-256. A timed-out claim exits the app. The supervisor reaps the optional player before retrying. Keep the terminal stage and lock inode until both contenders finish. The stop hook waits on the framebuffer lock before changing the panel.

The app considers a pending or displayed boot receipt before NOFLASH's warm-restart Home fallback. A cold boot awaiting local printer state may retain the final boot frame for the existing three-second startup grace. Startup's 350 ms initial-status wait stays in place. As soon as the app can draw Home, call the merged adapter through `attach_home`, `adopt_boot_frame` and `release_boot_frame`. Only the active reveal gates Instant-nav capture. Navigation, Home widget deletion and exceptions retire the shared Motion track and release the capture guard.

Apply [PATCH-INTEG-REBASE.diff](PATCH-INTEG-REBASE.diff) after NICE-REBASE. The exact target is `scratch/integ/sprint-stack/L8-k3pid-nice/app`. The delta keeps `update_priority()` and `ui_priority.first_frame()` in the first-frame path. It includes [SUPERVISOR.diff](SUPERVISOR.diff) and the managed Home handoff. Stage the merged [3D adapter](../../design3d/integ3d/home/BOOT-MERGE.md) with the production pack. [PATCH.diff](PATCH.diff) and [PATCH-INTEG.diff](PATCH-INTEG.diff) record the earlier baseline and through-Instant-nav implementations.

## r5 waiting layout

Apply [PATCH-R5-WAITING.diff](PATCH-R5-WAITING.diff) after the r5 port on the boot-rebased stack. Stage the refreshed [ARM player](boot-player) and the complete asset bundle including `waiting.lvraw`. The 3D adapter with the short ease to canonical f000 is supplied by design3d. Home and the boot waiting screens use the 336×428 hero option and the 344 px right column from r5.

Generate the boot bundle from the exact packed Home manifest. The boot bake uses the dark light-off base. The live Home adapter keeps its display layer hidden during the shared-element reveal and enables it when the hero resumes. The host replay verifies the receipt pack ID and first frame against that Home pack.

```sh
/usr/bin/python3 build_frames.py --pack "$HOME_PACK"
/home/z/venv-design/bin/python check-player.py
KOBRA_R5_TEST_HERO="$HOME_PACK" /home/z/venv-design/bin/python check-r5-wait.py "$R5_APP"
```
