#!/bin/bash
# Transient cold-start computations with other parallel decompositions
# - same settings as cases/{A_horizontal_unstepped,B_horizontal_stepped,C_vertical_stepped}; only the number of subdomains (decomposeParDict) differs
# - in C the 1,000 ℃ isotherm advances and retreats, so its position at a given time depends on the decomposition -> range over several runs
# - all three forms with 4, 8 and 10 subdomains; with the base run (6) cfd/post/penetration_max.py gives
#   the range of the maximum distance within 45 s for each form
#   bash cfd/run_transient_np.sh        (about 1 h 40 min; four batches, at most 20 processes at a time)
# - output: Results/cfd/np/<form>_np<N>/ (cases), Results/cfd/np/flame_penetration_np.csv
# - 10 physical cores -> at most 10 subdomains (MPI does not start 12)
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
source "$ROOT/paths.sh"
OUT="$ROOT/Results/cfd/np"
mkdir -p "$OUT"

prep() {  # prep <form> <number of subdomains>
  local SRC="$(kiln_case transient $1)" DST="$OUT/$1_np$2"
  [ -e "$DST" ] && { echo "$DST 가 이미 있다 — 지우고 다시 실행할 것"; exit 1; }
  mkdir -p "$DST"
  cp -r "$SRC/0" "$SRC/constant" "$SRC/system" "$DST/"
  rm -rf "$DST/constant/polyMesh/sets"
  sed -i "s/^numberOfSubdomains .*/numberOfSubdomains $2;/" "$DST/system/decomposeParDict"
}
batch() {  # batch "<form>:<subdomains>" ...
  local PIDS="" FAIL=0 J
  for J in "$@"; do prep "${J%%:*}" "${J##*:}"; done
  for J in "$@"; do bash "$HERE/run_case.sh" "$OUT/${J%%:*}_np${J##*:}" & PIDS="$PIDS $!"; done
  for P in $PIDS; do wait $P || FAIL=1; done
  return $FAIL
}
batch A:4 B:4 C:4 || exit 1
batch A:8 B:8 || exit 1
batch C:8 A:10 || exit 1
batch B:10 C:10 || exit 1

CASES=""
for N in 4 8 10; do for M in A B C; do CASES="$CASES${CASES:+,}${M}_np$N=$OUT/${M}_np$N"; done; done
KILN_PEN_CASES="$CASES" KILN_PEN_OUT="$OUT/flame_penetration_np.csv" \
  "$KILN_PVBATCH" "$HERE/post/flame_penetration.py"
