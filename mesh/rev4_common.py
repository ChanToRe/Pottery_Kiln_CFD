"""
Parametric 3D modeller of the interior of Three Kingdoms period pottery kilns (shared functions of the rev4 generator)

- STL generator for OpenFOAM (snappyHexMesh)
- Modelled: boundary of the internal flow region (fluid domain), not the kiln structure
- Coordinates: x = kiln axis (firemouth -> flue, upward), y = lateral, z = vertical upward; m
"""
import numpy as np

# ----------------------------------------------------------------------------
# section: flat floor + superelliptic arch roof
# ----------------------------------------------------------------------------
N_ARCH = 64      # number of arch divisions
N_FLOOR = 16     # number of floor divisions
N_RING = N_ARCH + N_FLOOR


def section_ring(width, height, n_exp=2.4):
    """Closed section polygon in local coordinates (u = lateral, v = upward); shape (N_RING, 2)"""
    a, b = width / 2.0, height
    phi = np.linspace(0.0, np.pi, N_ARCH, endpoint=False)   # right floor -> left floor
    u = a * np.sign(np.cos(phi)) * np.abs(np.cos(phi)) ** (2.0 / n_exp)
    v = b * np.abs(np.sin(phi)) ** (2.0 / n_exp)
    arch = np.column_stack([u, v])
    # floor: left (-a) -> right (+a), end points not duplicating the arch
    t = np.linspace(0.0, 1.0, N_FLOOR + 2)[1:-1]
    floor = np.column_stack([-a + 2 * a * t, np.zeros_like(t)])
    return np.vstack([arch, floor])


# ----------------------------------------------------------------------------
# triangles
# ----------------------------------------------------------------------------
def tube_tris(rings):
    """Side triangles between rings; returns (K,3,3)"""
    ns, nr, _ = rings.shape
    tris = []
    for i in range(ns - 1):
        A, B = rings[i], rings[i + 1]
        for j in range(nr):
            k = (j + 1) % nr
            tris.append([A[j], B[j], B[k]])
            tris.append([A[j], B[k], A[k]])
    return np.array(tris)


def cap_tris(ring, flip=False):
    """Section polygon closed by a fan triangulation around its centre"""
    c = ring.mean(axis=0)
    nr = len(ring)
    tris = []
    for j in range(nr):
        k = (j + 1) % nr
        tris.append([c, ring[k], ring[j]] if flip else [c, ring[j], ring[k]])
    return np.array(tris)


def signed_volume(tris):
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    return np.einsum('ij,ij->i', a, np.cross(b, c)).sum() / 6.0


def check_watertight(*tri_sets):
    """Check that every edge appears exactly twice (closed 2-manifold)"""
    allt = np.vstack(tri_sets)
    V = np.round(allt.reshape(-1, 3), 6)
    uniq, inv = np.unique(V, axis=0, return_inverse=True)
    F = inv.reshape(-1, 3)
    e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    e = np.sort(e, axis=1)
    _, cnt = np.unique(e, axis=0, return_counts=True)
    return dict(n_tri=len(F), n_vert=len(uniq), open_edges=int((cnt != 2).sum()),
                euler=len(uniq) - len(np.unique(e, axis=0)) + len(F))


# ----------------------------------------------------------------------------
# STL output
# ----------------------------------------------------------------------------
def _stl_solid(name, tris):
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    ln[ln == 0] = 1
    n = n / ln
    out = [f"solid {name}"]
    for t, nv in zip(tris, n):
        out.append(f"  facet normal {nv[0]:.6e} {nv[1]:.6e} {nv[2]:.6e}")
        out.append("    outer loop")
        for p in t:
            out.append(f"      vertex {p[0]:.6e} {p[1]:.6e} {p[2]:.6e}")
        out.append("    endloop")
        out.append("  endfacet")
    out.append(f"endsolid {name}")
    return "\n".join(out)


def write_stl(path, regions):
    """regions: dict[name] = (K,3,3); multi-solid ASCII STL for snappyHexMesh"""
    with open(path, "w") as f:
        for name, tris in regions.items():
            f.write(_stl_solid(name, tris) + "\n")
