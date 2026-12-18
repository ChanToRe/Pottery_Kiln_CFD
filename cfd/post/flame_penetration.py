#!/usr/bin/env python3
"""
Distance by which the 1,000 ℃ isotherm has entered the ware chamber, at every saved time

  DISPLAY=:0 pvbatch cfd/post/flame_penetration.py      (run_all.sh cfd-post)

- Cases: all saved times (0–45 s, every 1 s) of the transient cold-start cases
  cases/{A_horizontal_unstepped,B_horizontal_stepped,C_vertical_stepped}
- Output: Results/cfd/flame_penetration.csv
- Measure used in the article: maximum within 45 s (cfd/post/penetration_max.py)
- Other sets of cases (e.g. other parallel decompositions):
  KILN_PEN_CASES="A=<case>,C=<case>" KILN_PEN_OUT=<csv> pvbatch cfd/post/flame_penetration.py
- Definition: **maximum x** of the 1,000 ℃ isosurface; ware chamber entrance at x = 0, so a negative
  value means still inside the firebox; empty when no isosurface exists yet
"""
import glob
import os
import sys

from paraview.simple import *

paraview.simple._DisableFirstRenderCameraReset()

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT = os.environ.get("KILN_PEN_OUT", os.path.join(ROOT, "Results", "cfd", "flame_penetration.csv"))
sys.path.insert(0, os.path.join(ROOT, "cfd"))
import cases as _cases  # noqa: E402
CASES = [(m, _cases.case_dir("transient", m)) for m in ("A", "B", "C")]
if os.environ.get("KILN_PEN_CASES"):
    CASES = [tuple(s.split("=", 1)) for s in os.environ["KILN_PEN_CASES"].split(",")]
os.makedirs(os.path.dirname(OUT), exist_ok=True)
LEVEL = 1000.0          # ℃ — lower limit of stoneware firing

rows = []
for model, case in CASES:
    foam = glob.glob("%s/*.foam" % case)
    if not foam:
        foam = [os.path.join(case, "%s.foam" % os.path.basename(case))]      # same name as in run_case.sh
        open(foam[0], "w").close()
    r = OpenFOAMReader(FileName=foam[0])
    r.MeshRegions = ["internalMesh"]
    r.CellArrays = ["T"]
    r.UpdatePipeline()
    times = sorted(r.TimestepValues or [0.0])

    c2p = CellDatatoPointData(Input=r)
    cal = Calculator(Input=c2p)
    cal.AttributeType = "Point Data"
    cal.ResultArrayName = "T_degC"
    cal.Function = "T - 273.15"

    ct = Contour(Input=cal)
    ct.ContourBy = ["POINTS", "T_degC"]
    ct.Isosurfaces = [LEVEL]

    for t in times:
        ct.UpdatePipeline(t)
        di = ct.GetDataInformation()
        n = di.GetNumberOfPoints()
        x = di.GetBounds()[1] if n > 0 else None
        rows.append((model, t, n, x))
        print("%s  t=%6.2f  pts=%7d  x_max=%s"
              % (model, t, n, "%.3f" % x if x is not None else "-"))

    for p in (ct, cal, c2p, r):
        Delete(p)

with open(OUT, "w") as f:
    f.write("model,t_s,n_points,x_penetration_m\n")
    for m, t, n, x in rows:
        f.write("%s,%.4f,%d,%s\n" % (m, t, n, "" if x is None else "%.4f" % x))
print("\n→ %s" % OUT)
