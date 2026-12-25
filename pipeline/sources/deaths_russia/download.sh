#!/bin/bash
# download.sh URL OUTFILE [maxtime]: polite download with retries; rejects archive error pages
SOURCES="${CLOCK_LAWS_SOURCES:-data/raw/sources}"  # working folder with the downloaded originals
u="$1"; o="$2"; t="${3:-80}"
[ -s "$o" ] && { echo "have $o"; exit 0; }
for i in 1 2 3; do
  c=$(curl -sL --max-time $t --max-filesize 100000000 -A research-script -w '%{http_code}' "$u" -o "$o.part")
  if [ "$c" = 200 ] && ! head -c 400 "$o.part" | grep -q 'Temporarily Offline\|504 Gateway'; then mv "$o.part" "$o"; echo "ok $c $(stat -c %s "$o") $o"; sleep 1.5; exit 0; fi
  echo "try $i code $c $o"; sleep $((3*i))
done
rm -f "$o.part"; exit 1
