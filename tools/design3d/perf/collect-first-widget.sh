#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
scp -q 'kobra:/tmp/design3d/widget*.log' 'kobra:/tmp/design3d/design3d-widget-*.bgra.z' 'kobra:/tmp/design3d/fake.out' widget/
scp -q 'kobra:/tmp/design3d/fixed-*.log' 'kobra:/tmp/design3d/design3d-png-*.bgra.z' \
    'kobra:/tmp/design3d/design3d-a8-*.bgra.z' 'kobra:/tmp/design3d/design3d-argb8888-*.bgra.z' formats/
python3 panel_pixels.py formats
python3 panel_pixels.py widget
ssh kobra 'rm -f /tmp/design3d/widget-*.log /tmp/design3d/design3d-widget-*.bgra.z'
