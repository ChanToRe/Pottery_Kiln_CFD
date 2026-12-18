"""
Pottery kilns of Hanseong period Baekje in the central region — firebox with two factors (revision 3, rev4 STL)

- Firebox: pit with vertical front and back walls and a flat floor (no sloping floor)
- Floors of the firemouth and the firebox horizontal; only the ware chamber slopes (15°)
- Two independent geometrical factors:
    h_step : step from the firebox floor to the ware chamber floor
    h_drop : drop from the firemouth floor to the firebox floor (vertical fuel feeding)
- Forms
    A  horizontal, unstepped   h_step=0     h_drop=0
    B  horizontal, stepped     h_step=0.35  h_drop=0
    C  vertical, stepped       h_step=0.35  h_drop=0.55
  (values set by STEP_B, STEP_C, DROP_C and TYPES below)
"""
import numpy as np
from rev4_common import section_ring, tube_tris, cap_tris, signed_volume, write_stl, N_RING
from rev4_fillet import fillet_path

SLOPE = np.deg2rad(15.0)
W_MAX, H_MAX = 2.20, 1.10       # maximum width / roof height of the ware chamber
W_RAMP, W_TAPER = 1.00, 0.80
L_COMB = 1.60                   # firebox length (fixed)
APRON = 1.30                    # firemouth tunnel length
W_STOKE, H_STOKE = 0.95, 0.70   # firemouth section
W_COMB, H_COMB = 1.25, 0.95     # firebox width / base roof height
FLUE_W, FLUE_H, FLUE_ANG = 0.55, 0.48, 68.0
D_BURIAL = 1.60
FLUE_RISE = D_BURIAL / np.sin(np.deg2rad(FLUE_ANG))
EPS = 1e-3

STEP_B = 0.35    # step height of form B (horizontal, stepped)
STEP_C = 0.35    # step height of form C (vertical, stepped)
DROP_C = 0.55    # drop firemouth -> firebox of form C

TYPES = {
    'A': (0.0,    0.0,    "① 수평연소 무단식  (1기)"),
    'B': (STEP_B, 0.0,    "② 수평연소 유단식  (2기)"),
    'C': (STEP_C, DROP_C, "③ 수직연소 유단식  (3기)"),
}


def build(h_step, h_drop, L_fire, ns=260):
    d = np.array([np.cos(SLOPE), np.sin(SLOPE)])
    P0 = np.array([0.0, 0.0])                  # firebox / ware chamber boundary (step position)
    Pfb = np.array([-L_COMB, 0.0])             # firemouth / firebox boundary (drop position)
    Pin = np.array([-(L_COMB + APRON), 0.0])
    P1 = P0 + d * L_fire
    b = np.deg2rad(FLUE_ANG)
    v = [Pin, P0, P1 + d * 0.30,
         P1 + d * 0.30 + np.array([np.cos(b), np.sin(b)]) * FLUE_RISE]
    # fillet at x=0: R=2.6 -> tangent length 0.34 m; h/R=0.58 for the largest firebox section height 1.50
    P, K, s = fillet_path(v, [2.60, 2.00])
    L = s[-1]
    at = lambda pt: s[np.argmin(np.linalg.norm(P - pt, axis=1))]
    sfb, s0, s1 = at(Pfb), at(P0), at(P1)
    sf = at(P1 + d * 0.30)

    # floor level: firemouth -(h_step-h_drop) / firebox -h_step / ware chamber 0
    lift = np.where(s < sfb - EPS, -(h_step - h_drop),
                    np.where(s < s0 - EPS, -h_step, 0.0))

    # roof offset (absolute, from the centre line)
    # - defined independently of the floor, so that the roof does not dip with the floor at the drop (concave notch)
    hc_stoke = -(h_step - h_drop) + H_STOKE       # absolute level of the firemouth roof
    hc = np.interp(s,
                   [0, sfb - EPS, sfb, sfb + 0.25, s0 - EPS, s0, s0 + 0.85,
                    s1 - 0.60, s1, sf, L],
                   [hc_stoke, hc_stoke, hc_stoke, H_COMB,
                    H_COMB, H_COMB, H_MAX, H_MAX, 0.92, 0.72, FLUE_H])
    H = hc - lift

    W = np.interp(s,
                  [0, sfb - EPS, sfb + 0.25, s0, s0 + W_RAMP,
                   s1 - W_TAPER, s1, sf, L],
                  [W_STOKE, W_STOKE, W_COMB, 1.35, W_MAX,
                   W_MAX, 1.05, 0.80, FLUE_W])

    st = np.linspace(0, L, ns)
    Pi = np.column_stack([np.interp(st, s, P[:, 0]), np.interp(st, s, P[:, 1])])
    Ki = np.interp(st, s, K)
    Wi, Hi, Li = (np.interp(st, s, X) for X in (W, H, lift))
    T = np.gradient(Pi, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True)

    rings = np.empty((ns, N_RING, 3))
    right = np.array([0.0, 1.0, 0.0])
    for i in range(ns):
        Tv = np.array([T[i, 0], 0.0, T[i, 1]])
        up = np.cross(Tv, right); up /= np.linalg.norm(up)
        org = np.array([Pi[i, 0], 0.0, Pi[i, 1]]) + up * Li[i]
        sec = section_ring(Wi[i], Hi[i])
        rings[i] = org + sec[:, 0:1] * right + sec[:, 1:2] * up

    return dict(rings=rings, s=st, P=Pi, W=Wi, H=Hi, lift=Li,
                hR=float((Hi * Ki).max()), sfb=sfb, s0=s0, s1=s1, L_path=L)


def finalize(r):
    walls = tube_tris(r['rings'])
    inlet = cap_tris(r['rings'][0], flip=True)
    outlet = cap_tris(r['rings'][-1], flip=False)
    if signed_volume(np.vstack([walls, inlet, outlet])) < 0:
        walls, inlet, outlet = (x[:, ::-1] for x in (walls, inlet, outlet))
    return walls, inlet, outlet
