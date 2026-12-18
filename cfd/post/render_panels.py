#!/usr/bin/env python3
"""
pvbatch only — temperature field of each **single panel** of the figures

- Fig 3; one panel per image; arranged and labelled when the figure is assembled
- Plain temperature field only; axes added in Times by `cfd/post/panel_axes.py`
  (ParaView's AxesGrid does not render on a zero-thickness slice)
- **Same camera and colour range for all panels** -> comparison across forms and times
- Parallel projection -> world ↔ pixel mapping analytic, written to `mapping.txt` for the axes

    DISPLAY=:0 pvbatch cfd/post/render_panels.py <output_dir>
    (settings of the article: Fig 3 step of Rscripts/make_figures.sh)

Environment variables
    CFDDIR              parent folder of the cases   TIMES  times [s]
    CASES               case:file prefix list (default A_L065:A|B_L065:B|C_L065:C)
    TMIN/TMAX           colour range [degC]          W/H    panel size [px]
"""
import glob
import os
import sys

from paraview.simple import *

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pvfont

paraview.simple._DisableFirstRenderCameraReset()

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(_ROOT, "cfd"))
import cases as _cases  # noqa: E402
CFD = os.environ.get("CFDDIR")   # default: transient cases of the repository (cases/<form name>)
CASES = [tuple(p.split(":", 1))
         for p in os.environ.get("CASES", "A_L065:A|B_L065:B|C_L065:C").split("|")]
OUT = (sys.argv[1] if len(sys.argv) > 1
       else os.path.join(_ROOT, "Results", "figures", "fig2_cfd_panels"))
W = int(os.environ.get("W", 880))
H = int(os.environ.get("H", 420))
TMIN = float(os.environ.get("TMIN", 0.0))
TMAX = float(os.environ.get("TMAX", 1200.0))
PRESET = os.environ.get("PRESET", "Jet")
# isotherms [degC]
# - wide colour range -> differences in the middle temperatures not readable as colour
# - one line shows at a glance how far the heat has reached
ISO = [float(v) for v in os.environ.get("ISO", "").split(",") if v.strip()]
ISO_LW = float(os.environ.get("ISO_LW", "3.0"))      # width of the isotherm (white line) [px]
ISO_HALO = float(os.environ.get("ISO_HALO", "0"))   # width of the black outline under the white line [px], 0 = none
TFIELD = "T_degC"
RAW = os.path.join(OUT, "raw")   # originals without axes, read by panel_axes.py
os.makedirs(RAW, exist_ok=True)

# ---------- sources ----------
slices, tlists = [], []
for m, _ in CASES:
    case = "%s/%s" % (CFD, m) if CFD else _cases.case_dir("transient", m)
    foam = glob.glob("%s/*.foam" % case)
    if not foam:
        foam = ["%s/%s.foam" % (case, m)]
        open(foam[0], "w").close()
    r = OpenFOAMReader(FileName=foam[0])
    r.MeshRegions = ["internalMesh"]
    r.CellArrays = ["T"]
    r.UpdatePipeline()
    tlists.append(sorted(r.TimestepValues or [0.0]))
    c2p = CellDatatoPointData(Input=r)
    cal = Calculator(Input=c2p)
    cal.AttributeType = "Point Data"
    cal.ResultArrayName = TFIELD
    cal.Function = "T - 273.15"
    sl = Slice(Input=cal)
    sl.SliceType = "Plane"
    sl.SliceType.Origin = [2.0, 0.0, 1.0]
    sl.SliceType.Normal = [0.0, 1.0, 0.0]
    sl.UpdatePipeline()
    slices.append(sl)

# ---------- times ----------
# only times computed for all three forms (C ends first)
t_end = min(t[-1] for t in tlists)
_env = os.environ.get("TIMES", "")
want = ([float(x) for x in _env.split(",")] if _env
        else [t_end * k / 5.0 for k in range(1, 6)])

# ---------- common camera ----------
bx0 = bz0 = 1e30
bx1 = bz1 = -1e30
for sl in slices:
    b = sl.GetDataInformation().GetBounds()
    bx0, bx1 = min(bx0, b[0]), max(bx1, b[1])
    bz0, bz1 = min(bz0, b[4]), max(bz1, b[5])
# tick 0 at the front end and floor of the kiln; the origin of the model coordinates (start of the
# ware chamber) would make Length start at -3 m
ox, oz = bx0, bz0
# ZOOM="x0,x1,z0,z1" crops to a region of interest; the forms differ only in the firebox, which is
# squeezed into a few pixels in the full view
_z = [float(v) for v in os.environ.get("ZOOM", "").split(",") if v.strip()]
if len(_z) == 4:
    bx0, bx1, bz0, bz1 = _z
PAD = 0.12 if not _z else 0.0
bx0 -= PAD
bx1 += PAD
bz0 -= PAD
bz1 += PAD
cx, cz = 0.5 * (bx0 + bx1), 0.5 * (bz0 + bz1)
# fitted to the tighter of width and height -> real size differences of the three forms visible
scale = max(0.5 * (bz1 - bz0), 0.5 * (bx1 - bx0) * H / float(W))

view = CreateRenderView()
view.ViewSize = [W, H]
view.Background = [1, 1, 1]
view.UseColorPaletteForBackground = 0
view.OrientationAxesVisibility = 0
view.CameraParallelProjection = 1
view.CameraPosition = [cx, -30.0, cz]
view.CameraFocalPoint = [cx, 0.0, cz]
view.CameraViewUp = [0.0, 0.0, 1.0]
view.CameraParallelScale = scale

# parallel projection: scale [m] = half the screen height
ppm = H / (2.0 * scale)          # pixel per metre
with open("%s/mapping.txt" % RAW, "w") as fh:
    fh.write("# 세계좌표 -> 픽셀 (좌상단 원점)\n")
    fh.write("# x_px = W/2 + (X - cx)*ppm ;  y_px = H/2 - (Z - cz)*ppm\n")
    fh.write("W %d\nH %d\ncx %.9f\ncz %.9f\nppm %.9f\n" % (W, H, cx, cz, ppm))
    fh.write("tmin %.3f\ntmax %.3f\n" % (TMIN, TMAX))
    fh.write("xlim %.6f %.6f\nzlim %.6f %.6f\n" % (bx0, bx1, bz0, bz1))
    fh.write("origin %.6f %.6f\n" % (ox, oz))   # world coordinates taken as tick 0
print("범위 x %.2f~%.2f  z %.2f~%.2f  %.2f px/m" % (bx0, bx1, bz0, bz1, ppm))

# ---------- display ----------
disp, iso = [], []
for sl in slices:
    d = Show(sl, view)
    ColorBy(d, ("POINTS", TFIELD))
    d.Representation = "Surface"
    lut = GetColorTransferFunction(TFIELD)
    lut.ApplyPreset(PRESET, True)
    lut.AutomaticRescaleRangeMode = "Never"
    lut.RescaleTransferFunction(TMIN, TMAX)
    lut.UseAboveRangeColor = 0
    lut.UseBelowRangeColor = 0
    d.SetScalarBarVisibility(view, False)
    fe = FeatureEdges(Input=sl)
    fe.BoundaryEdges = 1
    fe.FeatureEdges = 0
    fe.NonManifoldEdges = 0
    fe.ManifoldEdges = 0
    ed = Show(fe, view)
    ColorBy(ed, None)
    ed.AmbientColor = [0.12, 0.12, 0.12]
    ed.DiffuseColor = [0.12, 0.12, 0.12]
    ed.LineWidth = 1.5
    if ISO:
        ct = Contour(Input=sl)
        ct.ContourBy = ["POINTS", TFIELD]
        ct.Isosurfaces = ISO
        ct.UpdatePipeline()
        # ISO_HALO>0: black line of that width under the white line (white alone is hard to see over the
        # yellow and orange of Jet); both lines moved slightly from the slice (y=0) towards the camera (y=-30), white on top
        lines = []
        if ISO_HALO > 0:
            lines.append((-0.010, [0.0, 0.0, 0.0], ISO_HALO))
        lines.append((-0.020 if ISO_HALO > 0 else 0.0, [1.0, 1.0, 1.0], ISO_LW))
        shown = []
        for dy, rgb, lw in lines:
            src = ct
            if dy:
                src = Transform(Input=ct)
                src.Transform = "Transform"
                src.Transform.Translate = [0.0, dy, 0.0]
            cd = Show(src, view)
            # ColorBy(cd, None) gives an association error on Contour output -> array name cleared for a single colour
            cd.ColorArrayName = ["POINTS", ""]
            cd.AmbientColor = rgb
            cd.DiffuseColor = rgb
            cd.LineWidth = lw
            shown.append(cd)
        iso.append(shown)
    disp.append((d, ed))

# ---------- panels ----------
tlog = open("%s/times.txt" % OUT, "w")
for i, (m, tag) in enumerate(CASES):
    for k, tw in enumerate(want):
        tv = min(tlists[i], key=lambda v: abs(v - tw))
        for j, (d, ed) in enumerate(disp):
            d.Visibility = (j == i)
            ed.Visibility = (j == i)
            if iso:
                for cd in iso[j]:
                    cd.Visibility = (j == i)
        # ViewTime must be moved as well; UpdatePipeline alone draws the field at ViewTime (default 0),
        # i.e. every panel in the cold state
        view.ViewTime = tv
        slices[i].UpdatePipeline(time=tv)
        p = "%s/%s_t%d.png" % (RAW, tag, k + 1)
        SaveScreenshot(p, view, ImageResolution=[W, H], TransparentBackground=0)
        tlog.write("%s t%d %s %.4f\n" % (tag, k + 1, m, tv))
        print("  %s  t=%.2f s (요청 %.2f)" % (os.path.basename(p), tv, tw), flush=True)
tlog.close()

# ---------- colour bar (written separately; placed when the figure is assembled) ----------
# one colour scale shared by Fig 3, Fig 6 and Fig 8, written by rom/panels_length.py (here NO_CBAR=1)
if os.environ.get("NO_CBAR") == "1":
    print("완료: %s (%d 장, 컬러바 없음)" % (OUT, len(CASES) * len(want)))
else:
    for j, (d, ed) in enumerate(disp):
        d.Visibility = (j == 0)
        ed.Visibility = False
        if iso:
            for cd in iso[j]:
                cd.Visibility = False
    d0 = disp[0][0]
    d0.Opacity = 0.0
    lut = GetColorTransferFunction(TFIELD)
    d0.SetScalarBarVisibility(view, True)
    sb = GetScalarBar(lut, view)
    # CBAR_TITLE="" when a horizontal title is added separately
    sb.Title = os.environ.get("CBAR_TITLE", "Temperature (\u00b0C)")
    sb.ComponentTitle = ""
    sb.TitleColor = [0, 0, 0]
    sb.LabelColor = [0, 0, 0]
    sb.WindowLocation = "Any Location"
    sb.Position = [0.16, 0.05]
    sb.ScalarBarLength = 0.90
    sb.ScalarBarThickness = int(os.environ.get("CBAR_TH", "26"))
    sb.TitleFontSize = int(os.environ.get("CBAR_FS", "17"))
    sb.LabelFontSize = int(os.environ.get("CBAR_FS", "17")) - 2
    sb.Orientation = "Vertical"
    sb.AutomaticLabelFormat = 0
    sb.LabelFormat = "%.0f"
    sb.RangeLabelFormat = "%.0f"
    # ticks every 100 only (automatic ticks mix in notation such as 1.2e+03)
    _step = float(os.environ.get("CBAR_STEP", "100"))
    _lab = []
    _v = _step * round(TMIN / _step)
    while _v <= TMAX + 1e-9:
        if _v >= TMIN - 1e-9:
            _lab.append(_v)
        _v += _step
    sb.UseCustomLabels = 1
    sb.CustomLabels = _lab
    sb.AddRangeLabels = 0
    pvfont.scalarbar(sb)
    _cw = int(os.environ.get("CBAR_W", "230"))
    _ch = int(os.environ.get("CBAR_H", "430"))
    view.ViewSize = [_cw, _ch]
    SaveScreenshot("%s/colorbar.png" % OUT, view, ImageResolution=[_cw, _ch])
    print("→ colorbar.png")
    print("완료: %s (%d 장 + 컬러바)" % (OUT, len(CASES) * len(want)))
