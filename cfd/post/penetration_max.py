#!/usr/bin/env python3
"""
Penetration of the 1,000 ℃ isotherm as reported in the article: maximum distance reached within 45 s

- In form C the front advances, retreats and vanishes repeatedly, so the value at one time differs
  strongly between parallel decompositions -> maximum up to the end of the computation instead of a fixed time,
  with the range over the runs that differ only in decomposition (base run with 6 + cfd/run_transient_np.sh)

    python3 cfd/post/penetration_max.py

- Input: Results/cfd/flame_penetration.csv (base run), Results/cfd/np/flame_penetration_np.csv (other decompositions)
- Output: Results/cfd/flame_penetration_max.csv
"""
import csv
import os
import re

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
CFD = os.path.join(ROOT, "Results", "cfd")
T_END = 45.0
SOURCES = [(os.path.join(CFD, "flame_penetration.csv"), "np6"),
           (os.path.join(CFD, "np", "flame_penetration_np.csv"), None)]


def runs():
    """{(form, run): maximum x}; run named by the number of subdomains, e.g. 'np6'"""
    out = {}
    for path, tag in SOURCES:
        if not os.path.exists(path):
            raise FileNotFoundError("%s 가 없다 — run_all.sh cfd-post / cfd/run_transient_np.sh 먼저" % path)
        for r in csv.DictReader(open(path)):
            if not r["x_penetration_m"] or float(r["t_s"]) > T_END + 0.5:
                continue
            m = re.match(r"([ABC])(?:_(np\d+))?$", r["model"])
            key = (m.group(1), tag or m.group(2))
            x = float(r["x_penetration_m"])
            out[key] = max(out.get(key, x), x)
    return out


def main():
    r = runs()
    rows = []
    print("1,000 ℃ 면 — %g s 까지 도달한 최대 거리 [m] (소성실 입구 x = 0)" % T_END)
    for f in "ABC":
        v = sorted(((k[1], x) for k, x in r.items() if k[0] == f), key=lambda p: int(p[0][2:]))
        xs = [x for _, x in v]
        print("  %s  %s   범위 %.2f–%.2f  평균 %.2f  (%d 판)" % (
            f, "  ".join("%s %.2f" % p for p in v), min(xs), max(xs), sum(xs) / len(xs), len(xs)))
        rows.append((f, len(xs), min(xs), max(xs), sum(xs) / len(xs),
                     dict(v).get("np6"), ";".join("%s=%.4f" % p for p in v)))
    out = os.path.join(CFD, "flame_penetration_max.csv")
    with open(out, "w") as fo:
        fo.write("form,n_runs,max_x_min_m,max_x_max_m,max_x_mean_m,max_x_np6_m,runs\n")
        for f, n, lo, hi, mean, base, s in rows:
            fo.write("%s,%d,%.4f,%.4f,%.4f,%.4f,%s\n" % (f, n, lo, hi, mean, base, s))
    print("→ %s" % out)


if __name__ == "__main__":
    main()
