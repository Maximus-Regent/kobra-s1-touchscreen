#!/bin/sh
# The lead stops the installed app before running this on the same boot.
set -eu
app=$1
archive=$2
case "$app" in /*/90-kobra-ui) ;; *) exit 2 ;; esac
[ -d "$app" ] && [ ! -L "$app" ] && [ -r "$archive" ] || exit 2
stage=$(mktemp -d "$(dirname "$app")/.stockload-recovery.XXXXXX")
previous=$stage/previous
trap 'if [ ! -e "$app" ] && [ -d "$previous" ]; then mv "$previous" "$app"; fi' EXIT
trap 'exit 1' HUP INT TERM
tar -xzf "$archive" -C "$stage"
(
    cd "$stage/app"
    sha256sum -c ../SHA256SUMS >/dev/null
    [ -f .keep-stock-ui ] && [ ! -e .no-auto-reboot ]
)
"${KOBRA_PYTHON:-python}" "$stage/app/reboot_guard.py" hold-arm >&2
mv "$app" "$previous"
mv "$stage/app" "$app"
printf 'Previous app preserved in %s\n' "$previous"
