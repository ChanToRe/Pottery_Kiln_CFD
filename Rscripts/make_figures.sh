#!/bin/bash
# Panels of the figures of the article, then the assembled Fig 1–10 (Rscripts/assemble_figures.R)
#   Fig 2, 4, 7    3D geometry                  <- mesh/stl                   (ParaView)
#   Fig 3          CFD temperature fields       <- cases/<form>               (ParaView + axes)
#   Fig 6, 8       reduced-order model sections <- rom (rom_phi.csv)          (pure Python)
#   Fig 9, 10      graphs                       <- Results/rom, Results/cfd   (R)
#   Fig 1          longitudinal section         <- mesh/kiln_geometry.py      (R, graphs step)
#   Fig 5          ware chamber lengths         <- Data/yun2024_table2_kilns.csv (R, graphs step)
# - panel folders named after the numbering of the original submission (README)
#
#   bash Rscripts/make_figures.sh [geometry|cfd|rom|graphs]   (all without argument)
HERE="$(cd "$(dirname "$0")" && pwd)"
source "$HERE/../paths.sh"
cd "$KILN_ROOT"
OUT=Results/figures
mkdir -p $OUT/graphs
WHAT=${1:-all}
FAIL=0

pv() {  # X connection occasionally drops and kills the render; up to three retries
  for try in 1 2 3; do "$KILN_PVBATCH" "$@" && return 0; echo "  (pvbatch 재시도 $try)"; sleep 3; done
  return 1
}

if [ $WHAT = all ] || [ $WHAT = geometry ]; then
  echo "=== Fig 1·3·5 형상 낱장"
  # camera reference (ANCHOR), scale and size differ by figure (settings reproducing the deposited panels byte for byte)
  : > $OUT/log_geometry.txt
  ONLY=forms  ANCHOR=kiln_A_L065 SCALE=0.37 VIEW=1600,1120 pv mesh/render_geometry_panels.py >> $OUT/log_geometry.txt 2>&1 || { echo "  ★ Fig 1 실패"; FAIL=1; }
  ONLY=length ANCHOR=kiln_B_L085 SCALE=0.40 VIEW=1250,1120 pv mesh/render_geometry_panels.py >> $OUT/log_geometry.txt 2>&1 || { echo "  ★ Fig 3 실패"; FAIL=1; }
  ONLY=steps  ANCHOR=kiln_B_L065 SCALE=0.37 VIEW=1600,1120 pv mesh/render_geometry_panels.py >> $OUT/log_geometry.txt 2>&1 || { echo "  ★ Fig 5 실패"; FAIL=1; }
fi

# panel settings of the article
#   text:          about 8.5 pt at 7.5 in width; panel image width = one column (Fig 3 about 2.0 in,
#                  Fig 6 and 8 about 1.5 in) -> TEXT_SIZE = 8.5/72 × (panel width px / column width in)
#   axes:          outer panels only (OUTER_AXES=1 — vertical axis in the left column, horizontal axis in the bottom row); axis line 3 px
#   colour scale:  one for Fig 3, 6, 8 — ParaView Jet 0–1,200 ℃ (Results/figures/colorbar_0-1200C.png)
#   segment values: not written in the panels of Fig 6 and 8; segments.csv -> line graphs (Rscripts/Fig_Segments.R)
if [ $WHAT = all ] || [ $WHAT = cfd ]; then
  echo "=== Fig 2 CFD 온도장 낱장 (9·17·26·34·43 s, 1,000 ℃ 등온선)"
  rm -rf $OUT/fig2_cfd_panels
  TIMES=9,17,26,34,43 ISO=1000 ISO_HALO=6 NO_CBAR=1 \
    pv cfd/post/render_panels.py $OUT/fig2_cfd_panels > $OUT/log_fig2.txt 2>&1 || { echo "  ★ 실패"; FAIL=1; }
  OUTER_AXES=1 COLS=A,B,C TEXT_SIZE=52 AX_LW=3 TICK_LEN=16 XTICK_N=6 ZTICK_N=3 \
    python3 cfd/post/panel_axes.py $OUT/fig2_cfd_panels >> $OUT/log_fig2.txt 2>&1 || { echo "  ★ 축 실패"; FAIL=1; }
fi

if [ $WHAT = all ] || [ $WHAT = rom ]; then
  echo "=== Fig 4 소성실 길이 낱장 (47–78 h 5등분) + 공통 색표"
  ( cd rom && PALETTE=jet OUTER_AXES=1 TEXT_SIZE=71 AX_LW=3 TICK_LEN=18 XTICK_N=4 ZTICK_N=3 SEG_TEXT=0 T_FROM=47 \
      CBAR_OUT=../$OUT/colorbar_0-1200C.png CBAR_TS=64 CBAR_W=80 CBAR_H=2000 \
      python3 panels_length.py ../$OUT/fig4_length_panels ) > $OUT/log_fig4.txt 2>&1 || { echo "  ★ 실패"; FAIL=1; }
  echo "=== Fig 6 소성실 계단 낱장"
  ( cd rom && PALETTE=jet OUTER_AXES=1 TEXT_SIZE=59 AX_LW=3 TICK_LEN=16 XTICK_N=4 ZTICK_N=3 SEG_TEXT=0 NO_CBAR=1 \
      CACHE_TAG=_step T_FROM=47 MODELS=B_L065,B_L065_S6,B_L065_S12,B_L065_S20 TAGS=S00,S06,S12,S20 \
      python3 panels_length.py ../$OUT/fig6_steps_panels ) > $OUT/log_fig6.txt 2>&1 || { echo "  ★ 실패"; FAIL=1; }
fi

if [ $WHAT = all ] || [ $WHAT = graphs ]; then
  echo "=== Fig 7·8 그래프 (자료: Data/Kiln_*.csv ← Rscripts/make_graph_data.py)"
  python3 Rscripts/make_graph_data.py || FAIL=1
  # R finds fonts by name ("Times New Roman") through fontconfig
  # - config file pointing first to fonts/times.ttf of this folder (otherwise another typeface is substituted silently; checked below)
  cat > $OUT/graphs/fonts.conf <<EOF_FC
<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">
<fontconfig>
  <dir>$KILN_ROOT/fonts</dir>
  <cachedir prefix="xdg">fontconfig</cachedir>
  <include ignore_missing="yes">$KILN_ROOT/env/kiln/etc/fonts/fonts.conf</include>
</fontconfig>
EOF_FC
  export FONTCONFIG_FILE=$KILN_ROOT/$OUT/graphs/fonts.conf
  # - a match by name would pass with another version of Times New Roman (e.g. a newer one installed on the system)
  #   -> checked that the matched font file is fonts/times.ttf of this folder
  # - Times New Roman is commercial and not included; fonts/times.ttf used when placed there,
  #   otherwise another typeface chosen by fontconfig (same numbers, different font)
  FCM="$(dirname "$KILN_RSCRIPT")/fc-match"
  if [ ! -f "$KILN_ROOT/fonts/times.ttf" ]; then
    echo "  (주의) fonts/times.ttf 가 없어 R 그래프의 글꼴이 Times New Roman 이 아니다 — README 'Fonts' 참고"
  elif [ -x "$FCM" ]; then
    got=$("$FCM" -f '%{file}' "Times New Roman")
    [ "$(readlink -f "$got")" = "$(readlink -f "$KILN_ROOT/fonts/times.ttf")" ] ||
      { echo "  ★ R 글꼴: fonts/times.ttf 대신 '$got' 이 잡힌다"; FAIL=1; }
  else
    echo "  ★ fc-match 가 없어 R 글꼴을 확인하지 못했다: $FCM"; FAIL=1
  fi
  for f in Fig_Form Fig_Length Fig_Segments; do
    "$KILN_RSCRIPT" Rscripts/$f.R > $OUT/graphs/log_$f.txt 2>&1 && echo "  $f 완료" || { echo "  ★ $f 실패"; FAIL=1; }
  done
  echo "=== 종단면 개념도 (2-3a, E-25·R-02) — 형식 B 중심면 + 연소부 A·B·C 확대"
  python3 mesh/section_data.py > $OUT/section_data.txt 2>&1 || { echo "  ★ 단면 자료 실패"; FAIL=1; }
  "$KILN_RSCRIPT" Rscripts/Fig_Section.R > $OUT/graphs/log_Fig_Section.txt 2>&1 && echo "  Fig_Section 완료" || { echo "  ★ Fig_Section 실패"; FAIL=1; }
  echo "=== 중부지역 백제 한성기 토기 가마 소성실 길이 (원고 Fig 5) ← Data/yun2024_table2_kilns.csv"
  "$KILN_RSCRIPT" Rscripts/Fig_KilnLength.R > $OUT/graphs/log_Fig_KilnLength.txt 2>&1 && echo "  Fig_KilnLength 완료" || { echo "  ★ Fig_KilnLength 실패"; FAIL=1; }
  echo "=== 원고 그림 합본 Fig 1–10 → $OUT/assembled (앞 단계의 낱장을 씀)"
  "$KILN_RSCRIPT" Rscripts/assemble_figures.R > $OUT/log_assemble.txt 2>&1 && echo "  합본 완료" || { echo "  ★ 합본 실패"; FAIL=1; }
fi
exit $FAIL
