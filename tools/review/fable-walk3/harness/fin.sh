#!/bin/bash
# After the walk: confirm the frozen build under scratch/integ/stack was not touched.
cd /home/z/kobra/scratch/integ/stack/L17.10-REL/app || exit 1
sha256sum ../SHA256SUMS | cut -c1-64
sha256sum -c ../SHA256SUMS 2>/dev/null | awk -F': ' '{n[$2]++} END{for (k in n) print k, n[k]}'
echo "files in manifest: $(grep -c '' ../SHA256SUMS); files on disk: $(find . -type f | wc -l)"
echo "files newer than the manifest: $(find . -newer ../SHA256SUMS -type f | wc -l)"
