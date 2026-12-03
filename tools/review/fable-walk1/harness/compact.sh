#!/bin/bash
# compact.sh JOURNEY: one line per step from the log (rail/top-bar chrome removed)
grep -v '^$' "$(dirname "$0")/../log-$1.txt" | grep -v '\[  8,\|\] Light$\|\[544, 20\]' | awk '
  /^== /{ if (line) print line; line=""; print ""; print $0; next }
  /^      \[/{ sub(/^      \[ *[0-9]+, *[0-9]+\] /, ""); line = line (line ? " | " : "      ") $0; next }
  { if (line) print line; line=""; print substr($0,1,240) }
  END{ if (line) print line }'
