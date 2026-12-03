#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
stage=$(realpath "$1")
[[ $stage == /tmp/tmp.* && -f $stage/measure-priority && -f $stage/panel-cold.py ]]
sed -e 's|/tmp/fake.json|/tmp/startup/fake.json|g' \
    -e 's|/tmp/fake-posts.log|/tmp/startup/fake-posts.log|g' \
    -e '/^    def do_GET(self):/a\        if self.path == "/_startup_ready": return self.send(200, {"ready": True})' \
    ../../fakemoon.py > "$stage/fakemoon.next"
cp panel-cold.py "$stage/panel-cold.next"
mv -f "$stage/fakemoon.next" "$stage/fakemoon.py"
mv -f "$stage/panel-cold.next" "$stage/panel-cold.py"
