#!/bin/bash
# Russia: the monthly reports of Rosstat on the social situation. ROSSTAT_CA: file with the root certificate of the server.
SOURCES="${CLOCK_LAWS_SOURCES:-data/raw/sources}"  # working folder with the downloaded originals
cd $SOURCES/deaths_russia/raw/ros
CA="${ROSSTAT_CA:?set ROSSTAT_CA to the root certificate}"
for n in 'social.zip' 'social(1).zip' 'social(2).zip' 'social(4).zip' 'social.rar' 'social (1).rar' 'social(3).rar' 'social(5).rar' 'social(6).rar' 'social(7).rar' 'social(8).rar' 'social(9).rar' 'social19.rar'; do
 [ -s "$n" ] && continue
 u="https://rosstat.gov.ru/storage/mediabank/${n// /%20}"
 curl -sLg --max-time 600 --max-filesize 90000000 -A research-script --cacert $CA -o "$n.part" -w "%{http_code} %{size_download} $n\n" "$u" && mv "$n.part" "$n"
 sleep 3
done; echo DONE
