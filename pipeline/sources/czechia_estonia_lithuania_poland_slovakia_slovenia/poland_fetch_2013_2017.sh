#!/bin/bash
# Poland 2013-2017: fetch the archives one after the other, resuming cut transfers. A file is renamed to its final name only when its length equals the server's.
SOURCES="${CLOCK_LAWS_SOURCES:-data/raw/sources}"  # working folder with the downloaded originals
cd $SOURCES/czechia_estonia_lithuania_poland_slovakia_slovenia/raw/pl || exit 1
B=http://mocniak.pl/sewik
get(){ # url out
  [ -f "$2" ] && return
  want=$(curl -sI -A research-script --max-time 60 "$1" | tr -d '\r' | awk 'tolower($1)=="content-length:"{print $2}' | tail -1); sleep 1.5
  echo "$(date +%T) $2 wanted $want"
  for k in 1 2 3 4 5 6 7 8; do
    curl -sS -L -f -A research-script --max-time 3000 --max-filesize 600000000 -C - -o "$2.part" "$1"; rc=$?
    have=$(stat -c %s "$2.part" 2>/dev/null); echo "$(date +%T) $2 try $k rc=$rc have=$have"
    [ -n "$want" ] && [ "$have" = "$want" ] && { mv "$2.part" "$2"; break; }
    sleep 10
  done
}
[ -f tmp_2013.7z ] && [ ! -f a2013.7z.part ] && mv tmp_2013.7z a2013.7z.part
get "$B/SEWiK_2014/sewik_2014.xml.rar" a2014.rar
get "$B/SEWiK_2015/xml2015.rar" a2015.rar
get "$B/SEWiK_2016/Zrzut%20roczny%202016.zip" a2016.zip
get "$B/SEWiK_2017.zip" a2017.zip
get "$B/SEWiK_2013/SEWIK_EXP_XML_02.7z" a2013.7z
get "$B/SEWiK_2007/SEWIK_EXP_XML_02_2007_WOJ_PODKARPACKIE.xml.gz" a2007_podkarpackie.xml.gz
echo done
