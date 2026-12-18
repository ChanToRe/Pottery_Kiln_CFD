#!/bin/bash
# Python and R environments under env/ (micromamba, conda-forge); OpenFOAM and ParaView installed separately (README)
#   env/kiln  python 3.11 + numpy                     -> mesh/generate_rev4.py
#             R 4.3.3 + ggplot2 patchwork here png jpeg -> Rscripts/*.R          (about 1.5 GB)
#   env/doc   python 3.11 + openpyxl 3.1.5            -> Rscripts/make_supporting.py (S1–S8 Table)
#
#   bash setup_env.sh            env/kiln from the lock file (kiln-explicit.txt), all dependencies at the same versions
#   bash setup_env.sh --solve    main packages pinned, the rest chosen by conda
#
# - lock file by default (linux-64): byte-identical R graphs need the same cairo, freetype, fontconfig, libtiff and pango
# - reduced-order model and CFD post-processing run with the system python3 (standard library only)
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
MM="${MICROMAMBA:-$(command -v micromamba || echo "$HOME/.local/bin/micromamba")}"
mkdir -p "$HERE/env"
if [ "$1" != "--solve" ] && [ -f "$HERE/kiln-explicit.txt" ]; then
  "$MM" create -y -p "$HERE/env/kiln" -f "$HERE/kiln-explicit.txt"
else
  "$MM" create -y -p "$HERE/env/kiln" -c conda-forge \
      python=3.11 numpy=2.4.6 \
      r-base=4.3.3 r-ggplot2=3.5.2 r-here=1.0.1 r-patchwork=1.3.2 r-png=0.1_8 r-jpeg=0.1_11
fi
"$MM" create -y -p "$HERE/env/doc" -c conda-forge python=3.11 openpyxl=3.1.5
"$HERE/env/kiln/bin/python" -c "import numpy; print('numpy', numpy.__version__)"
"$HERE/env/kiln/bin/Rscript" -e 'cat("ggplot2", as.character(packageVersion("ggplot2")), "\n")'
"$HERE/env/doc/bin/python" -c "import openpyxl; print('openpyxl', openpyxl.__version__)"
