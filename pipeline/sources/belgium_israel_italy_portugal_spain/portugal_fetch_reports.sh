#!/bin/bash
# Portugal: every report listed on observatorioansr.pt/relatorios (districts 2004-2019, national 1999-2019)
SOURCES="${CLOCK_LAWS_SOURCES:-data/raw/sources}"  # working folder with the downloaded originals
HERE="$(cd "$(dirname "$0")" && pwd)"
cd $SOURCES/belgium_israel_italy_portugal_spain/raw
grep -oE 'https?://[^"]*\.(pdf|zip)' pt/rel.html | sort -u | grep -E "/2025/08/" | grep -vE "Alcool|alcool|FICHA|Impacto|toxico|VELOCI|06-depre|202[0-9]\.(pdf|xlsx)$|Pontos" | while read u; do
 f=pt/pdf/$(basename "$u"); [ -s "$f" ] && continue; M=60000000 "$HERE/download.sh" "$u" "$f"; done
