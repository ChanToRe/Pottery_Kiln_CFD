#!/bin/bash
# Solve one case from scratch (all but 0 removed -> topoSet -> decomposition -> parallel solution -> reconstruction)
#   bash cfd/run_case.sh <case_dir>
# - solver: application in system/controlDict; number of subdomains: decomposeParDict
HERE="$(cd "$(dirname "$0")" && pwd)"
source "$HERE/../paths.sh"
kiln_openfoam || exit 1
C="$(cd "$1" && pwd)" || exit 1
[ -d "$C/constant/polyMesh" ] || { echo "$C: 격자 없음 — mesh/make_mesh.sh 먼저"; exit 1; }
APP=$(grep -oP '^application\s+\K\w+' "$C/system/controlDict")
NP=$(grep -oP 'numberOfSubdomains\s+\K[0-9]+' "$C/system/decomposeParDict")
cd "$C"
for d in $(ls | grep -E '^[0-9]+(\.[0-9]+)?(e[-+]?[0-9]+)?$'); do [ "$d" = "0" ] || rm -rf "$d"; done
rm -rf processor* postProcessing log.*
touch "$(basename "$C").foam"
# input fingerprint — checked by rom/calibrate.py against the current dictionaries before reading the log
# (prevents calibration from a log that does not match edited dictionaries)
INPUTS="$(md5sum 0/* constant/g constant/thermophysicalProperties constant/turbulenceProperties \
          system/* constant/polyMesh/{points,faces,owner,neighbour,boundary})" || exit 1
topoSet > log.topoSet 2>&1 \
  && decomposePar -force > log.decompose 2>&1 \
  && mpirun -np $NP $APP -parallel > log.solver 2>&1 \
  && reconstructPar > log.reconstruct 2>&1
RC=$?
[ $RC = 0 ] && echo "$INPUTS" > log.inputs.md5
rm -rf processor*
LAST=$(ls | grep -E '^[0-9]+(\.[0-9]+)?$' | sort -g | tail -1)
[ $RC = 0 ] && echo "$(basename $(dirname "$C"))/$(basename "$C")  $APP ×$NP  완료 (마지막 시각 $LAST)" \
            || echo "$(basename $(dirname "$C"))/$(basename "$C")  ★ 실패 rc=$RC (로그 $C/log.*)"
exit $RC
