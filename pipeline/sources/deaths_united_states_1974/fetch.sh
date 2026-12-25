#!/bin/bash
# national death files 1975-1978 (public copies of the National Bureau of Economic Research)
SOURCES="${CLOCK_LAWS_SOURCES:-data/raw/sources}"  # working folder with the downloaded originals
cd $SOURCES/deaths_united_states_1974/raw && mkdir -p nchs && cd nchs
for y in 1975 1976 1977 1978; do
  [ -s mort$y.csv.zip ] || curl -sS -L --max-time 900 --max-filesize 100000000 -A research-script -o mort$y.csv.zip https://data.nber.org/mortality/$y/mort$y.csv.zip
  sleep 2
done
for y in 1972 1974 1978; do curl -sS -L --max-time 60 --max-filesize 5000000 -A research-script -o desc_mort$y.txt https://data.nber.org/mortality/$y/desc_mort$y.txt; sleep 1; done
curl -sS -L --max-time 60 -A research-script https://data.nber.org/mortality/1974/docs/ -o docs1974.html
ls -la
