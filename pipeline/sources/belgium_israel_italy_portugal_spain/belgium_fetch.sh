#!/bin/bash
# Belgium: the yearly files of crashes and casualties from the open data of Statbel, 2005-2025.
SOURCES="${CLOCK_LAWS_SOURCES:-data/raw/sources}"  # working folder with the downloaded originals
G="$(cd "$(dirname "$0")" && pwd)/download.sh"
cd $SOURCES/belgium_israel_italy_portugal_spain/raw
B=https://statbel.fgov.be
for y in $(seq 2005 2025); do for k in accidents casualties; do
 $G $B/en/open-data/road-$k-$y p/be_$k$y.html >/dev/null
 u=$(grep -oE 'href="[^"]*opendata/Verkeers[^"]*\.zip"' p/be_$k$y.html | head -1 | sed 's/href="//;s/"//')
 [ -z "$u" ] && { echo "$y $k none"; continue; }
 case "$u" in http*) ;; *) u=$B$u;; esac
 $G "$u" be/${k}_$y.zip
done; done
