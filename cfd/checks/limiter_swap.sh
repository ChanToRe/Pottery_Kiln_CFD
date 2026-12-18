#!/bin/bash
# Check: effect of the temperature limiter (limitTemperature 2,600 K) of the steady calibration on the calibration values and the fuel
# - A_L065 has the limiter (cells clipped at the limit remain); B_L065 has none (local temperature above 2,600 K)
# - the two forms swapped and continued from the present solution:
#     A_nolim : limitT removed from A_L065            (as B)
#     B_lim   : limitT of C_L065 added to B_L065     (as A)
# - then calibration -> φ back-calculation -> fuel of each form for three cases (base, A_nolim, B_lim)
# - calibration mean in all three cases as in rom/calibrate.py: last 2,000 iterations (cut by the iteration number of the log)
# - cases/*_steady and rom/ not touched; output: Results/checks/limiter_swap/
#
#   bash cfd/checks/limiter_swap.sh          (2 CFD runs in parallel, about 15 min + 3 reduced-order runs in parallel, about 25 min)
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
source "$ROOT/paths.sh"
kiln_openfoam || exit 1
OUT="$ROOT/Results/checks/limiter_swap"
EXTRA=6000                      # iterations to continue
mkdir -p "$OUT"

prep() {  # prep <source case> <new name>
  local SRC="$(kiln_case steady $1)" DST="$OUT/$2"
  local LAST
  LAST=$(ls "$SRC" | grep -E '^[0-9]+$' | sort -g | tail -1)
  [ -n "$LAST" ] || { echo "$SRC: 시간 디렉터리 없음 — cfd/run_steady.sh 먼저"; exit 1; }
  [ -e "$DST" ] && { echo "$DST 가 이미 있다 — 지우고 다시 실행할 것"; exit 1; }
  mkdir -p "$DST"
  cp -r "$SRC/0" "$SRC/constant" "$SRC/system" "$SRC/$LAST" "$DST/"
  touch "$DST/$2.foam"
  sed -i "s/^endTime .*/endTime         $((LAST + EXTRA));/" "$DST/system/controlDict"
}
prep A_L065 A_nolim
prep B_L065 B_lim
python3 - "$OUT" "$(kiln_case steady C_L065)/system/fvOptions" <<'EOF'
import sys
out, cfv = sys.argv[1], sys.argv[2]
a = out + "/A_nolim/system/fvOptions"; t = open(a).read()
i = t.index("limitT\n{"); open(a, "w").write(t[:i] + t[t.index("}\n", i) + 2:])
c = open(cfv).read(); j = c.index("limitT\n{")
open(out + "/B_lim/system/fvOptions", "a").write("\n" + c[j:c.index("}\n", j) + 2])
EOF

solve() {
  cd "$OUT/$1"
  decomposePar -force > log.decompose 2>&1 \
    && mpirun -np 4 buoyantSimpleFoam -parallel > log.solver 2>&1 \
    && reconstructPar -latestTime > log.reconstruct 2>&1
  local RC=$?
  rm -rf processor*
  # for the input fingerprint check of rom/calibrate.py (same list as cfd/run_case.sh)
  md5sum 0/* constant/g constant/thermophysicalProperties constant/turbulenceProperties \
         system/* constant/polyMesh/{points,faces,owner,neighbour,boundary} > log.inputs.md5
  echo "$1 rc=$RC"; return $RC
}
solve A_nolim & P1=$!
solve B_lim & P2=$!
wait $P1 && wait $P2

romtree() {  # romtree <name> <case A> <case B>
  local T="$OUT/rom_$1"
  mkdir -p "$T/Results/rom" "$T/steady"
  cp -r "$ROOT/rom" "$T/"; rm -rf "$T/rom/__pycache__"
  for l in mesh Data cfd paths.sh; do ln -sfn "$ROOT/$l" "$T/$l"; done
  ln -sfn "$2" "$T/steady/A_L065"; ln -sfn "$3" "$T/steady/B_L065"
  ln -sfn "$(kiln_case steady C_L065)" "$T/steady/C_L065"
}
romtree base    "$(kiln_case steady A_L065)" "$(kiln_case steady B_L065)"
romtree A_nolim "$OUT/A_nolim"            "$(kiln_case steady B_L065)"
romtree B_lim   "$(kiln_case steady A_L065)" "$OUT/B_lim"

chain() {
  local T="$OUT/rom_$1"; cd "$T/rom"
  export KILN_STEADY_DIR="$T/steady"
  python3 calibrate.py > "$T/Results/rom/calibration.txt" 2>&1 \
    && python3 run.py > "$T/Results/rom/run.log" 2>&1 \
    && python3 efficiency.py > "$T/Results/rom/log_efficiency.txt" 2>&1
  local RC=$?; echo "rom_$1 rc=$RC"; return $RC
}
chain base & Q1=$!
chain A_nolim & Q2=$!
chain B_lim & Q3=$!
wait $Q1 && wait $Q2 && wait $Q3

python3 "$HERE/limiter_summary.py" "$OUT" | tee "$OUT/요약.txt"
