# Geometry panels: firebox forms, ware chamber lengths, steps in the ware chamber
#   DISPLAY=:0 pvbatch mesh/render_geometry_panels.py      (run_all.sh figures)
#   panels of Fig 2 (forms), Fig 4 (lengths) and Fig 7 (steps)
#
# - two layers: inside the fluid region (= interior of the kiln), opaque; outside that surface moved
#   along its normal by the wall thickness 0.35 m, translucent
# - **same camera and scale for all panels of a figure**: focus and parallel scale fixed once on the
#   reference geometry of the figure (ANCHOR) -> short kilns look short
# - ANCHOR, SCALE, VIEW per figure (Rscripts/make_figures.sh):
#   Fig 2 kiln_A_L065, 0.37, 1600x1120; Fig 4 kiln_B_L085, 0.40, 1250x1120; Fig 7 kiln_B_L065, 0.37, 1600x1120
# - no text, legend or scale bar
from paraview.simple import *
import os
import shutil

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
WALL_T = 0.35                      # wall and roof thickness [m]
GAS = [0.792, 0.800, 0.310]        # inner fluid region
SHELL = [0.855, 0.882, 0.878]      # outer wall
SHELL_OPACITY = 0.30

# camera — oblique view from the firemouth side; same direction for all three figures
# - default scale fitted to the longest geometry (ware chamber 8.5 m)
# - settings of each figure passed by make_figures.sh as ANCHOR, SCALE, VIEW
ANCHOR = os.environ.get("ANCHOR", "kiln_B_L085")
CAM = (-0.85, -0.60, 0.42)
SCALE = float(os.environ.get("SCALE", "0.40"))
VIEW = [int(v) for v in os.environ.get("VIEW", "2000,1120").split(",")]

# steps on the ware chamber floor -> many concave edges; offsetting along split normals makes faces
# intersect (spikes), so normals averaged for the stepped geometries only
FEAT_SMOOTH = ["kiln_B_L065_S6", "kiln_B_L065_S12", "kiln_B_L065_S20"]

SETS = [
    ("forms", "Results/figures/fig1_forms_3d",
     [("A", "kiln_A_L065"), ("B", "kiln_B_L065"), ("C", "kiln_C_L065")]),
    ("length", "Results/figures/fig3_length_3d",
     [("L025", "kiln_B_L025"), ("L045", "kiln_B_L045"),
      ("L065", "kiln_B_L065"), ("L085", "kiln_B_L085")]),
    ("steps", "Results/figures/fig5_steps_3d",
     [("S00", "kiln_B_L065"), ("S06", "kiln_B_L065_S6"),
      ("S12", "kiln_B_L065_S12"), ("S20", "kiln_B_L065_S20")]),
]


def walls_only(stem, tmp):
    """Only the walls solid of an ASCII STL

    - offsetting the firemouth and flue end faces as well would close the ends of the tube
    """
    src = os.path.join(ROOT, "mesh", "stl", stem + ".stl")
    dst = os.path.join(tmp, "walls_%s.stl" % stem)
    keep, out = False, []
    with open(src) as fh:
        for line in fh:
            s = line.lstrip()
            if s.startswith("solid"):
                keep = s.split()[1:2] == ["walls"]
            if keep:
                out.append(line)
            if s.startswith("endsolid") and keep:
                keep = False
    with open(dst, "w") as fh:
        fh.writelines(out)
    return dst


probe = STLReader(FileNames=[os.path.join(ROOT, "mesh", "stl", ANCHOR + ".stl")])
probe.UpdatePipeline()
b = probe.GetDataInformation().GetBounds()
CX, CY, CZ = (b[0] + b[1]) / 2, (b[2] + b[3]) / 2, (b[4] + b[5]) / 2
SPAN = max(b[1] - b[0], b[3] - b[2], b[5] - b[4])
print("anchor %s  bounds %s  span %.2f" % (ANCHOR, b, SPAN))
Delete(probe)

view = CreateRenderView()
view.ViewSize = VIEW
view.Background = [1.0, 1.0, 1.0]
view.UseColorPaletteForBackground = 0
view.OrientationAxesVisibility = 0
view.CameraParallelProjection = 1


def set_camera():
    """The first Render uses up ResetCamera; the scale persists only after it"""
    fx, fy, fz = CAM
    view.CameraFocalPoint = [CX, CY, CZ]
    view.CameraPosition = [CX + fx * SPAN, CY + fy * SPAN, CZ + fz * SPAN]
    view.CameraViewUp = [0.0, 0.0, 1.0]
    view.CameraParallelScale = SPAN * SCALE


def panel(stem, path, tmp):
    inner = STLReader(FileNames=[os.path.join(ROOT, "mesh", "stl", stem + ".stl")])
    di = Show(inner, view)
    di.Representation = "Surface"
    ColorBy(di, None)              # no colouring by the arrays carried by the STL
    di.DiffuseColor = GAS
    di.AmbientColor = GAS
    di.Ambient = 0.20
    di.Diffuse = 0.85
    di.Specular = 0.30
    di.SpecularPower = 30

    src2 = STLReader(FileNames=[walls_only(stem, tmp)])
    norm = GenerateSurfaceNormals(Input=src2)
    norm.FeatureAngle = 179.0 if stem in FEAT_SMOOTH else 45.0
    shell = WarpByVector(Input=norm)
    shell.Vectors = ["POINTS", "Normals"]
    shell.ScaleFactor = WALL_T
    ds = Show(shell, view)
    ds.Representation = "Surface"
    ColorBy(ds, None)
    ds.DiffuseColor = SHELL
    ds.AmbientColor = SHELL
    ds.Opacity = SHELL_OPACITY
    ds.Ambient = 0.35
    ds.Diffuse = 0.70
    ds.Specular = 0.05

    Render()
    set_camera()
    Render()
    # Quality applies to JPEG only; not accepted when saving PNG
    if path.lower().endswith(".jpg"):
        SaveScreenshot(path, view, ImageResolution=VIEW, Quality=95)
    else:
        SaveScreenshot(path, view, ImageResolution=VIEW)
    print("  wrote", path)

    for p in (shell, norm, src2, inner):
        Hide(p, view)
        Delete(p)


# e.g. ONLY=forms -> only that set
_only = [x for x in os.environ.get("ONLY", "").split(",") if x]
for name, outdir, cases in SETS:
    if _only and name not in _only:
        continue
    out = os.path.join(ROOT, outdir)
    tmp = os.path.join(out, "_walls")
    os.makedirs(tmp, exist_ok=True)
    print("[%s]" % name)
    for tag, stem in cases:
        fn = "form_%s_3d.png" % tag if name == "forms" else "%s_%s.png" % (name, tag)
        panel(stem, os.path.join(out, fn), tmp)
    shutil.rmtree(tmp)          # intermediate STL with walls only, not needed after rendering

# view not deleted (deleting it breaks the X connection at exit -> SIGABRT)
