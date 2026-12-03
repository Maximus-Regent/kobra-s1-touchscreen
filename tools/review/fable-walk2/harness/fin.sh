#!/bin/bash
# After the walk: confirm the frozen build under scratch/integ/stack was not touched.
cd /home/z/kobra/scratch/integ/stack/L17.7-ART-r4.1/app && sha256sum -c ../SHA256SUMS 2>/dev/null | awk -F': ' '{n[$2]++} END{for (k in n) print k, n[k]}'
find . -newer ../SHA256SUMS -type f | head -5; echo "files newer than the manifest: $(find . -newer ../SHA256SUMS -type f | wc -l)"
