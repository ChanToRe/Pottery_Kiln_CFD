"""
Fillet path of the kiln centre line (fillet_path, used by the rev4 generator)

- Section dimensions (width, height) and the firemouth and flue shapes defined by absolute arc length
  -> only the ware chamber length changes; inlet and outlet identical in all models
  -> length effect not confounded with other geometrical factors
- Centre line: straight segments + circular fillets, curvature (1/R) controlled explicitly
  - no self-intersection: roof height H < radius of curvature R (H/R < 0.7 kept)
"""
import numpy as np

DS = 0.02   # centre line sampling interval (m)


# ---------------------------------------------------------------- fillet path --
def fillet_path(pts, radii):
    """Straight polyline + circular fillets at the vertices -> (P, kappa) at equal intervals"""
    pts = [np.asarray(p, float) for p in pts]
    segs = []          # ('L', A, B) or ('A', center, R, a0, a1, sign)
    cur = pts[0]
    for i in range(1, len(pts) - 1):
        A, B, C = pts[i - 1], pts[i], pts[i + 1]
        R = radii[i - 1]
        u = (A - B) / np.linalg.norm(A - B)
        v = (C - B) / np.linalg.norm(C - B)
        cosang = np.clip(u @ v, -1, 1)
        th = np.arccos(cosang)                 # angle between the two segments
        if th > np.pi - 1e-6 or R <= 0:        # nearly straight
            continue
        t = R / np.tan(th / 2)
        T1, T2 = B + u * t, B + v * t
        bis = (u + v); bis /= np.linalg.norm(bis)
        ctr = B + bis * (R / np.sin(th / 2))
        segs.append(('L', cur.copy(), T1.copy()))
        a0 = np.arctan2(*(T1 - ctr)[::-1])
        a1 = np.arctan2(*(T2 - ctr)[::-1])
        d = (a1 - a0 + np.pi) % (2 * np.pi) - np.pi
        segs.append(('A', ctr.copy(), R, a0, d))
        cur = T2.copy()
    segs.append(('L', cur.copy(), pts[-1].copy()))

    P, K = [], []
    for s in segs:
        if s[0] == 'L':
            A, B = s[1], s[2]
            L = np.linalg.norm(B - A)
            n = max(int(L / DS), 2)
            tt = np.linspace(0, 1, n, endpoint=False)
            P.append(A + (B - A) * tt[:, None]); K.append(np.zeros(n))
        else:
            ctr, R, a0, d = s[1], s[2], s[3], s[4]
            n = max(int(abs(d) * R / DS), 3)
            aa = a0 + d * np.linspace(0, 1, n, endpoint=False)
            P.append(ctr + R * np.column_stack([np.cos(aa), np.sin(aa)]))
            K.append(np.full(n, 1.0 / R))
    P.append(pts[-1][None, :]); K.append(np.zeros(1))
    P = np.vstack(P); K = np.concatenate(K)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    return P, K, s
