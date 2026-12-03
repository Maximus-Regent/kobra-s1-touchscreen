# Rebuild at the SAME cache path as the track (private mount namespace; the track's cache stays untouched).
set -e
sudo unshare -m bash -c 'mount --bind /home/z/review-lvglbuild-work /home/z/lvglbuild-work &&
  cd /home/z/kobra/scratch/review/lvglbuild/rebuild && sudo -u z env HOME=/home/z PATH=$PATH LVGL_WORK=/home/z/lvglbuild-work bash build.sh tuned'
sha256sum /home/z/kobra/scratch/review/lvglbuild/rebuild/artifacts/tuned/lvgl/lvgl-arm-linux-uclibc.so /home/z/kobra/scratch/perf/lvglbuild/artifacts/tuned/lvgl/lvgl-arm-linux-uclibc.so
ls -la /home/z/lvglbuild-work/tuned/lvgl-arm-linux-uclibc.so
