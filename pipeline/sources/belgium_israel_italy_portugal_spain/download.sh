#!/bin/bash
# usage: download.sh URL OUT  (raw folder relative) ; one request, 1.2 s pause
SOURCES="${CLOCK_LAWS_SOURCES:-data/raw/sources}"  # working folder with the downloaded originals
cd $SOURCES/belgium_israel_italy_portugal_spain/raw
mkdir -p "$(dirname "$2")"
curl -sSL --compressed -A research-script --max-time ${T:-80} --max-filesize ${M:-300000000} -o "$2" -w "%{http_code} %{size_download} %{content_type} %{url_effective}\n" "${@:3}" "$1"
sleep 1.2
