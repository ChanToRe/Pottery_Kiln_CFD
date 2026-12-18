#!/bin/bash
# Logs of all computations compressed with xz into Results/logs/ (the deposited record)
#   bash cfd/archive_logs.sh
# - Sources: grids (mesh/<M>/log.*), base cases (cases/*/log.*), parallel decompositions (Results/cfd/np/*/log.*),
#   numerical checks (Results/checks/**/log.*)
# - Paths follow the original location (archived() in cfd/cases.py):
#   cases/A_horizontal_unstepped/log.solver      -> Results/logs/cases/A_horizontal_unstepped/log.solver.xz
#   Results/checks/grid/steady/A_L065/log.solver -> Results/logs/checks/grid/steady/A_L065/log.solver.xz
HERE="$(cd "$(dirname "$0")" && pwd)"
source "$HERE/../paths.sh"
cd "$KILN_ROOT"
N=0
while IFS= read -r -d '' f; do
  rel=${f#./}; rel=${rel#Results/}
  dst="Results/logs/$rel.xz"
  mkdir -p "$(dirname "$dst")"
  xz -T0 -9 -c "$f" > "$dst"
  N=$((N + 1))
done < <(find ./mesh ./cases ./Results/cfd ./Results/checks -path ./Results/logs -prune -o \
              -type f -name 'log.*' -print0 2>/dev/null)
echo "로그 $N 개 → Results/logs ($(du -sh Results/logs | cut -f1))"
