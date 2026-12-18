#!/bin/bash
# Whole computation of the article (revised version) from scratch, with this repository only
#
#   bash run_all.sh               all steps (about 13 h on 20 cores; numerical checks more than half)
#   bash run_all.sh <step> …      selected steps
#
# Steps (each depends on the ones before)
#   geometry      unpack STL, rebuild with the generators, compare      mesh/make_stl.sh             ~10 s
#   mesh          CFD grids (3 forms)                                   mesh/make_mesh.sh            ~30 s
#   steady        steady calibration CFD                                cfd/run_steady.sh            ~30 min (3 at once)
#   transient     transient cold-start CFD                              cfd/run_transient.sh         ~30 min (3 at once)
#   transient-np  same computation with 4, 8, 10 subdomains             cfd/run_transient_np.sh      ~100 min
#   cfd-post      penetration of the 1,000 ℃ isotherm, maximum in 45 s  cfd/post/*.py                ~1 min
#   rom           reduced-order model: analyses, sensitivity, balance   rom/run_rom.sh               ~90 min
#   checks        numerical checks (grid, time step, operating points,  cfd/checks/*                 ~8 h
#                 temperature limiter swapped, convergence and conservation)
#   figures       figure panels and graphs                              Rscripts/make_figures.sh     ~30 min
#   supporting    S1–S8 Table, S1 Fig                                   Rscripts/make_supporting.py, S1_Fig.R
#   logs          logs archived in Results/logs                         cfd/archive_logs.sh
#   verify        comparison with the values of the article             verify.py
#   clean         removes computed outputs (not in the default steps)
#
# - Without solving the CFD again, reduced-order model onwards: bash run_all.sh geometry rom verify
#   (calibration reads the steady logs archived in Results/logs)
# - Figures redrawn with bash Rscripts/make_figures.sh geometry, rom, graphs in turn; the CFD panels of Fig 3
#   (make_figures.sh cfd) need the transient results — without them the step fails and deletes the deposited panels
HERE="$(cd "$(dirname "$0")" && pwd)"
source "$HERE/paths.sh"
cd "$HERE"
set -o pipefail
STEPS=${*:-"geometry mesh steady transient transient-np cfd-post rom checks figures supporting logs verify"}

step() {
  local name=$1; shift
  echo "################ $name  ($(date '+%H:%M:%S'))"
  mkdir -p Results/run
  if "$@" 2>&1 | tee "Results/run/$name.log"; then
    echo "  → $name 끝"
  else
    echo "  ★ $name 실패 — Results/run/$name.log"; exit 1
  fi
}

checks() {
  bash cfd/checks/run_checks.sh "${KILN_BUDGET:-16}" || return 1
  bash cfd/checks/limiter_swap.sh || return 1
  python3 cfd/checks/summarize_checks.py || return 1
  python3 cfd/checks/convergence_summary.py || return 1
}

supporting() {
  "$KILN_DOC_PY" Rscripts/make_supporting.py || return 1
  FONTCONFIG_FILE=$KILN_ROOT/Results/figures/graphs/fonts.conf "$KILN_RSCRIPT" Rscripts/S1_Fig.R
}

for s in $STEPS; do
  case $s in
    geometry)  step geometry  bash mesh/make_stl.sh ;;
    mesh)      step mesh      bash mesh/make_mesh.sh ;;
    steady)    step steady    bash cfd/run_steady.sh ;;
    transient) step transient bash cfd/run_transient.sh ;;
    transient-np) step transient-np bash cfd/run_transient_np.sh ;;
    cfd-post)  step cfd-post  bash -c '"$KILN_PVBATCH" cfd/post/flame_penetration.py && python3 cfd/post/penetration_max.py' ;;
    rom)       step rom       bash rom/run_rom.sh ;;
    checks)    step checks    checks ;;
    figures)   step figures   bash Rscripts/make_figures.sh ;;
    supporting) step supporting supporting ;;
    logs)      step logs      bash cfd/archive_logs.sh ;;
    verify)    step verify    python3 verify.py ;;
    clean)
      echo "################ clean"
      # deposited outputs (figures, tables and summaries in Results/, Results/logs) can be restored with git
      rm -rf Results/cfd/np Results/checks/{grid,courant,oppoint,limiter_swap} Results/geometry Results/run mesh/stl
      find . -path ./env -prune -o -name __pycache__ -type d -prune -exec rm -rf {} +
      for C in mesh/?_L065 ; do rm -rf "$C"/constant "$C"/log.*; done
      for C in cases/* ; do
        ( cd "$C" && for d in $(ls | grep -E '^[0-9]+(\.[0-9]+)?(e[-+]?[0-9]+)?$'); do [ "$d" = 0 ] || rm -rf "$d"; done
          rm -rf constant/polyMesh constant/triSurface processor* postProcessing log.* *.foam )
      done
      echo "  → 계산 산출물 삭제 끝" ;;
    *) echo "모르는 단계: $s"; exit 1 ;;
  esac
done
