"""
Case folder names and archived logs — the repository layout (cases/, Results/logs/) in one place

- Case names of forms A, B, C as in the first version of the repository (tag Article):
    cases/A_horizontal_unstepped        transient, cold start (buoyantPimpleFoam)
    cases/A_horizontal_unstepped_steady steady calibration (buoyantSimpleFoam)
- Model names in the computations: A_L065, B_L065, C_L065 (ware chamber 6.5 m)
- Logs compressed with xz into Results/logs/ (cfd/archive_logs.sh), at their original paths:
  cases/X/log.solver -> Results/logs/cases/X/log.solver.xz,
  Results/checks/grid/steady/A_L065/log.solver -> Results/logs/checks/grid/steady/A_L065/log.solver.xz
- Cases not solved again: read_log reads the archived copy
"""
import lzma
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
NAMES = {"A": "A_horizontal_unstepped", "B": "B_horizontal_stepped", "C": "C_vertical_stepped"}
LOGS = os.path.join(ROOT, "Results", "logs")


def case_dir(kind, model):
    """kind = 'steady' | 'transient', model = 'A_L065' or 'A'"""
    n = NAMES[model[0]]
    return os.path.join(ROOT, "cases", n + ("_steady" if kind == "steady" else ""))


def archived(path):
    rel = os.path.relpath(os.path.abspath(path), ROOT)
    if rel.startswith("Results" + os.sep):
        rel = rel[len("Results") + 1:]
    return os.path.join(LOGS, rel + ".xz")


def exists(path):
    return os.path.exists(path) or os.path.exists(archived(path))


def read_log(path):
    """Log inside the case, otherwise the archived copy in Results/logs"""
    if os.path.exists(path):
        return open(path, errors="ignore").read()
    a = archived(path)
    if os.path.exists(a):
        with lzma.open(a, "rt", errors="ignore") as f:
            return f.read()
    raise FileNotFoundError("%s 도, 보관본 %s 도 없다" % (path, a))
