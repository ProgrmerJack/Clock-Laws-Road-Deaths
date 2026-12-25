#!/bin/bash
# Whole-country hourly files of BASt, straight from the office, one after the other, resumed when cut
SOURCES="${CLOCK_LAWS_SOURCES:-data/raw/sources}"  # working folder with the downloaded originals
cd $SOURCES/traffic_europe/raw/de_all
for f in 2014_A_S 2018_A_S 2018_B_S 2017_A_S 2019_A_S 2017_B_S 2019_B_S; do
  for t in 1 2 3 4 5 6; do
    [ -s $f.zip ] && break
    curl -sS -f -C - -A research-script --max-time 1500 --max-filesize 420000000 -o $f.part https://www.bast.de/videos/$f.zip && unzip -tqq $f.part && mv $f.part $f.zip
    sleep 31
  done
  ls -la $f.*
done
