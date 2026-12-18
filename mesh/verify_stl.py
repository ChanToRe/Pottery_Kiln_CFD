#!/usr/bin/env python3
"""
Compare the STL rebuilt in Results/geometry/ with mesh/stl/ (STL used in the computations)

    python3 mesh/verify_stl.py

- For each row of stl_manifest.csv, the file of the same name in Results/geometry/<generator>/
  - same md5 -> identical
  - otherwise vertex coordinates compared numerically: vertices equal within 1e-9 m and only the facet
    normals differ -> identical vertices (numerical noise in the normals);
    normals are read neither by snappyHexMesh nor by the reduced-order model
  - anything else -> mismatch, exit code 1
"""
import csv
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = {"generate_rev4.py": os.path.join(HERE, "..", "Results", "geometry", "rev4", "stl"),
         "kiln_geometry.py": os.path.join(HERE, "..", "Results", "geometry", "pure")}


def md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest()


def vertices(p):
    out = []
    for line in open(p):
        t = line.split()
        if t and t[0] == "vertex":
            out.append(tuple(float(v) for v in t[1:4]))
    return out


def main():
    bad = 0
    with open(os.path.join(HERE, "stl_manifest.csv")) as f:
        for r in csv.DictReader(f):
            ref = os.path.join(HERE, "stl", r["stl_file"])
            new = os.path.join(BUILD[r["generator"]], r["source_name"])
            if md5(ref) != r["md5"]:
                print("%-22s 불일치 — stl/ 파일이 manifest md5 와 다르다" % r["stl_file"])
                bad += 1
                continue
            if not os.path.exists(new):
                print("%-22s 없음 — %s" % (r["stl_file"], new))
                bad += 1
                continue
            if md5(new) == r["md5"]:
                print("%-22s 동일 (md5)" % r["stl_file"])
                continue
            a, b = vertices(ref), vertices(new)
            dmax = max(abs(x - y) for p, q in zip(a, b) for x, y in zip(p, q)) if len(a) == len(b) else None
            if dmax is not None and dmax < 1e-9:
                print("%-22s 꼭짓점 동일 (최대차 %.1e m) — 법선 수치잡음만 다름" % (r["stl_file"], dmax))
            else:
                print("%-22s 불일치 (꼭짓점 수 %d/%d, 최대차 %s)"
                      % (r["stl_file"], len(a), len(b), dmax))
                bad += 1
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
