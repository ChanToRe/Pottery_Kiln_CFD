#!/usr/bin/env python3
"""
Rendering library of the panels of Fig 6 and Fig 8 — segment temperatures of the **reduced-order model with load**
painted on the **real kiln geometry** (silhouette of the STL centre plane); used by panels_length.py

- frame (X0, X1, Z0, Z1, PW, PH) and colour range (TLO, THI) overridden by panels_length.py
"""
import math
import os

import calibrate
import geom
import rom
import run
import colormaps as S

# colour scale: default rainbow; PALETTE=inferno or jet (jet in the article, same colours as Fig 3)
CMAP = {"inferno": S.inferno, "jet": S.jet}.get(os.environ.get("PALETTE", ""), S.rainbow)
# colour range [℃] (overridden by panels_length.py with TLO, THI)
TLO = float(os.environ.get("TLO", "900"))
THI = float(os.environ.get("THI", "1200"))

SEG_M = 1.0                       # axial split of the ware chamber [m]
PW, PH = 748, 262                 # panel size [px] (overridden by panels_length.py)
# depth of wall and ground shown [m]; 0 = kiln interior only (same shape as the CFD sections of Fig 3);
# panels_length.py uses 0
SOIL_D = float(os.environ.get("SOIL_D", "0"))
X0, X1 = -3.4, 12.0               # range of real coordinates [m] (overridden by panels_length.py)
Z0, Z1 = (-1.45, 4.95) if SOIL_D > 0 else (-0.75, 4.35)


def silhouette(model, nb=260, win=0.10):
    """Floor and roof silhouettes and segment boundaries from the STL centre plane"""
    tris = geom.read_stl(os.path.join(geom.STL_DIR, "kiln_%s.stl" % model))["walls"]
    g = geom.extract(model, seg_m=SEG_M)
    xs = [v[0] for t in tris for v in t]
    xa, xb = min(xs), max(xs)
    # overlapping bins; narrower bins leave some with floor vertices only, collapsing the section (vertical stripes)
    prof = []
    for i in range(nb):
        c = xa + (xb - xa) * (i + 0.5) / nb
        zz = [v[2] for t in tris for v in t
              if abs(v[0] - c) < win and abs(v[1]) < 0.30]
        if len(zz) >= 2:
            prof.append((c, min(zz), max(zz)))
    x_P1 = (g["L_fire"] + 0.30) * math.cos(math.radians(geom.SLOPE_DEG))
    wk = g["ware_keys"]

    def zone_at(x):
        if x < -geom.L_COMB:
            return "stoke"
        if x < 0.0:
            return "comb"
        if x < x_P1:
            j = min(int(x / x_P1 * len(wk)), len(wk) - 1)
            return wk[j]
        return "flue"
    return prof, zone_at, g


def build_codes(model):
    """(segment, gas/solid, depth index) of every pixel fixed beforehand

    - geometry does not change between frames -> computed once
    - solid depth by stamping discs along densely sampled boundaries (distance transform);
      scanning all boundaries for every pixel would be too slow
    """
    prof, zone_at, g = silhouette(model)
    zones = ["stoke", "comb"] + g["ware_keys"] + ["flue"]
    k, _ = calibrate.build(model, seg_m=SEG_M, T_amb=run.T_AMB)
    depth_of = {}
    for z in zones:
        st = k.stacks[z]
        d, acc = [], 0.0
        for i in range(st.n):
            acc += st.dx[i] / 2 if i == 0 else (st.dx[i - 1] + st.dx[i]) / 2
            d.append(acc)
        depth_of[z] = d

    sx = PW / (X1 - X0)
    sz = PH / (Z1 - Z0)
    OUT = len(zones) * 64
    codes = [OUT] * (PW * PH)

    # 1) gas space
    inside = [[False] * PH for _ in range(PW)]
    px = [p[0] for p in prof]
    for i in range(PW):
        x = X0 + (i + 0.5) / sx
        # nearest segment would leave vertical stripes where sampling is coarser than a pixel -> floor and roof interpolated linearly
        if x < px[0] or x > px[-1]:
            continue
        j2 = 0
        while j2 < len(px) - 1 and px[j2 + 1] < x:
            j2 += 1
        a, b = prof[j2], prof[min(j2 + 1, len(prof) - 1)]
        f = 0.0 if b[0] == a[0] else (x - a[0]) / (b[0] - a[0])
        zf = a[1] + f * (b[1] - a[1])
        zc = a[2] + f * (b[2] - a[2])
        zi = zones.index(zone_at(x))
        for j in range(PH):
            z = Z1 - (j + 0.5) / sz
            if zf <= z <= zc:
                codes[j * PW + i] = zi * 64
                inside[i][j] = True

    # 2) solid — discs stamped from the boundary (distance transform); skipped when SOIL_D=0
    if SOIL_D <= 0:
        return codes, zones, g, prof, zone_at, depth_of
    dist = [1e9] * (PW * PH)
    zidx = [0] * (PW * PH)
    rad_px = int(SOIL_D * sx) + 2
    for (x, zf, zc) in prof:
        zi = zones.index(zone_at(x))
        for zb in (zf, zc):
            ci = int((x - X0) * sx)
            cj = int((Z1 - zb) * sz)
            for dj in range(-rad_px, rad_px + 1):
                jj = cj + dj
                if not (0 <= jj < PH):
                    continue
                for di in range(-rad_px, rad_px + 1):
                    ii = ci + di
                    if not (0 <= ii < PW) or inside[ii][jj]:
                        continue
                    d = math.hypot(di / sx, dj / sz)
                    o = jj * PW + ii
                    if d < dist[o]:
                        dist[o] = d
                        zidx[o] = zi
    for o in range(PW * PH):
        if codes[o] != OUT or dist[o] > SOIL_D:
            continue
        z = zones[zidx[o]]
        dd = depth_of[z]
        if dist[o] > dd[-1]:
            continue
        di = 0
        while di < len(dd) - 1 and dd[di] < dist[o]:
            di += 1
        codes[o] = zidx[o] * 64 + 1 + min(di, 61)
    return codes, zones, g, prof, zone_at, depth_of


BG = (252, 252, 253)


def palette(k, zones, depth_of=None):
    """Colour of each segment; solids **fade into the background with depth**

    - 1 m of ground painted as it is would reach the ground temperature (15 ℃) at the outside, the dark end of the scale,
      leaving a black mass around the kiln; only the heat wave near the wall matters -> mixed with the background by depth ratio
    """
    pal = [bytes(BG)] * (len(zones) * 64 + 1)
    names = [nm for nm, _ in rom.build_nodes(k.geo)]
    node_of = {}
    for z in zones:
        node_of[z] = (0 if z in ("stoke", "comb")
                      else len(k.T) - 1 if z == "flue" else names.index(z))
    for zi, z in enumerate(zones):
        Tg = k.T[node_of[z]] - 273.15
        pal[zi * 64] = bytes(CMAP((Tg - TLO) / (THI - TLO)))
        st = k.stacks[z]
        dd = depth_of[z] if depth_of else None
        for di in range(min(st.n, 62)):
            c = CMAP((st.T[di] - 273.15 - TLO) / (THI - TLO))
            if dd is not None and SOIL_D > 0:
                w = min(1.0, max(0.0, dd[di] / SOIL_D)) ** 0.7   # background mixing ratio
                c = tuple(int(c[q] + (BG[q] - c[q]) * w) for q in range(3))
            pal[zi * 64 + 1 + di] = bytes(c)
    return pal, node_of
