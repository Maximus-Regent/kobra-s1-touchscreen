#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
old=${1:?Supply a verified archive}
name=${2:?Supply a fresh session name}
[[ $old =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ && $name =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]]
sha256sum --check --status "results/$old/staged.sha256"
mkdir "results/$name"
cp ".build/joint-$old.tar" ".build/joint-$name.tar"
sed "\$s/joint-$old\.tar/joint-$name.tar/" "results/$old/staged.sha256" >"results/$name/staged.sha256"
sha256sum --check --status "results/$name/staged.sha256"
