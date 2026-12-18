#!/usr/bin/env python3
"""
Does a forced increase of the convective coefficient change the fuel?

- Test of the Discussion (convective coefficient raised fourfold; change in fuel 0.07 % in the article)
- Settings: B_L065 and the three step variants, rom_phi.csv

    python3 h_sensitivity.py        -> Results/rom/h_sensitivity.txt
"""
import os

import calibrate
import efficiency
import rom
import run

MODELS = ["B_L065", "B_L065_S6", "B_L065_S12", "B_L065_S20"]
FACTORS = [1.0, 2.0, 4.0]


def main():
    sched = rom.load_schedule(run.SCHED)
    fit = run.load_fit()
    ts, Ts = run.load_curve()
    h0 = calibrate.h_conv_ref("B")
    L = ["대류계수 배율 시험 — h_conv_ref(B) = %.4f W/m2K, 자연대류 하한 %.1f W/m2K"
         % (h0, rom.H_NAT),
         "적재 %.2f / 차폐 %.2f, 소성실 1 m 분할, φ = Results/rom/rom_phi.csv\n"
         % (rom.LOAD_FRAC, rom.BLOCK_FRAC),
         "%-12s %6s %10s %10s %10s %10s" % ("model", "h 배율", "연료[kg]", "×1 대비[%]",
                                          "최후단[℃]", "앞뒤차[℃]")]
    for m in MODELS:
        base = None
        for f in FACTORS:
            k, rows, _ = efficiency.demand(m, fit, sched, ts, Ts, seg_m=1.0,
                                           h_conv_ref=f * h0)
            fuel = sum(r["fuel"] for r in rows)
            ware = [k.T[i] - 273.15 for i in range(1, len(k.T) - 1)]
            base = fuel if base is None else base
            row = "%-12s %6.1f %10.1f %10.3f %10.1f %10.1f" % (
                m, f, fuel, 100.0 * (fuel / base - 1.0), ware[-1], max(ware) - min(ware))
            print(row, flush=True)
            L.append(row)
    txt = "\n".join(L)
    with open(os.path.join(run.RESULTS, "h_sensitivity.txt"), "w") as fh:
        fh.write(txt + "\n")
    print("\n→ Results/rom/h_sensitivity.txt")


if __name__ == "__main__":
    main()
