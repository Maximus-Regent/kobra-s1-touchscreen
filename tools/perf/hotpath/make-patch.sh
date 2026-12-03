#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
candidate_dir=${2:-candidate}
if [[ -f ../../integ/READY ]]; then
    template=${1:-../../integ/app}
    output=${HOTPATH_PATCH_OUTPUT:-PATCH-EXPERIMENT.diff}
    mkdir -p "$candidate_dir"
    cp "$template/"*.py "$candidate_dir/"
else
    template=prototype
    output=PATCH.diff
fi
cp "$template/main.py" "$candidate_dir/main.py"
python3 apply_candidate.py "$candidate_dir"
python3 apply_hold.py "$candidate_dir"
status=0
diff -u --label a/main.py --label b/main.py "$template/main.py" "$candidate_dir/main.py" >"$output" || status=$?
[[ $status == 1 ]]
patch --dry-run -s -p1 -d "$template" <"$output"
echo "$output"
