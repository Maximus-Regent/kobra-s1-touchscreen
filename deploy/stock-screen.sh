#!/bin/sh
set -eu
if [ "$#" -ne 1 ] || [ "$1" != --dry-run ]; then
    echo "Usage: $0 --dry-run (prints the recovery plan only)" >&2
    exit 2
fi
cat <<'PLAN'
Plan only. Follow these steps while the printer is idle and the screen is available.

1. Confirm the printer and ACE are idle, the print queue is empty, and the heaters are off. Avoid sending any new jobs until the restart finishes.
2. From the printer SSH shell, disable only the Kobra screen app:
       . /useremain/rinkhals/.current/tools.sh
       disable_app 90-kobra-ui
   Check that is_app_enabled 90-kobra-ui prints 0 before proceeding.
3. Schedule a normal printer restart from the printer controls or power-cycle it
   while idle. If the firmware still provides the stock Anycubic UI
   (K3SysUi), it starts with Kobra screen disabled.
4. To return to the custom screen, enable Kobra screen from the Apps manager,
   or use enable_app 90-kobra-ui, then restart while idle.
PLAN
