# Common paths and tools, sourced by the other scripts
#   source paths.sh
# - on another machine, edit only this file

KILN_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export KILN_ROOT

# OpenFOAM ESI v2312
KILN_OPENFOAM_BASHRC="${KILN_OPENFOAM_BASHRC:-/usr/lib/openfoam/openfoam2312/etc/bashrc}"

# ParaView 5.10 (pvbatch; headless rendering needs DISPLAY)
KILN_PVBATCH="${KILN_PVBATCH:-/opt/paraviewopenfoam510/bin/pvbatch}"
export DISPLAY="${DISPLAY:-:0}"

# environment of the geometry generator (numpy) and the R graphs (ggplot2, patchwork, here, png, jpeg)
# - created in env/kiln by setup_env.sh; reduced-order model and post-processing run with the system python3 (standard library only)
KILN_PY="${KILN_PY:-$KILN_ROOT/env/kiln/bin/python}"
KILN_RSCRIPT="${KILN_RSCRIPT:-$KILN_ROOT/env/kiln/bin/Rscript}"
export KILN_PY KILN_RSCRIPT KILN_PVBATCH KILN_OPENFOAM_BASHRC

# openpyxl environment writing the supporting tables (S1–S8 Table, xlsx); created in env/doc by setup_env.sh
KILN_DOC_PY="${KILN_DOC_PY:-$KILN_ROOT/env/doc/bin/python}"
export KILN_DOC_PY

kiln_openfoam() {
    # OpenFOAM bashrc references unset variables; must not be sourced under set -u
    source "$KILN_OPENFOAM_BASHRC" >/dev/null 2>&1 || true
    command -v blockMesh >/dev/null || { echo "OpenFOAM 환경을 읽지 못했다: $KILN_OPENFOAM_BASHRC" >&2; return 1; }
}

kiln_case() {
    # kiln_case steady|transient A_L065  -> case folder of the repository (same rule as cfd/cases.py)
    local n
    case ${2:0:1} in
        A) n=A_horizontal_unstepped ;;
        B) n=B_horizontal_stepped ;;
        C) n=C_vertical_stepped ;;
        *) echo "모르는 형식: $2" >&2; return 1 ;;
    esac
    [ "$1" = steady ] && n=${n}_steady
    echo "$KILN_ROOT/cases/$n"
}
