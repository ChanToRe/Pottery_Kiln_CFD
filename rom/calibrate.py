#!/usr/bin/env python3
"""
Steady CFD -> calibration of the reduced-order model; two quantities

  A_hot       effective hot flow area of each form   <- CFD firemouth inflow
  h_conv_ref  convective heat transfer coefficient   <- CFD wall loss (external resistance removed)

- Source: cases/{A_horizontal_unstepped,B_horizontal_stepped,C_vertical_stepped}_steady
  (buoyantSimpleFoam, 150 kW, firemouth fully open, ambient 19.3 ℃, wall 0.35 m, k 1.0); each form has its own solution
- Values: mean of the last NAVG iterations in log.solver of each case

    python3 calibrate.py          prints the table of calibration values
    KILN_STEADY_DIR=<path>        another set of steady cases (for comparison)
"""
import hashlib
import os
import re
import sys

import geom
import rom

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "cfd"))
import cases  # noqa: E402

# default: steady cases of the repository, cases/<form>_steady; with KILN_STEADY_DIR, its <model> folders
STEADY_DIR = os.environ.get("KILN_STEADY_DIR")


def case_of(model):
    return os.path.join(STEADY_DIR, model) if STEADY_DIR else cases.case_dir("steady", model)

NAVG = 2000        # number of last iterations averaged


def read_cfd(model, navg=NAVG):
    """Calibration quantities from the steady solution: **mean of the last navg iterations**

    - C: the free buoyant plume oscillates without damping, SIMPLE does not reach a fixed point (residuals ~1e-2);
      no steady solution rather than divergence -> a single last iteration breaks the energy balance
    - A and B converge; averaging gives the same values
    - stops if the log is missing (no fallback to recorded values from other conditions)
    """
    path = os.path.join(case_of(model), "log.solver")
    if not cases.exists(path):
        raise FileNotFoundError(
            "%s 가 없다 — cfd/run_steady.sh 로 정상상태 CFD 를 먼저 돌릴 것" % path)
    check_wall_bc(model)
    check_inputs(model)
    keys = {"mdot": r"sum\(inlet\) of phi = ([-\d.e+]+)",
            "T_bulk": r"volAverage\(region0\) of T = ([\d.e+-]+)",
            "T_out": r"areaAverage\(outlet\) of T = ([\d.e+-]+)",
            # log line "min/max/integ(walls) = min, max, integ": skip the first two values, take the third (surface integral)
            "wall_loss": r"min/max/integ\(walls\) = [-\d.e+]+, [-\d.e+]+, ([-\d.e+]+)"}
    txt = cases.read_log(path)
    # function objects write every 50 iterations (wall loss at each write time), so cutting by number of samples
    # does not match iterations; iteration number read from "Time = N" lines, only the last navg iterations kept
    steps = [(int(s.group(1)), s.start()) for s in re.finditer(r"^Time = (\d+)$", txt, re.M)]
    if not steps:
        raise ValueError("%s 에서 반복 번호(Time = N)를 찾지 못했다" % path)
    first = steps[-1][0] - navg
    txt = txt[next(pos for t, pos in steps if t > first):]
    out = {"source": path}
    for k, pat in keys.items():
        w = [float(x) for x in re.findall(pat, txt)]
        if not w:
            raise ValueError("%s 의 마지막 %d 회에서 %s 를 찾지 못했다" % (path, navg, k))
        out[k] = sum(w) / len(w)
        out[k + "_sd"] = (sum((x - out[k]) ** 2 for x in w) / len(w)) ** 0.5
        out["n"] = len(w)
    out["mdot"] = abs(out["mdot"])
    out["wall_loss"] = abs(out["wall_loss"])
    return out


def check_wall_bc(model):
    """Check that ambient and wall conditions of the case dictionary (0/T walls) equal rom.CFD_STEADY and CFD_WALL

    - skipped without dictionaries (KILN_STEADY_DIR with logs only)
    - prevents calibration with an outdated wall thickness or external resistance
    """
    path = os.path.join(case_of(model), "0", "T")
    if not os.path.exists(path):
        return
    txt = open(path).read()
    walls = txt[txt.index("walls"):]
    walls = walls[:walls.index("}")]
    got = {}
    for key, pat in (("h_out", r"\bh\s+uniform\s+([\d.eE+-]+)"),
                     ("T_amb", r"\bTa\s+uniform\s+([\d.eE+-]+)"),
                     ("th", r"thicknessLayers\s+\(\s*([\d.eE+-]+)\s*\)"),
                     ("k", r"kappaLayers\s+\(\s*([\d.eE+-]+)\s*\)")):
        m = re.search(pat, walls)
        if m:
            got[key] = float(m.group(1))
    want = dict(rom.CFD_WALL, T_amb=rom.CFD_STEADY["T_amb"])
    bad = ["%s: 사전 %g / rom %g" % (k, got[k], want[k])
           for k in got if abs(got[k] - want[k]) > 1e-9]
    if bad:
        raise ValueError("%s 의 벽 조건이 rom.py 와 다르다 — %s" % (path, "; ".join(bad)))


def check_inputs(model):
    """Check that log.solver was solved with the current case dictionaries (log.inputs.md5 written by cfd/run_case.sh)

    - only in case folders with dictionaries; folders with logs only (KILN_STEADY_DIR) skipped
    """
    case = case_of(model)
    if not os.path.isdir(os.path.join(case, "0")):
        sys.stderr.write("주의: %s 에 케이스 사전이 없어 로그의 계산 조건을 대조하지 못한다 "
                         "\n" % case)
        return
    stamp = os.path.join(case, "log.inputs.md5")
    # cases not solved again: archived copies in Results/logs (log and its input fingerprint);
    # no grid (constant/polyMesh) then, so only the dictionary files are compared
    from_archive = not os.path.exists(os.path.join(case, "log.solver"))
    if not cases.exists(stamp):
        raise FileNotFoundError(
            "%s 가 없다 — 이 로그를 만든 입력을 확인할 수 없다. cfd/run_steady.sh 로 다시 풀 것" % stamp)
    if from_archive:
        sys.stderr.write("주의: %s 는 Results/logs 의 보관 로그로 보정한다 (격자 지문은 대조하지 않음)\n" % case)
    listed = {}
    for line in cases.read_log(stamp).splitlines():
        md5, path = line.split(None, 1)
        if from_archive and path.strip().startswith("constant/polyMesh/"):
            continue
        listed[path.strip()] = md5
    now = sorted(["0/" + f for f in os.listdir(os.path.join(case, "0"))]
                 + ["system/" + f for f in os.listdir(os.path.join(case, "system"))])
    bad = [p for p in now if p not in listed]
    for path, md5 in listed.items():
        full = os.path.join(case, path)
        if not os.path.exists(full) or hashlib.md5(open(full, "rb").read()).hexdigest() != md5:
            bad.append(path)
    if bad:
        raise ValueError("%s: 로그 이후 입력이 바뀌었다 (%s) — cfd/run_steady.sh 로 다시 풀 것"
                         % (case, ", ".join(sorted(set(bad)))))


def h_conv_ref(form="A"):
    """Surface-side convective coefficient separated from the CFD wall loss

    - total through-conductance U = wall loss / (wetted area × (volume-averaged temperature − ambient))
    - minus the external resistance of the wall boundary condition rom.CFD_STEADY["R_ext"] = surface convective resistance
    - no radiation model in the steady CFD -> pure convection
    - (R_ext: see the CFD_STEADY comment in rom.py)
    """
    c = read_cfd("%s_L065" % form)
    A_wall = geom.extract("%s_L065" % form)["A_wall"]
    dT = c["T_bulk"] - rom.CFD_STEADY["T_amb"]
    U = c["wall_loss"] / (A_wall * dT)                      # total through-conductance
    R_conv = 1.0 / U - rom.CFD_STEADY["R_ext"]
    if R_conv <= 0:
        raise ValueError("외부저항이 총저항보다 크다 — 보정 불가")
    return 1.0 / R_conv


def A_hot_of(form):
    """Effective hot flow area of each form, back-calculated from the CFD solution of that form

    - each of the three forms has its own steady solution
    """
    c = read_cfd("%s_L065" % form)
    g = geom.extract("%s_L065" % form)
    return rom.calibrate_A_hot(
        g["H_stack"], g["A_in"], c["mdot"],
        rom.CFD_STEADY["T_amb"], c["T_bulk"])


def build(model, seg_m=None, **kw):
    """Calibrated Kiln instance; seg_m splits the ware chamber axially

    - length and step variants (B_L025, B_L065_S6 …) use the L065 calibration of the same form (B)
    """
    g = geom.extract(model, seg_m=seg_m)
    t = g["type"]
    A_hot = A_hot_of(t)
    k = dict(A_hot=A_hot, h_conv_ref=h_conv_ref(t),
             mdot_ref=read_cfd("%s_L065" % t)["mdot"])
    k.update(kw)
    return rom.Kiln(g, **k), dict(A_hot=A_hot)


if __name__ == "__main__":
    print("정상상태 CFD 보정 기준점 (cases/*_steady, 150 kW, 화구 완전개방, 외기 %.1f ℃)\n"
          % (rom.CFD_STEADY["T_amb"] - 273.15))
    print("마지막 %d 회 평균 (± 는 그 구간의 표준편차 = 진동 폭)\n" % NAVG)
    print("%-8s %14s %13s %13s %11s" %
          ("model", "mdot [kg/s]", "volAvg T[℃]", "outlet T[℃]", "벽체손실[kW]"))
    for t in "ABC":
        c = read_cfd("%s_L065" % t)
        print("%-8s %8.3f±%.3f %8.1f±%.1f %8.1f±%.1f %7.1f±%.1f" %
              (t + "_L065", c["mdot"], c["mdot_sd"],
               c["T_bulk"] - 273.15, c["T_bulk_sd"],
               c["T_out"] - 273.15, c["T_out_sd"],
               c["wall_loss"] / 1e3, c["wall_loss_sd"] / 1e3))

    print("\n형식별 대류계수 (외부저항 R=%.2f m2K/W 를 벗겨낸 표면측 값)"
          % rom.CFD_STEADY["R_ext"])
    for t in "ABC":
        print("  %s  h_conv,ref = %.4f W/m2K" % (t, h_conv_ref(t)))

    print("\n%-8s %8s %8s %9s %10s %10s" %
          ("model", "H[m]", "A_wall", "A_hot[m2]", "재현 mdot", "CFD mdot"))
    for t in "ABC":
        m = "%s_L065" % t
        k, info = build(m)
        c = read_cfd(m)
        md = rom.draft(c["T_bulk"], 1.0, k.H,
                       k.A_in, info["A_hot"], rom.CFD_STEADY["T_amb"])
        print("%-8s %8.3f %8.2f %9.4f %10.3f %10.3f" %
              (m, k.H, k.geo["A_wall"], info["A_hot"], md, c["mdot"]))
