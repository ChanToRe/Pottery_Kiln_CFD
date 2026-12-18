#!/usr/bin/env python3
"""
Axes (Length/Height) in Times added to the temperature panels written by ParaView

- ParaView's AxesGrid does not render on a zero-thickness slice -> axes drawn here
- Parallel projection mapping from `mapping.txt` (written by `render_panels.py`) -> ticks match the field exactly

    TEXT_SIZE=38 python3 cfd/post/panel_axes.py <panel_dir>   (Fig 3)

- For each `<panel_dir>/raw/*.png` (no axes) -> `<panel_dir>/<same name>.png` (with axes)
- Axes and ticks only; titles, form names and times added when the figure is assembled
"""
import glob
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "rom"))
import plotlib as P                                            # noqa: E402
import pngio                                                   # noqa: E402

# margins proportional to the text size (larger text alone would cut the axis labels)
_TS = float(os.environ.get("TEXT_SIZE", "22"))
ML, MR = int(4.4 * _TS), int(1.1 * _TS)   # Height axis on the left, right margin
MT, MB = int(1.7 * _TS), int(3.6 * _TS)   # Height title on top, Length axis below
AXC = (25, 25, 30)
TXC = (20, 20, 25)
TICK = int(os.environ.get("TICK_LEN", "5"))
P.TEXT_SIZE = _TS
# OUTER_AXES=1: axes on the outer panels only; panel name <column>_t<row>.png, column order COLS
# (default A,B,C — vertical axis on the first column only), row = t number (largest = bottom row, horizontal axis only there)
OUTER = os.environ.get("OUTER_AXES", "") == "1"
COLS = os.environ.get("COLS", "A,B,C").split(",")
AX_LW = int(os.environ.get("AX_LW", "1"))
XT_N = int(os.environ.get("XTICK_N", "7"))
ZT_N = int(os.environ.get("ZTICK_N", "5"))


def nice_ticks(a, b, target=7):
    """Tick spacing from the 1-2-5 series"""
    span = b - a
    raw = span / max(target, 2)
    mag = 10.0 ** math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        if raw <= m * mag:
            step = m * mag
            break
    t0 = math.ceil(a / step) * step
    out = []
    v = t0
    while v <= b + 1e-9:
        out.append(round(v, 10))
        v += step
    return out, step


def fmt(v, step):
    dec = max(0, -int(math.floor(math.log10(step))))
    return ("%%.%df" % dec) % (v + 0.0)


def load_mapping(d):
    mp = {}
    for ln in open(os.path.join(d, "mapping.txt")):
        if ln.startswith("#") or not ln.strip():
            continue
        p = ln.split()
        mp[p[0]] = [float(x) for x in p[1:]] if len(p) > 2 else float(p[1])
    return mp


def compose(src, dst, mp, x_axis=True, y_axis=True):
    ml = ML if y_axis else 0
    mb = MB if x_axis else 0
    w, h, buf = pngio.read_png(src)
    W, H = int(mp["W"]), int(mp["H"])
    if (w, h) != (W, H):
        raise ValueError("%s 크기 %dx%d 가 mapping %dx%d 와 다르다" % (src, w, h, W, H))
    cx, cz, ppm = mp["cx"], mp["cz"], mp["ppm"]
    x0, x1 = mp["xlim"]
    z0, z1 = mp["zlim"]
    ox, oz = mp.get("origin", [0.0, 0.0])   # world coordinates taken as tick 0

    cv = P.Canvas(ml + W + MR, MT + H + mb, (255, 255, 255))
    # paste the temperature field
    for y in range(H):
        s = y * W * 3
        o = ((MT + y) * cv.w + ml) * 3
        cv.buf[o:o + W * 3] = buf[s:s + W * 3]

    def PX(X):
        return ml + W / 2.0 + (X - cx) * ppm

    def PY(Z):
        return MT + H / 2.0 - (Z - cz) * ppm

    ax_y = MT + H          # horizontal axis position (bottom edge of the image)
    ax_x = ml              # vertical axis position (left edge of the image)
    if y_axis:
        cv.line(ax_x, MT, ax_x, ax_y, AXC, lw=AX_LW)
    if x_axis:
        cv.line(ax_x, ax_y, ml + W, ax_y, AXC, lw=AX_LW)
        xt, xs = nice_ticks(x0 - ox, x1 - ox, XT_N)
        for v in xt:
            x = PX(v + ox)
            cv.line(x, ax_y, x, ax_y + TICK, AXC, lw=AX_LW)
            s = fmt(v, xs)
            cv.text(x - cv.text_w(s) / 2.0, ax_y + TICK + 4, s, TXC)
        lx = "Length (m)"
        cv.text(ml + W / 2.0 - cv.text_w(lx) / 2.0, ax_y + TICK + int(1.3 * _TS), lx, TXC)
    if y_axis:
        zt, zs = nice_ticks(z0 - oz, z1 - oz, ZT_N)
        for v in zt:
            y = PY(v + oz)
            cv.line(ax_x - TICK, y, ax_x, y, AXC, lw=AX_LW)
            s = fmt(v, zs)
            cv.text(ax_x - TICK - 4 - cv.text_w(s), y - cv.cap_h() / 2.0, s, TXC)
        # no rotated font -> vertical axis title placed horizontally above the axis
        cv.text(2, 3, "Height (m)", TXC)
    cv.save(dst)


def main():
    d = sys.argv[1]
    raw = os.path.join(d, "raw")
    mp = load_mapping(raw)
    n = 0
    srcs = sorted(glob.glob(os.path.join(raw, "*.png")))
    tmax = max(int(os.path.basename(p).split("_t")[1].split(".")[0]) for p in srcs) if OUTER else 0
    for src in srcs:
        dst = os.path.join(d, os.path.basename(src))
        if OUTER:
            col, t = os.path.basename(src)[:-4].split("_t")
            compose(src, dst, mp, x_axis=int(t) == tmax, y_axis=col == COLS[0])
        else:
            compose(src, dst, mp)
        print("→ %s" % os.path.basename(dst))
        n += 1
    print("%d 장" % n)


if __name__ == "__main__":
    main()
