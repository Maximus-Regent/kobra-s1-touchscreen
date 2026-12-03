# Rinkhals settings for a lighter installation

These are operator changes for the lead after review. The benchmark harness leaves installed settings alone.

| Need | Installed control | Effect |
|---|---|---|
| Keep the Rinkhals camera with less capture work | Set **mjpg-streamer → Camera 0** to **640×480**, then restart the app while the printer is idle | Lower resolution. The installed camera enumerated this option. Verify image quality and measure on the printer before assuming a CPU saving. |
| Use Anycubic's camera in the Anycubic app | Stop and disable **mjpg-streamer** in the Apps manager | Rinkhals starts `gkcam` on stop. Moonraker camera clients lose the Rinkhals stream, and stock capture may still use CPU. |
| Remove camera capture when it is unused | The installed camera app has no camera-off or on-demand setting for **Camera 0** | `Anycubic` hands the camera to stock software. A real capture-off feature needs service ownership that leaves both streamers stopped and knows how to restore the selected streamer. |
| Keep just one browser dashboard | Stop and disable the unused **Mainsail** or **Fluidd** app | Mainsail uses port 4409 and Fluidd uses 4408. Mainsail also owned the port 80 relay on this printer. Direct Moonraker clients on 7125 can continue to use their configured address. |
| Remove the Rinkhals portal | Stop and disable **Rinkhals Web** | Removes the system dashboard and web app-management interface on port 8090. |

The installed `mjpg_monitor.sh` builds its inputs from the detected MJPEG resolutions and passes `-r` to `input_uvc.so`. It exposes no FPS setting. The small secondary web apps offer little CPU relief when idle. Keep **Hostname & DNS** if clients use `.local`. Its app-level control also governs the separate DHCP-hostname watchdog.

The lower-resolution choice has this equivalent setting for the lead's maintenance session. Restart **mjpg-streamer** via the app manager while idle to select the new resolution. Set the same property back to `1280x720` and restart to restore today's configuration.

```sh
. /useremain/rinkhals/.current/tools.sh
set_app_property 30-mjpg-streamer camera_0 640x480
```
