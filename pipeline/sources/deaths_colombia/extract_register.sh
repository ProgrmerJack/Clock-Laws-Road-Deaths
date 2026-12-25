#!/bin/bash
# columns needed from the consolidated register (1 GB of text inside the archive) -> raw/co/small.tsv ; official tables of DANE -> raw/co/conv/
SOURCES="${CLOCK_LAWS_SOURCES:-data/raw/sources}"  # working folder with the downloaded originals
cd $SOURCES/deaths_colombia/raw/co
H=$(unrar p -inul def.rar | head -1 | tr -d '\r' | tr '\t' '\n' | grep -nxE "COD_DPTO|COD_MUNIC|SIT_DEFUN|ANO|MES|HORA|MINUTOS|PMAN_MUER|MAN_MUER|CODOCUR|C_MUERTEB|C_ANT1|C_BAS1|CAUSA_666|CAU_HOMOL" | cut -d: -f1 | paste -sd,)
unrar p -inul def.rar | tr -d '\r' | LC_ALL=C cut -f$H > small.tsv
mkdir -p conv; soffice --headless --convert-to 'csv:Text - txt - csv (StarCalc):44,34,76,1,,0,false,true,false,false,false,-1' --outdir conv ext199*.xls g199*.xls >/dev/null 2>&1
