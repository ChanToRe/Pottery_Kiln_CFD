#!/bin/bash
# Transient computations from a cold kiln (buoyantPimpleFoam, 163.3 kW, 0.10 kg/s, 19.3 ℃, 45 s)
# - source of the penetration of the 1,000 ℃ isotherm (Fig 3, Fig 9b)
# - three forms at once (6 cores each); published run: A about 13 min, B and C about 6 min
#   bash cfd/run_transient.sh [A_L065 B_L065 C_L065]
HERE="$(cd "$(dirname "$0")" && pwd)"
source "$HERE/../paths.sh"
MODELS=${*:-"A_L065 B_L065 C_L065"}
PIDS=""
for M in $MODELS; do
  bash "$HERE/run_case.sh" "$(kiln_case transient $M)" & PIDS="$PIDS $!"
done
FAIL=0
for P in $PIDS; do wait $P || FAIL=1; done
exit $FAIL
