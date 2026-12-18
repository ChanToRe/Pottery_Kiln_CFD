#!/usr/bin/env python3
"""
Common settings of the reduced-order model and the inverse problem — back-calculation of the firemouth opening ratio φ(t)

- φ back-calculated for each fuel interval to match the measured heating curve
  (form B, first segment of the ware chamber = FIT_NODE 'ware1')
- the resulting φ(t) applied unchanged to all forms and variants (operator behaviour fixed, only the kiln changes)
- rom_phi.csv: common input of all other analyses (study_data, efficiency …)

    python3 run.py        -> Results/rom/rom_phi.csv
"""
import os
import math

import calibrate
import rom

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
RESULTS = os.path.join(ROOT, "Results", "rom")
SCHED = os.path.join(ROOT, "Data", "fuel_schedule.csv")
CURVE = os.path.join(ROOT, "Data", "heating_curve_Hong2011.csv")

DT = 60.0
T_SEAL = 78 * 3600.0          # firemouth and flue closed together (end of firing)
T_AMB = 292.45                # 19.3 ℃ — mean air temperature during the drying of the kiln (2009-05-12–22), used for the ambient during firing
FIT_FORM = "B"                # form of the inverse problem

# load setting of the φ back-calculation — default as in the comparison runs (rom.LOAD_FRAC, BLOCK_FRAC)
# - e.g. empty kiln: FIT_LOAD_FRAC=0 FIT_BLOCK_FRAC=0 python3 run.py
FIT_LOAD_FRAC = float(os.environ.get("FIT_LOAD_FRAC", str(rom.LOAD_FRAC)))
FIT_BLOCK_FRAC = float(os.environ.get("FIT_BLOCK_FRAC", str(rom.BLOCK_FRAC)))


def load_curve():
    ts, Ts = [], []
    with open(CURVE) as f:
        for line in f:
            if line.startswith("#") or line.startswith("t_h"):
                continue
            p = line.split(",")
            if len(p) >= 2:
                ts.append(float(p[0]) * 3600.0)
                Ts.append(float(p[1]) + 273.15)
    return ts, Ts


def curve_at(ts, Ts, t):
    if t <= ts[0]:
        return Ts[0]
    for i in range(1, len(ts)):
        if t <= ts[i]:
            f = (t - ts[i - 1]) / (ts[i] - ts[i - 1])
            return Ts[i - 1] + f * (Ts[i] - Ts[i - 1])
    return Ts[-1]


# point matched to the measured heating curve
#   comb  gas of the firebox
#   ware1 front segment of the ware chamber
#   ware  mean over the ware chamber
# - Hong 2011: measured at four points in the ware chamber and one in the flue -> ware chamber
FIT_NODE = os.environ.get("FIT_NODE", "ware1")
# back-calculation and comparison runs must use **the same split**
# - unsplit: node 1 = whole ware chamber; split into 1 m: node 1 = front segment
# - different splits would fit φ to the whole ware chamber and the fuel to the front segment
SEG_M = float(os.environ.get("SEG_M", "1.0"))


def fit_T(k):
    """Gas temperature of the node selected by FIT_NODE [K]

    - two node layouts: unsplit ['comb','ware'], with seg_m ['comb','ware1',...,'flue']
    - index 1 is the front of the ware chamber in both
    """
    n = len(k.T)
    if FIT_NODE == "comb" or n < 2:
        return k.T[0]
    if FIT_NODE == "ware1" or n == 2:
        return k.T[1]
    return sum(k.T[1:n - 1]) / (n - 2)      # mean over ware (comb and flue excluded)


def advance(k, sched, t0, t1, phi, rows=None, every=600.0, qmul=1.0):
    """qmul: multiplier of the heat release; used in the inverse problem for the fuel at a fixed temperature history"""
    n = int(round((t1 - t0) / DT))
    nxt = t0
    for i in range(n):
        r = k.step(DT, qmul * rom.Q_at(sched, t0 + i * DT), phi)
        if rows is not None and r["t"] >= nxt:
            r["stored"] = k.stored()
            rows.append(r)
            nxt += every
    return fit_T(k)


def fit_phi(sched, ts, Ts):
    """Bisection per interval; the end state of one interval is the initial condition of the next

    - load setting given separately by FIT_LOAD_FRAC and FIT_BLOCK_FRAC (see above)
    """
    saved = rom.LOAD_FRAC, rom.BLOCK_FRAC
    rom.LOAD_FRAC, rom.BLOCK_FRAC = FIT_LOAD_FRAC, FIT_BLOCK_FRAC
    try:
        k, _ = calibrate.build("%s_L065" % FIT_FORM, seg_m=SEG_M, T_amb=T_AMB)
    finally:
        rom.LOAD_FRAC, rom.BLOCK_FRAC = saved
    bounds = [p[0] for p in sched if p[1] > 0] + [T_SEAL]
    out = []
    for j in range(len(bounds) - 1):
        t0, t1 = bounds[j], bounds[j + 1]
        target = curve_at(ts, Ts, t1)
        state = k.save()
        lo, hi = 1e-4, 1.0        # larger φ -> more air -> lower temperature

        def endT(phi):
            k.restore(state)
            return advance(k, sched, t0, t1, phi)

        Thi, Tlo = endT(hi), endT(lo)
        if Thi >= target:
            phi, note = hi, "개방한계"
        elif Tlo <= target:
            phi, note = lo, "폐쇄한계"
        else:
            for _ in range(18):
                mid = math.sqrt(lo * hi)     # resistance ∝ 1/φ², so the logarithmic midpoint
                if endT(mid) > target:
                    lo = mid
                else:
                    hi = mid
            phi, note = math.sqrt(lo * hi), ""
        k.restore(state)
        got = advance(k, sched, t0, t1, phi)
        out.append(dict(t0=t0, t1=t1, phi=phi, target=target, got=got,
                        note=note, Q=rom.Q_at(sched, t0)))
    return out


PHI_CSV = os.path.join(RESULTS, "rom_phi.csv")


def save_fit(fit):
    with open(PHI_CSV, "w") as f:
        f.write("t0_h,t1_h,phi,Q_kW,target_C,got_C,note\n")
        for x in fit:
            f.write("%.1f,%.1f,%.6f,%.1f,%.1f,%.1f,%s\n" %
                    (x["t0"] / 3600, x["t1"] / 3600, x["phi"], x["Q"] / 1e3,
                     x["target"] - 273.15, x["got"] - 273.15, x["note"]))


def load_fit():
    fit = []
    with open(PHI_CSV) as f:
        next(f)
        for line in f:
            p = line.rstrip("\n").split(",")
            fit.append(dict(t0=float(p[0]) * 3600, t1=float(p[1]) * 3600,
                            phi=float(p[2]), Q=float(p[3]) * 1e3,
                            target=float(p[4]) + 273.15,
                            got=float(p[5]) + 273.15, note=p[6]))
    return fit


def main(refit=True):
    os.makedirs(RESULTS, exist_ok=True)
    sched = rom.load_schedule(SCHED)
    ts, Ts = load_curve()

    print("── 1. 화구 개구율 역산 (형식 %s, 실측 승온곡선 대조) ──\n" % FIT_FORM)
    if refit or not os.path.exists(PHI_CSV):
        fit = fit_phi(sched, ts, Ts)
        save_fit(fit)
    else:
        fit = load_fit()
    print("%9s %8s %8s %9s %9s %7s" %
          ("구간[h]", "Q[kW]", "φ", "실측[℃]", "계산[℃]", "개구[m2]"))
    for f in fit:
        print("%3.0f - %3.0f %8.0f %8.4f %9.0f %9.0f %7.3f  %s" %
              (f["t0"] / 3600, f["t1"] / 3600, f["Q"] / 1e3, f["phi"],
               f["target"] - 273.15, f["got"] - 273.15,
               f["phi"] * 0.5538, f["note"]))

    return fit, sched, (ts, Ts)


if __name__ == "__main__":
    main()
