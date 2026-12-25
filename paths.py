"""Folders used by every script. The data can lie elsewhere: set the environment variable CLOCK_LAWS_DATA."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("CLOCK_LAWS_DATA", ROOT / "data"))
RAW = DATA / "raw"  # files as published by the agencies, never changed
DERIVED = DATA / "derived"  # tables made by pipeline/01, 02 and 07
TYPED = ROOT / "data" / "typed"  # small tables copied from printed or scattered sources, in the repository
RESULTS = Path(os.environ.get("CLOCK_LAWS_RESULTS", ROOT / "results"))
FIGURES = ROOT / "figures" / "output"

for folder in (DERIVED, RESULTS, FIGURES):
    folder.mkdir(parents=True, exist_ok=True)
if str(ROOT / "lib") not in sys.path:
    sys.path.insert(0, str(ROOT / "lib"))
