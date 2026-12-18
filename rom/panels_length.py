#!/usr/bin/env python3
"""
Single panels of Fig 6 (4 ware chamber lengths) and Fig 8 (4 step numbers): 4 models × 5 times = 20 images

- Rendering of `section_render.py` (real STL silhouette + reduced-order model with load), one panel per image
- Arranged and titled when the figure is assembled; inside the image only axes and temperature field

  x axis  Length (m)        0 at the front end of the kiln
  y axis  Height (m)        0 at the kiln floor
  colour  Temperature (°C)  fixed range common to all 20 panels (PALETTE)
  SEG_TEXT>0: gas temperature of each 1 m segment written in the panel (0 in the article; values in segments.csv)

- Same scale (px/m) for all panels -> length differences visible as they are
- Settings of the article: rom step of Rscripts/make_figures.sh (run_all.sh figures)
- T_FROM=47 -> 47–78 h divided into five (53.2, 59.4, 65.6, 71.8, 78.0 h)
"""
import csv
import hashlib
import math
import os
import sys

import calibrate
import efficiency
import geom
import plotlib as P
import rom
import run
import section_render as SR

OUT = (sys.argv[1] if len(sys.argv) > 1
       else os.path.join(run.ROOT, "Results", "figures", "fig4_length_panels"))
LENS = os.environ.get("MODELS", "B_L025,B_L045,B_L065,B_L085").split(",")
# file name prefix; empty -> from the ware chamber length (L25 …); variants of the same length would
# share that name, so given directly with TAGS
TAGS = [t for t in os.environ.get("TAGS", "").split(",") if t]
# heat release schedule of one model for all; default (empty): fuel back-calculated for each model to reproduce
# the measured curve -> same temperatures, differences only in fuel; set this to show diverging temperatures for the same fuel
SHARED = os.environ.get("SHARED_SCHED", "")
NT = int(os.environ.get("NT", "5"))                 # number of time divisions
# start of the divided period [h]; default 0 divides the whole firing, but up to 47 h the experiment is drying and
# preheating (below 165 ℃) and the first panels are almost uniform; T_FROM=47 divides only the heating period
T_FROM = float(os.environ.get("T_FROM", "0")) * 3600.0
TLO = float(os.environ.get("TLO", "0"))             # colour range [℃], same as Fig 3
THI = float(os.environ.get("THI", "1200"))
PPM = float(os.environ.get("PPM", "72"))            # scale [px/m]
PAD = 0.18                                          # margin around the geometry [m]
_TS = float(os.environ.get("TEXT_SIZE", "22"))
ML, MR = int(4.4 * _TS), int(1.1 * _TS)             # margins [px], proportional to the text size
MT, MB = int(1.7 * _TS), int(3.6 * _TS)
MB0 = int(0.5 * _TS)                                 # bottom margin of rows without a horizontal axis under OUTER_AXES [px]
P.TEXT_SIZE = _TS
SEG_SIZE = float(os.environ.get("SEG_TEXT", "18"))     # size of the segment temperature numbers (0 = no numbers)
AXC, TXC = (25, 25, 30), (20, 20, 25)
TICK = 5
# OUTER_AXES=1: axes on the outer panels only — vertical axis for the first model (left column), horizontal axis for the
# last time (bottom row); no margin where there is no axis (top and right margins equal for all, rows and columns align)
OUTER = os.environ.get("OUTER_AXES", "") == "1"
AX_LW = int(os.environ.get("AX_LW", "1"))          # axis line width [px]
XT_N = int(os.environ.get("XTICK_N", "7"))         # target number of ticks
ZT_N = int(os.environ.get("ZTICK_N", "5"))
if os.environ.get("TICK_LEN"):
    TICK = int(os.environ["TICK_LEN"])

SR.TLO, SR.THI = TLO, THI
SR.SOIL_D = 0.0                     # kiln interior only, same shape as the CFD sections of Fig 3
SR.BG = (255, 255, 255)


def fit_frame(models):
    """One frame enclosing the silhouettes of all four models

    - same frame and scale for all panels -> length differences visible
    - frame fitted to the longest model; the empty right part of shorter models is the result itself
    """
    global X0, X1, Z0, Z1, PW, PH
    xa = za = 1e30
    xb = zb = -1e30
    for m in models:
        prof, _, _ = SR.silhouette(m)
        xa = min(xa, min(p[0] for p in prof))
        xb = max(xb, max(p[0] for p in prof))
        za = min(za, min(p[1] for p in prof))
        zb = max(zb, max(p[2] for p in prof))
    X0, X1 = xa - PAD, xb + PAD
    Z0, Z1 = za - PAD, zb + PAD
    SR.X0, SR.X1, SR.Z0, SR.Z1 = X0, X1, Z0, Z1
    SR.PW = PW = int(round((X1 - X0) * PPM))
    SR.PH = PH = int(round((Z1 - Z0) * PPM))
    return xa, za            # world coordinates taken as tick 0 (front end and floor of the kiln)


def nice_ticks(a, b, target=7):
    step = None
    raw = (b - a) / max(target, 2)
    mag = 10.0 ** math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        if raw <= m * mag:
            step = m * mag
            break
    v, out = math.ceil(a / step) * step, []
    while v <= b + 1e-9:
        out.append(round(v, 10))
        v += step
    return out, step


def fmt(v, step):
    return ("%%.%df" % max(0, -int(math.floor(math.log10(step))))) % v


def text_halo(cv, x, y, s, sc):
    """Black text with a white outline, readable anywhere on the colour scale"""
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1),
                   (-1, -1), (1, -1), (-1, 1), (1, 1)):
        cv.text(x + dx, y + dy, s, (255, 255, 255), sc=sc)
    cv.text(x, y, s, (0, 0, 0), sc=sc)


def margins(col, row, nrow):
    """Margins (ML, MB) by panel position; axes on all panels unless OUTER"""
    if not OUTER:
        return ML, MB, True, True
    ya, xa = col == 0, row == nrow - 1
    # rows without a horizontal axis keep half a text height, so that the lower half of the vertical '0' tick label is not cut
    return (ML if ya else 0), (MB if xa else MB0), xa, ya


def draw_axes(cv, ox, oz, ml=None, x_axis=True, y_axis=True):
    """Length/Height axes in Times around the temperature field"""
    ml = ML if ml is None else ml
    ax_y, ax_x = MT + PH, ml
    if y_axis:
        cv.line(ax_x, MT, ax_x, ax_y, AXC, lw=AX_LW)
    if x_axis:
        cv.line(ax_x, ax_y, ml + PW, ax_y, AXC, lw=AX_LW)
    if x_axis:
        xt, xs = nice_ticks(X0 - ox, X1 - ox, XT_N)
        for v in xt:
            x = ml + (v + ox - X0) * PPM
            if not (ml <= x <= ml + PW):
                continue
            cv.line(x, ax_y, x, ax_y + TICK, AXC, lw=AX_LW)
            s = fmt(v, xs)
            cv.text(x - cv.text_w(s) / 2.0, ax_y + TICK + 4, s, TXC)
        lx = "Length (m)"
        cv.text(ml + PW / 2.0 - cv.text_w(lx) / 2.0, ax_y + TICK + int(1.3 * _TS), lx, TXC)
    if y_axis:
        zt, zs = nice_ticks(Z0 - oz, Z1 - oz, ZT_N)
        for v in zt:
            y = MT + (Z1 - v - oz) * PPM
            if not (MT <= y <= ax_y):
                continue
            cv.line(ax_x - TICK, y, ax_x, y, AXC, lw=AX_LW)
            s = fmt(v, zs)
            cv.text(ax_x - TICK - 4 - cv.text_w(s), y - cv.cap_h() / 2.0, s, TXC)
        cv.text(2, 3, "Height (m)", TXC)          # no rotated font, placed horizontally above the axis


def calib_sig(models):
    """Calibration values of each form used by the models (A_hot, h_conv_ref, mdot_ref) as text"""
    out = []
    for t in sorted({geom.extract(m)["type"] for m in models}):
        out.append("%s:%.6g/%.6g/%.6g" % (
            t, calibrate.A_hot_of(t), calibrate.h_conv_ref(t),
            calibrate.read_cfd("%s_L065" % t)["mdot"]))
    return ";".join(out)


def main():
    os.makedirs(OUT, exist_ok=True)
    sched = rom.load_schedule(run.SCHED)
    fit = run.load_fit()
    ts, Ts = run.load_curve()

    cache_dir = os.path.join(run.ROOT, "Results", "figures", "cache")
    os.makedirs(cache_dir, exist_ok=True)
    cache_p = os.path.join(cache_dir, "section_sched%s.csv" % os.environ.get("CACHE_TAG", ""))
    # cache not opened by model name alone: the heat release schedule depends on load and shielding ratios, calibration
    # point, split, ambient, φ (rom_phi.csv) and the steady CFD calibration -> discarded and solved again when the signature differs
    sig = "LOAD=%.3f BLOCK=%s FIT=%s SEG=%.3f TAMB=%.2f PHI=%s CAL=%s" % (
        rom.LOAD_FRAC, rom.BLOCK_FRAC, run.FIT_NODE, SR.SEG_M, run.T_AMB,
        hashlib.md5(open(run.PHI_CSV, "rb").read()).hexdigest()[:12],
        calib_sig(LENS + ([SHARED] if SHARED else [])))
    cache = {}
    if os.path.exists(cache_p):
        lines = open(cache_p).read().splitlines()
        head = lines[0] if lines else ""
        if head.startswith("# ") and head[2:].strip() == sig:
            for ln in lines[2:]:
                if not ln.strip():
                    continue
                c = ln.split(",")
                cache.setdefault(c[0], []).append(
                    dict(t0=float(c[1]), t1=float(c[2]), Q=float(c[3])))
        else:
            print("  캐시 설정이 달라 버린다")
            print("    캐시: %s" % (head[2:].strip() or "(서명 없음)"))
            print("    지금: %s" % sig)

    new_cache = [False]

    # ---- times: total firing time divided into NT, common to all models ----
    t_tot = max(r["t1"] for rows in cache.values() for r in rows) if cache else None

    ox, oz = fit_frame(LENS)
    print("  틀 x %.2f~%.2f  z %.2f~%.2f  %dx%d px" % (X0, X1, Z0, Z1, PW, PH))
    data = {}
    for m in LENS:
        print("  %s 형상..." % m, flush=True)
        codes, zones, g, prof, zone_at, depths = SR.build_codes(m)
        src = SHARED or m
        if src in cache:
            rows = cache[src]
        else:
            print("  %s 연료 역산... (몇 분)" % m, flush=True)
            _, rows, _ = efficiency.demand(src, fit, sched, ts, Ts, seg_m=SR.SEG_M)
            cache[src] = [dict(t0=r["t0"], t1=r["t1"], Q=r["Q"]) for r in rows]
            new_cache[0] = True
        tt = t_tot or max(r["t1"] for r in rows)
        want = [T_FROM + (tt - T_FROM) * k / NT for k in range(1, NT + 1)]

        k2, _ = calibrate.build(m, seg_m=SR.SEG_M, T_amb=run.T_AMB)
        snaps, wi = [], 0
        for r in rows:
            phi = next(f["phi"] for f in fit if f["t1"] == r["t1"])
            for _ in range(int(round((r["t1"] - r["t0"]) / run.DT))):
                k2.step(run.DT, r["Q"], phi)
                while wi < len(want) and k2.t >= want[wi]:
                    snaps.append((k2.t, list(k2.T),
                                  [list(k2.stacks[z].T) for z in zones]))
                    wi += 1
        while len(snaps) < NT:               # end time falling slightly short
            snaps.append((k2.t, list(k2.T),
                          [list(k2.stacks[z].T) for z in zones]))
        data[m] = (codes, zones, g, zone_at, depths, k2, snaps)
        print("     스냅 %d장 (마지막 %.1f h)" % (len(snaps), snaps[-1][0] / 3600), flush=True)

    if new_cache[0]:            # kept so that the next run skips the back-calculation
        with open(cache_p, "w") as f:
            f.write("# %s\n" % sig)
            f.write("model,t0,t1,Q_W\n")
            for mm, rr in cache.items():
                for r in rr:
                    f.write("%s,%.1f,%.1f,%.2f\n" % (mm, r["t0"], r["t1"], r["Q"]))
        print("  발열 스케줄 캐시 저장 → %s" % os.path.basename(cache_p))

    tlog = open(os.path.join(OUT, "times.txt"), "w")
    seg_rows = []        # gas temperature of each segment -> segments.csv for the line graphs
    for m in LENS:
        codes, zones, g, zone_at, depths, k, snaps = data[m]
        wk = g["ware_keys"]
        x_P1 = (g["L_fire"] + 0.30) * math.cos(math.radians(SR.geom.SLOPE_DEG))
        tag = TAGS[LENS.index(m)] if TAGS else "L%02d" % round(g["L_fire"] * 10)
        for ti, (tsec, Tn, walls) in enumerate(snaps):
            k.T = Tn
            for z, wt in zip(zones, walls):
                k.stacks[z].T = wt
            pal, node_of = SR.palette(k, zones, depths)
            img = b"".join(map(pal.__getitem__, codes))

            ml, mb, xa, ya = margins(LENS.index(m), ti, len(snaps))
            cv = P.Canvas(ml + PW + MR, MT + PH + mb, (255, 255, 255))
            for j in range(PH):
                o = ((MT + j) * cv.w + ml) * 3
                cv.buf[o:o + PW * 3] = img[j * PW * 3:(j + 1) * PW * 3]
            draw_axes(cv, ox, oz, ml, xa, ya)

            # ---- gas temperature of each ware chamber segment at that time ----
            for j, z in enumerate(wk):
                Tg = Tn[node_of[z]] - 273.15
                seg_rows.append(dict(tag=tag, model=m, t_index=ti + 1, t_h="%.2f" % (tsec / 3600.0), segment=j + 1,
                                     s_mid_m="%.3f" % ((j + 0.5) * g["seg_len"]), T_gas_C="%.1f" % Tg))
                if SEG_SIZE <= 0:
                    continue
                xc = (j + 0.5) / len(wk) * x_P1
                i = int((xc - X0) * PPM)
                if not (0 <= i < PW):
                    continue
                col = [jj for jj in range(PH) if codes[jj * PW + i] == zones.index(z) * 64]
                if not col:
                    continue
                yc = MT + 0.5 * (col[0] + col[-1])
                s = "%.0f°C" % Tg
                sc = SEG_SIZE / P.TEXT_SIZE
                text_halo(cv, ml + i - cv.text_w(s, sc) / 2.0,
                          yc - cv.cap_h(sc) / 2.0, s, sc)

            p = os.path.join(OUT, "%s_t%d.png" % (tag, ti + 1))
            cv.save(p)
            Tw = [Tn[node_of[z]] - 273.15 for z in wk]
            tlog.write("%s t%d %s %.2f h  소성실 %.0f~%.0f degC (평균 %.0f)\n"
                       % (tag, ti + 1, m, tsec / 3600.0,
                          min(Tw), max(Tw), sum(Tw) / len(Tw)))
            print("→ %s  (%.1f h)" % (os.path.basename(p), tsec / 3600.0), flush=True)
    tlog.close()
    with open(os.path.join(OUT, "segments.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(seg_rows[0]))
        w.writeheader()
        w.writerows(seg_rows)
    print("→ segments.csv (구간 %d 행)" % len(seg_rows))
    if os.environ.get("NO_CBAR") == "1":
        return

    # ---- common colour bar ----
    # size and text scaled for the assembled figure; ticks fixed at every 100
    P.TEXT_SIZE = float(os.environ.get("CBAR_TS", "46"))
    cw = int(os.environ.get("CBAR_W", "64"))
    ch = int(os.environ.get("CBAR_H", "2300"))
    step = float(os.environ.get("CBAR_STEP", "100"))
    pad = int(P.TEXT_SIZE * 1.6)
    cb = P.Canvas(cw + int(P.TEXT_SIZE * 7), ch + pad * 2, (255, 255, 255))
    for j in range(ch):
        cb.fill(14, pad + j, 14 + cw, pad + j, SR.CMAP(1.0 - j / (ch - 1.0)))
    cb.line(14, pad, 14, pad + ch, AXC, lw=AX_LW)
    cb.line(14 + cw, pad, 14 + cw, pad + ch, AXC, lw=AX_LW)
    cb.line(14, pad, 14 + cw, pad, AXC, lw=AX_LW)
    cb.line(14, pad + ch, 14 + cw, pad + ch, AXC, lw=AX_LW)
    v = step * round(TLO / step)
    while v <= THI + 1e-9:
        if v >= TLO - 1e-9:
            y = pad + ch * (1.0 - (v - TLO) / (THI - TLO))
            cb.line(14 + cw, y, 14 + cw + TICK * 2, y, AXC, lw=AX_LW)
            cb.text(14 + cw + TICK * 2 + 8, y - cb.cap_h() / 2.0, "%.0f" % v, TXC)
        v += step
    cb.text(8, 2, "Temperature (°C)", TXC)
    cb_p = os.environ.get("CBAR_OUT") or os.path.join(OUT, "colorbar.png")
    cb.save(cb_p)
    print("→ %s" % cb_p)


if __name__ == "__main__":
    main()
