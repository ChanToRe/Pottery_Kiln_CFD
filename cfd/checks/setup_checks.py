#!/usr/bin/env python3
"""
Set up the CFD check cases (not solved here — cfd/checks/run_checks.sh solves them with case_queue.py)

  grid     grid independence: background grid 0.1 m -> 0.0707 m (√2 in each direction, one surface refinement level as before);
           3 steady + 3 transient; dictionaries as in the steady and transient cases of cases/, only the grid differs
  courant  time step: transient of the three forms with maxCo 10 -> 2
  oppoint  operating points: steady cases with a narrowed firemouth (square opening at the centre of the floor, rest wall)
           and other heat release rates; opening ratio φ and heat release from three intervals of the back-calculation
           of the reduced-order model (Results/rom/rom_phi.csv):
           40–45 h (81.7 kW, φ 0.231), 50–52 h (245 kW, φ 0.229), 52–78 h (448.9 kW, φ 0.070)
           - initial field: steady calibration solution of the same form (last time of cases/<form>_steady), via mapFields
           - temperature limit 270–2,600 K for all three forms (as in the transient runs); number of limited cells reported

    python3 cfd/checks/setup_checks.py [grid] [courant] [oppoint]
- Cases: Results/checks/{grid,courant,oppoint}/...
"""
import csv
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
CFD = os.path.join(ROOT, "cfd")
OUT = os.path.join(ROOT, "Results", "checks")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import meshtools  # noqa: E402
import cases  # noqa: E402

MODELS = ["A_L065", "B_L065", "C_L065"]
REFINE = 2 ** 0.5               # background grid √2 in each direction (B, C 106×26×44 -> 150×37×62; A 106×26×40 -> 150×37×57)
OP_SEGMENTS = [(40.0, "q082"), (50.0, "q245"), (52.0, "q449")]   # t0_h of rom_phi.csv
FACE = 0.05                     # firemouth face size (background 0.1 m, one surface refinement level)

LIMIT_T = """
limitT
{
    // 2-2d 조업점 검증용 — 비정상 케이스와 같은 상한 (결정 K21). 걸린 셀 수를 log 에서 볼 것.
    type            limitTemperature;
    selectionMode   all;
    min             270;
    max             2600;
}
"""


def sh(cmd, cwd):
    """Run a command in the OpenFOAM environment"""
    full = 'source "%s/paths.sh" && kiln_openfoam && %s' % (ROOT, cmd)
    r = subprocess.run(["bash", "-c", full], cwd=cwd, capture_output=True, text=True)
    if r.returncode:
        sys.stderr.write(r.stdout[-3000:] + r.stderr[-3000:])
        raise RuntimeError("%s 실패 (%s)" % (cmd, cwd))
    return r.stdout


def copy_case(src, dst, mesh_from=None):
    """Copy the dictionaries only (0, constant, system); grid: polyMesh of mesh_from (default: src)"""
    if os.path.exists(dst):
        shutil.rmtree(dst)
    os.makedirs(dst)
    shutil.copytree(os.path.join(src, "0"), os.path.join(dst, "0"))
    shutil.copytree(os.path.join(src, "system"), os.path.join(dst, "system"))
    os.makedirs(os.path.join(dst, "constant"))
    for f in os.listdir(os.path.join(src, "constant")):
        p = os.path.join(src, "constant", f)
        if f in ("polyMesh", "triSurface"):
            continue
        shutil.copy(p, os.path.join(dst, "constant", f))
    shutil.copytree(os.path.join(mesh_from or src, "constant", "polyMesh"),
                    os.path.join(dst, "constant", "polyMesh"))


def sub(path, pat, rep, count=1):
    txt = open(path).read()
    new, n = re.subn(pat, rep, txt, count=count, flags=re.M)
    if n != count:
        raise ValueError("%s: '%s' 를 %d 번 찾지 못했다" % (path, pat, count))
    open(path, "w").write(new)


# ── grid ─────────────────────────────────────────────────────
def setup_grid():
    for M in MODELS:
        mesh = os.path.join(OUT, "grid", "mesh", M)
        if os.path.exists(mesh):
            shutil.rmtree(mesh)
        shutil.copytree(os.path.join(ROOT, "mesh", M, "system"), os.path.join(mesh, "system"))
        os.makedirs(os.path.join(mesh, "constant", "triSurface"))
        stl = "kiln_B_L065_cfd.stl" if M == "B_L065" else "kiln_%s.stl" % M
        shutil.copy(os.path.join(ROOT, "mesh", "stl", stl),
                    os.path.join(mesh, "constant", "triSurface", "kiln.stl"))
        bmd = os.path.join(mesh, "system", "blockMeshDict")
        m = re.search(r"hex \(0 1 2 3 4 5 6 7\) \((\d+) (\d+) (\d+)\)", open(bmd).read())
        fine = tuple(round(int(v) * REFINE) for v in m.groups())
        sub(bmd, re.escape(m.group(0)), "hex (0 1 2 3 4 5 6 7) (%d %d %d)" % fine)
        sh("blockMesh > log.blockMesh 2>&1 && snappyHexMesh -overwrite > log.snappyHexMesh 2>&1"
           " && (checkMesh > log.checkMesh 2>&1 || true)", mesh)
        nc = re.search(r"nCells:\s*(\d+)", open(os.path.join(mesh, "constant/polyMesh/owner")).read()).group(1)
        print("격자 %s 조밀: 배경 %s, 셀 %s" % (M, fine, nc))
        for kind in ("steady", "transient"):
            copy_case(cases.case_dir(kind, M), os.path.join(OUT, "grid", kind, M), mesh_from=mesh)


# ── time step of C ───────────────────────────────────────────
def setup_courant():
    for t in "ABC":
        dst = os.path.join(OUT, "courant", t + "_co2")
        copy_case(cases.case_dir("transient", t + "_L065"), dst)
        sub(os.path.join(dst, "system", "controlDict"), r"^maxCo\s+10;", "maxCo           2;")
        print("Courant %s_co2: maxCo 2" % t)


# ── operating points ─────────────────────────────────────────
def rom_phi():
    rows = {}
    for r in csv.DictReader(open(os.path.join(ROOT, "Results", "rom", "rom_phi.csv"))):
        rows[float(r["t0_h"])] = (float(r["phi"]), float(r["Q_kW"]))
    return rows


def _block(t, key):
    """(start, end) of a boundary block 'key { … }'; None if absent"""
    m = re.search(r"^(\s*)%s\s*\n\s*\{" % key, t, re.M)
    if not m:
        return None
    i = t.index("{", m.end() - 1)
    depth = 0
    for j in range(i, len(t)):
        depth += {"{": 1, "}": -1}.get(t[j], 0)
        if depth == 0:
            return m.start(), j + 1
    raise ValueError(key)


def fix_fields(field_path, base_path, name="stokeBlock"):
    """createPatch (v2312) does not edit the field files

    - inlet block of the mapped field (mapFields): face count changed -> replaced by the inlet block of the original case 0/ (uniform values)
    - name block: the original walls block under the new name
      (closed part of the firemouth = same boundary condition as the wall: 0.35 m wall, external heat transfer)
    """
    txt = open(field_path).read()
    base = open(base_path).read()
    bi, bw = _block(base, "inlet"), _block(base, "walls")
    i = _block(txt, "inlet")
    txt = txt[:i[0]] + base[bi[0]:bi[1]] + txt[i[1]:]
    if _block(txt, name):
        raise ValueError("%s 에 이미 %s 가 있다" % (field_path, name))
    w = _block(txt, "walls")
    txt = txt[:w[1]] + "\n" + base[bw[0]:bw[1]].replace("walls", name, 1) + txt[w[1]:]
    open(field_path, "w").write(txt)


def setup_oppoint():
    phi = rom_phi()
    for M in MODELS:
        src = cases.case_dir("steady", M)
        last = max((d for d in os.listdir(src) if re.fullmatch(r"\d+", d) and d != "0"), key=int)
        A_in = sum(a for _, a in meshtools.patch_faces(src, "inlet"))
        pf = meshtools.patch_faces(src, "inlet")
        for t0, tag in OP_SEGMENTS:
            ph, q = phi[t0]
            dst = os.path.join(OUT, "oppoint", "%s_%s" % (M, tag))
            copy_case(src, dst)
            # opening: nearly square rectangle at the centre of the firemouth floor; area counted from the real face centres,
            # the one closest to the target φ and A_in chosen (face counts across and along differ by at most 1)
            target = ph * A_in
            z0 = min(c[2] for c, _ in pf) - FACE / 2
            best = None
            for ny in range(1, 19):
                for nz in (ny - 1, ny, ny + 1):
                    if nz < 1:
                        continue
                    hy, top = ny * FACE / 2, z0 + nz * FACE
                    ar = sum(a for c, a in pf if abs(c[1]) <= hy and c[2] <= top)
                    if best is None or abs(ar - target) < abs(best[0] - target):
                        best = (ar, ny, nz, hy, top)
            _, ny, nz, hy, top = best
            n = (ny, nz)
            box = "(-3.2 %.4f %.4f) (-2.6 %.4f %.4f)" % (-hy, z0 - FACE, hy, top)
            # initial field: steady calibration solution (mapped before the patches change, for -consistent)
            keep = set(os.listdir(os.path.join(dst, "0")))
            sh('mapFields "%s" -consistent -sourceTime %s > log.mapFields 2>&1' % (src, last), dst)
            for f in set(os.listdir(os.path.join(dst, "0"))) - keep:   # post-processing fields (wallHeatFlux etc.) left out
                os.remove(os.path.join(dst, "0", f))
            open(os.path.join(dst, "system", "topoSetDict.inlet"), "w").write(
                HEAD % "topoSetDict" + """actions
(
    { name f_open;  type faceSet; action new;      source patchToFace; patch inlet; }
    { name f_open;  type faceSet; action subset;   source boxToFace;   box %s; }
    { name f_block; type faceSet; action new;      source patchToFace; patch inlet; }
    { name f_block; type faceSet; action subtract; source faceToFace;  set f_open; }
);
""" % box)
            open(os.path.join(dst, "system", "createPatchDict"), "w").write(
                HEAD % "createPatchDict" + """pointSync false;
patches
(
    { name stokeBlock; patchInfo { type wall; } constructFrom set; set f_block; }
);
""")
            sh("topoSet -dict system/topoSetDict.inlet > log.topoSet.inlet 2>&1"
               " && createPatch -overwrite > log.createPatch 2>&1", dst)
            for f in os.listdir(os.path.join(dst, "0")):
                fix_fields(os.path.join(dst, "0", f), os.path.join(src, "0", f))
            A_open = sum(a for _, a in meshtools.patch_faces(dst, "inlet"))
            # heat release rate and temperature limit
            fvo = os.path.join(dst, "system", "fvOptions")
            sub(fvo, r"h\s+\(150000\.0 0\);", "h  (%.1f 0);" % (q * 1e3))
            if "limitTemperature" not in open(fvo).read():
                open(fvo, "a").write(LIMIT_T)
            # closed part of the firemouth included in the wall heat flux (logged separately per patch)
            sub(os.path.join(dst, "system", "controlDict"), r"patches\s+\( walls \);",
                "patches         ( walls stokeBlock );")
            open(os.path.join(dst, "oppoint.txt"), "w").write(
                "model %s\nsegment_t0_h %g\nQ_kW %.1f\nphi_rom %.6f\nA_in_m2 %.5f\nA_open_m2 %.5f\n"
                "phi_mesh %.6f\nn_faces_y_z %d %d\n" % (M, t0, q, ph, A_in, A_open, A_open / A_in, n[0], n[1]))
            print("조업점 %s %s: %.1f kW, φ rom %.3f → 격자 %.3f (개구 %.4f m2)"
                  % (M, tag, q, ph, A_open / A_in, A_open))


HEAD = """FoamFile
{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      %s;
}
"""

if __name__ == "__main__":
    what = sys.argv[1:] or ["grid", "courant", "oppoint"]
    for w in what:
        {"grid": setup_grid, "courant": setup_courant, "oppoint": setup_oppoint}[w]()
