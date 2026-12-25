#!/usr/bin/env bash
# From the raw files to the figures. Run 00_fetch_inputs.py first. FROM=03 ./run_pipeline.sh starts at a later step.
set -euo pipefail
cd "$(dirname "$0")"
PY=${PYTHON:-python}
FROM=${FROM:-01}
export OMP_NUM_THREADS=${OMP_NUM_THREADS:-2} OPENBLAS_NUM_THREADS=${OPENBLAS_NUM_THREADS:-2}  # many processes, few threads each

step() { [[ "$1" < "$FROM" ]] || { echo "== $2"; $PY "$2"; }; }

step 01 pipeline/01_read_records.py
step 02 pipeline/02_fatal_crashes.py
step 03 pipeline/03_two_hours.py
step 04 pipeline/04_when_and_whom.py
step 04b pipeline/04b_dark.py
step 05 pipeline/05_other_hours.py
step 06 pipeline/06_total_number.py
step 06b pipeline/06b_season_model.py   # needs the dates of 06
step 07 pipeline/07_registers.py
step 07b pipeline/07b_winters.py
step 08 pipeline/08_other_laws.py       # needs the results of 06
step 09 pipeline/09_mexico_brazil.py
step 10 pipeline/10_legal_time.py
step 11 pipeline/11_sleepiness.py
step 12 pipeline/12_traffic.py
step 13 pipeline/13_numbers.py
step 14 figures/scripts/main_figures.py
step 15 figures/scripts/extended_data.py
