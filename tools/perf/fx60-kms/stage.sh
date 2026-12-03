#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/fx60-kms
package=build/package
mkdir -p "$package"/{base,app}
bash build.sh
stage_app() {
    sed -e 's|/tmp/kobra-ui-app.pid|/tmp/fx60-kms/app.pid|g' -e 's|/tmp/kobra-ui.log|/tmp/fx60-kms/app.log|g' \
        -e '/^if __name__ == .__main__.:$/a\    from app_lab import install\n    install(App, lv)' "$1"
}
stage_app pipeline-base/main.py > "$package/base/main.py"
stage_app main.py > "$package/app/main.py"
sed -e 's|/tmp/fake.json|/tmp/fx60-kms/fake.json|g' -e 's|/tmp/fake-posts.log|/tmp/fx60-kms/fake-posts.log|g' \
    -e "s|^ThreadingHTTPServer(('127.0.0.1', 7199), H).serve_forever()|server = ThreadingHTTPServer(('127.0.0.1', 7199), H)\nprint('fx60 proxy bound', flush=True)\nserver.serve_forever()|" \
    ../../fakemoon.py > "$package/fakemoon.py"
cp moon.py fbdev_180.py thumb_cache.py kms_display.py kms_motion.py app_lab.py build/kms_pixels.so "$package/app/"
cp app_lab.py pipeline-base/{moon.py,fbdev_180.py,thumb_cache.py,kms_display.py} "$package/base/"
cp demo.py probe.py kms_display.py kms_motion.py build/{home.raw,filament.raw,kms_pixels.so} \
    panel_runner.py ../../ktouch.py "$package/"
tar -cf build/panel.tar -C "$package" .
