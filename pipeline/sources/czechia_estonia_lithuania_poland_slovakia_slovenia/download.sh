#!/bin/bash
# download.sh URL OUT  -> polite download into raw/
SOURCES="${CLOCK_LAWS_SOURCES:-data/raw/sources}"  # working folder with the downloaded originals
R=$SOURCES/czechia_estonia_lithuania_poland_slovakia_slovenia/raw
mkdir -p "$(dirname "$R/$2")"
curl -sSL -A research-script --max-time ${T:-80} --max-filesize 600000000 -o "$R/$2" -w "%{http_code} %{size_download} %{content_type} %{url_effective}\n" "$1"
sleep 1.2
