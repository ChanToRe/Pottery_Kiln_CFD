#!/bin/bash
# Steady calibration computations (buoyantSimpleFoam, 150 kW, firemouth fully open, ambient 19.3 ℃)
# - source of A_hot and h_conv_ref of the reduced-order model (rom/calibrate.py reads log.solver)
# - three forms at once (4 cores each); published run: about 13 min per form
#   bash cfd/run_steady.sh [A_L065 B_L065 C_L065]
HERE="$(cd "$(dirname "$0")" && pwd)"
source "$HERE/../paths.sh"
MODELS=${*:-"A_L065 B_L065 C_L065"}
PIDS=""
for M in $MODELS; do
  bash "$HERE/run_case.sh" "$(kiln_case steady $M)" & PIDS="$PIDS $!"
done
FAIL=0
for P in $PIDS; do wait $P || FAIL=1; done
exit $FAIL
