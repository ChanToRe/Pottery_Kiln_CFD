#!/usr/bin/env python3
"""
Numbers of the comparisons computed once and written to CSV

- figure scripts running the model separately would diverge whenever the calibration changes
  -> computed only here; the figures read these CSV files

    python3 study_data.py            (needs rom_phi.csv — run.py)

Output
    Results/rom/study_length.csv   4 ware chamber lengths
    Results/rom/study_steps.csv    4 step numbers
    Results/rom/study_form.csv     3 firebox forms
    Results/rom/study_fuel_exact.csv  exact fuel of the three tables (for rounding the graph data to whole kg;
                                      the tables give 0.1 kg, so rounding them again would round twice)
"""
import os

import efficiency
import rom
import run

R = run.RESULTS
SEG = 1.0


def one(model, fit, sched, ts, Ts):
    k, rows, _ = efficiency.demand(model, fit, sched, ts, Ts, seg_m=SEG)
    fuel = sum(r["fuel"] for r in rows)
    # λ measured in two ways, kept under separate names
    # - lam: minimum of the interval means; lam_min: instantaneous minimum (e.g. 1.34 vs 1.11)
    lam = min(r["lam"] for r in rows)               # minimum of the interval means
    lam_i = min(r["lam_min"] for r in rows)         # instantaneous minimum
    mw = sum(w.m_cp for w in k.ware) / rom.WARE_CP
    w = [k.T[i] - 273.15 for i in range(1, len(k.T) - 1)]
    mu = sum(w) / len(w)
    sd = (sum((x - mu) ** 2 for x in w) / len(w)) ** 0.5
    return dict(fuel=fuel, lam=lam, lam_i=lam_i, ware=mw, T=w, front=w[0], back=w[-1],
                dT=max(w) - min(w), sd=sd, mean=mu,
                comb=k.T[0] - 273.15, flue=k.T[-1] - 273.15,
                L=k.geo["L_fire"], H=k.H)


def main():
    sched = rom.load_schedule(run.SCHED)
    ts, Ts = run.load_curve()
    fit = run.load_fit()
    print("기준점 %s · 적재 %.2f/%.2f" % (run.FIT_NODE, rom.LOAD_FRAC, rom.BLOCK_FRAC))

    sets = [
        ("study_length.csv", "L_m",
         [("B_L025", 2.5), ("B_L045", 4.5), ("B_L065", 6.5), ("B_L085", 8.5)]),
        ("study_steps.csv", "n_step",
         [("B_L065", 0), ("B_L065_S6", 6), ("B_L065_S12", 12), ("B_L065_S20", 20)]),
        ("study_form.csv", "form",
         [("A_L065", 1), ("B_L065", 2), ("C_L065", 3)]),
    ]
    exact = []
    for fn, key, items in sets:
        out = []
        for m, v in items:
            print("  %s ..." % m, flush=True)
            d = one(m, fit, sched, ts, Ts)
            d[key] = v
            d["model"] = m
            out.append(d)
            exact.append((fn[len("study_"):-len(".csv")], m, d["fuel"]))
        p = os.path.join(R, fn)
        with open(p, "w") as f:
            f.write("model,%s,fuel_kg,lambda_segmean_min,lambda_inst_min,ware_kg,T_front_C,T_back_C,"
                    "dT_C,sd_C,T_mean_C,T_comb_C,T_flue_C,stack_m,segments\n" % key)
            for d in out:
                f.write("%s,%s,%.1f,%.3f,%.3f,%.1f,%.1f,%.1f,%.1f,%.1f,%.1f,%.1f,%.1f,%.2f,%s\n"
                        % (d["model"], d[key], d["fuel"], d["lam"], d["lam_i"], d["ware"],
                           d["front"], d["back"], d["dT"], d["sd"], d["mean"],
                           d["comb"], d["flue"], d["H"],
                           " ".join("%.0f" % x for x in d["T"])))
        print("→ %s" % p)
    p = os.path.join(R, "study_fuel_exact.csv")
    with open(p, "w") as f:
        f.write("study,model,fuel_kg\n")
        for s, m, v in exact:
            f.write("%s,%s,%.6f\n" % (s, m, v))
    print("→ %s" % p)


if __name__ == "__main__":
    main()
