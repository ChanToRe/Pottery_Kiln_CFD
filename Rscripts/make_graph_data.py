#!/usr/bin/env python3
"""
Small CSV files read by the R graphs (Fig 9, Fig 10; Kiln_Steps.csv for the steps), made from the computed results

- written automatically, so that the figures follow a rerun

    python3 Rscripts/make_graph_data.py
Input   Results/rom/study_form.csv, study_length.csv, study_steps.csv
        Results/rom/study_fuel_exact.csv   (exact fuel; rounded to whole kg here)
        Results/cfd/flame_penetration_max.csv  (maximum distance within 45 s; bars = base run with 6 subdomains,
          range over 4, 6, 8, 10 subdomains in columns pen_min_m, pen_max_m)
        - time-series csv given as KILN_PENETRATION: time closest to t = 43 s (setting of the original submission)
        - without transient CFD results: KILN_PENETRATION=<csv path> names another file; with neither,
          Kiln_Form.csv is not written and the script fails (Kiln_Length, Kiln_Steps are written)
Output  Data/Kiln_Form.csv, Kiln_Length.csv, Kiln_Steps.csv
"""
import csv
import os
import sys
from decimal import ROUND_HALF_UP, Decimal

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ROM = os.path.join(ROOT, "Results", "rom")
CFD = os.path.join(ROOT, "Results", "cfd")
OUT = os.path.join(ROOT, "Data")   # tables read by the R graphs (same place as in the first version of the repository)
T_PEN = 43.0                    # penetration time of the original submission [s], only for a time-series csv
DESC = {"A": "Horizontal, unstepped", "B": "Horizontal, stepped", "C": "Vertical, stepped"}
STEP_X0 = 30                    # position of the no-step case (0 steps) outside the right of the graph, left out of the figure


def kg(study, model, _exact={}):
    """Fuel in whole kg, rounded half up from the exact values (study_fuel_exact.csv)

    - study_*.csv give 0.1 kg; rounding those again would round twice
      (e.g. 3666.50099 kg -> 3666.5 -> "%.0f" (half to even) 3666 instead of 3667)
    """
    if not _exact:
        for r in rows(os.path.join(ROM, "study_fuel_exact.csv")):
            _exact[(r["study"], r["model"])] = r["fuel_kg"]
    return str(Decimal(_exact[(study, model)]).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def rows(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def penetration_csv():
    """Path of the penetration CSV: CFD results of this folder first, otherwise the file named by KILN_PENETRATION"""
    own = os.path.join(CFD, "flame_penetration_max.csv")
    if os.path.exists(own):
        return own
    alt = os.environ.get("KILN_PENETRATION")
    if alt and os.path.exists(alt):
        print("   침투 거리: KILN_PENETRATION = %s 을 쓴다" % alt)
        return alt
    return None


def penetration(path):
    """{form: (t or None, bar value, minimum, maximum)}"""
    data = rows(path)
    if data and "max_x_np6_m" in data[0]:                     # output of penetration_max.py
        return {r["form"]: (None, float(r["max_x_np6_m"]), float(r["max_x_min_m"]), float(r["max_x_max_m"]))
                for r in data}
    best = {}
    for r in data:
        if not r["x_penetration_m"]:
            continue
        t, m = float(r["t_s"]), r["model"]
        if m not in best or abs(t - T_PEN) < abs(best[m][0] - T_PEN):
            x = float(r["x_penetration_m"])
            best[m] = (t, x, x, x)
    return best


def write(name, header, data):
    p = os.path.join(OUT, name)
    with open(p, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(data)
    print("→ %s" % os.path.relpath(p, ROOT))


def main():
    os.makedirs(OUT, exist_ok=True)
    length = rows(os.path.join(ROM, "study_length.csv"))
    write("Kiln_Length.csv", ["length_m", "fuel_kg", "spread_C"],
          [[r["L_m"], kg("length", r["model"]), r["dT_C"]] for r in length])
    steps = rows(os.path.join(ROM, "study_steps.csv"))
    steps = [r for r in steps if r["n_step"] != "0"] + [r for r in steps if r["n_step"] == "0"]
    write("Kiln_Steps.csv", ["steps", "x_pos", "fuel_kg", "finite"],
          [[r["n_step"], r["n_step"] if r["n_step"] != "0" else STEP_X0,
            kg("steps", r["model"]), "TRUE" if r["n_step"] != "0" else "FALSE"]
           for r in steps])
    # penetration distance of Fig 9b needs the transient CFD results, so it is made last
    path = penetration_csv()
    if path is None:
        print("  ★ Results/cfd/flame_penetration_max.csv 가 없다 (비정상 CFD·transient-np·cfd-post 를 먼저 돌리거나 "
              "KILN_PENETRATION 을 지정) — Kiln_Form.csv 를 만들지 않았다")
        sys.exit(1)
    pen = penetration(path)
    form = rows(os.path.join(ROM, "study_form.csv"))
    write("Kiln_Form.csv", ["form", "desc", "fuel_kg", "penetration_m", "pen_min_m", "pen_max_m"],
          [[r["model"][0], DESC[r["model"][0]], kg("form", r["model"])]
           + ["%.3f" % v for v in pen[r["model"][0]][1:]] for r in form])
    for m in sorted(pen):
        t, x, lo, hi = pen[m]
        print("   침투 %s: %s %.4f m (범위 %.4f–%.4f)" % (m, "45 s 까지 최대" if t is None else "t = %.4f s," % t, x, lo, hi))


if __name__ == "__main__":
    main()
