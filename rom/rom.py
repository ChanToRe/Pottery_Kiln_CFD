#!/usr/bin/env python3
"""
Reduced-order model of the pottery kiln — transient heat balance of the whole firing

- Physics split by time scale:
    seconds–minutes  buoyant draught, flow field             -> steady CFD (cases/*_steady)
    hours–days       storage in walls and ground, heating    -> this model
- Two calibration values from CFD (calibrate.py, mean of the last 2,000 iterations of cases/<form>_steady/log.solver):
    (1) effective flow area A_hot of each form     <- CFD firemouth inflow
    (2) convective coefficient h_conv,ref          <- CFD wall loss
- Draught height H measured on the STL geometry (geom.py)
- Structure
    one gas node per zone (no heat capacity, solved algebraically each step)
    1D conduction stack per zone (wall 0.35 m + ground 0.85 m, backward Euler + Thomas)
- SI units, temperatures in K
"""
import os
import math

# ── physical constants ───────────────────────────────────────
G = 9.81
R_AIR = 287.0
CP_AIR = 1050.0          # mean specific heat at constant pressure of the hot combustion gas
SIGMA = 5.670374e-8
P_ATM = 101325.0

# ── stoichiometric air of the fuel wood ──────────────────────
# - composition: Ragland et al. 1991, Table 3, mean of 9 softwoods (mass fractions, dry ash-free)
# - fuel of Hong 2011: 90 % pine; moisture 20 % (wet basis), as LHV_EFF
# - ash and sulphur omitted; stoichiometric air 6.46 (dry ash-free), 5.17 kg per kg of wet fuel
WOOD_DAF = dict(C=0.527, H=0.063, O=0.408, N=0.002)
WOOD_MOIST = 0.20
Y_O2_AIR = 0.2314        # O₂ mass fraction of dry air
_MW = dict(C=12.011, H=1.008, O2=31.9988)
# O₂ for complete combustion of 1 kg of wet fuel [kg]
O2_STOICH = (1.0 - WOOD_MOIST) * (WOOD_DAF["C"] * _MW["O2"] / _MW["C"]
                                  + WOOD_DAF["H"] * _MW["O2"] / (4 * _MW["H"]) - WOOD_DAF["O"])
AFR_WET = O2_STOICH / Y_O2_AIR          # stoichiometric air [kg air / kg wet fuel]

# ── materials (Table 4) ──────────────────────────────────────
# - dx0: thickness of the first cell at the surface
# - uniform cells: conduction resistance of the first half cell 6 times the surface resistance
#   (1/h ≈ 0.002 m2K/W at 1,200 ℃) -> emissivity and convective coefficient without effect; fine cells at the surface
WALL = dict(th=0.35, k=1.0, rho=1800.0, cp=900.0, n=22, dx0=0.0015)
# ground k 1.4 and cp at the same moisture content
# - Farouki 1981, Cu = (γd/γw)(0.18 + w): k 1.4 corresponds to about 15 % moisture
# - at 15 %: cp = (0.18 + 0.15)/(1 + 0.15) cal/g℃ = 1,200 J/kgK (ρ 1,900 = wet density)
SOIL = dict(th=0.85, k=1.4, rho=1900.0, cp=1200.0, n=20, dx0=0.010)
T_FAR = 288.15           # constant ground temperature 15 ℃
APRON_L, COMB_L = 1.30, 1.60      # axial lengths of the firemouth tunnel and the firebox [m] (mesh/rev4_builder.py)
FLUE_L = 1.60 / math.sin(math.radians(68.0))


def graded(th, n, dx0):
    """Geometric cell series starting at dx0; finds the ratio for which the sum equals th"""
    if n * dx0 >= th:
        return [th / n] * n
    lo, hi = 1.0 + 1e-9, 3.0
    for _ in range(80):
        r = 0.5 * (lo + hi)
        s = dx0 * (r ** n - 1.0) / (r - 1.0)
        if s < th:
            lo = r
        else:
            hi = r
    r = 0.5 * (lo + hi)
    dx = [dx0 * r ** i for i in range(n)]
    f = th / sum(dx)
    return [d * f for d in dx]

# ── steady CFD calibration conditions (cases/*_steady) ───────
# - inflow, wall loss and volume-averaged temperature not written here: read by calibrate.py from
#   cases/<form>_steady/log.solver each time
# - layer thickness, conductivity and outer heat transfer coefficient of the wall boundary condition
#   (externalWallHeatFluxTemperature): must equal walls in cases/*_steady/0/T (checked by calibrate.py)
CFD_WALL = dict(th=0.35, k=1.0, h_out=10.0)
CFD_STEADY = dict(
    # ambient of the steady CFD; 19.3 ℃ in the steady and transient CFD and in this model
    # (Hong 2011, footnote 2: mean during drying)
    T_amb=292.45,
    # external resistance of the wall boundary condition, removed from the total resistance by calibrate.h_conv_ref
    # - series resistance th/k + 1/h_out = 0.35/1.0 + 1/10 = 0.45 m2K/W
    R_ext=CFD_WALL["th"] / CFD_WALL["k"] + 1.0 / CFD_WALL["h_out"],
)
C_IN = 0.80              # discharge coefficient of the firemouth tunnel (sharp orifice 0.6 – tunnel 0.9)
EPS_RAD = 0.80           # effective internal emissivity
H_NAT = 3.0              # lower bound, natural convection [W/m2K]
F_RAD_AX = 0.70          # axial radiative exchange factor firebox ↔ ware chamber (incl. view factor)
H_EXP = 0.8              # mass flux exponent of the convective coefficient, h ∝ G^H_EXP (Dittus–Boelter form); varied in rom/sensitivity.py

# ── load (Table 5) ───────────────────────────────────────────
# pottery loaded in the ware chamber; three effects:
#   (1) heat capacity   — heated with the kiln, slows the heating
#   (2) surface area    — more surface exchanging heat with the gas
#   (3) radiation shielding — blocks the line of sight from the firebox into the ware chamber
# - LOAD_FRAC: fraction of the section occupied by pottery (mass, surface area); 0 = empty kiln
# - below 1 in practice (a passage for the flame is left above the load)
# - **default set here only**: callers that did not set rom.LOAD_FRAC ran an empty kiln;
#   a kiln in operation is loaded, so that is the default
LOAD_FRAC = float(os.environ.get("LOAD_FRAC", "0.5"))
# radiation shielding ratio **differs from the volume fraction**
# - pottery stacked in rows on the floor with a flame passage above -> half the volume does not block
#   half of the axial line of sight; tying the two (shielding = 0.5) widens the firebox–flue difference to 181 ℃
# - volume fraction 0.5 — **assumed**; the report gives only numbers of vessels (191 formed, about 100 fired), no mass
# - shielding ratio 0.10 — fitted to the report's statement that the firebox–flue difference was about 120 ℃
#   just before closure, as firebox node − flue node of the model
#   - measuring points of the report: four in the ware chamber (A–D), one in the flue; in its Table 4, A − D = 125 ℃ at 77 h
#     -> the 120 ℃ is closer to the front-to-back difference of the ware chamber, which in the model (about 55 ℃) is less than half
#   - kept at 0.10; this difference stated as a limitation
# - default set here only, as for LOAD_FRAC (with None, efficiency.py and study_data.py differed by 3.0 %)
BLOCK_FRAC = float(os.environ.get("BLOCK_FRAC", "0.10"))
WARE_EPS = 0.60          # porosity of the load
WARE_DP = 0.20           # mean characteristic size of the vessels [m]
WARE_RHO = 1900.0        # density of the pottery [kg/m3]
WARE_CP = 850.0          # specific heat of the pottery [J/kgK]
# vessels are hollow: porosity 0.60 = gaps **between** vessels; the inside of each vessel mostly empty too
# - thin vessel, wall ~1 cm, size ~20 cm: ceramic volume / envelope volume ≈ 3t/R ≈ 0.3
# - without this factor the mass would be three times too large
WARE_HOLLOW = 0.30       # ratio of ceramic volume to vessel envelope volume
# reach factor of axial radiation; 1.0 = empty kiln (clear line of sight)
# - loaded ware chamber blocks the line of sight -> shorter reach (proxy for the load effect)
RAD_RANGE = 1.0


# ── 1D conduction stack ──────────────────────────────────────
class Stack:
    """Vertical 1D conduction from the surface into the ground; backward Euler (unconditionally stable) + Thomas"""

    def __init__(self, area, T0):
        self.A = area
        dx, k, rc = [], [], []
        for m in (WALL, SOIL):
            for d in graded(m["th"], m["n"], m["dx0"]):
                dx.append(d)
                k.append(m["k"])
                rc.append(m["rho"] * m["cp"])
        self.dx, self.k, self.rc = dx, k, rc
        self.n = len(dx)
        self.T = [T0] * self.n
        # conduction conductance between inner faces [W/m2K]
        self.Uf = [1.0 / (dx[i] / (2 * k[i]) + dx[i + 1] / (2 * k[i + 1]))
                   for i in range(self.n - 1)]
        self.U_out = 1.0 / (dx[-1] / (2 * k[-1]))
        self._half_in = dx[0] / (2 * k[0])

    def U_in(self, h):
        """Total conductance from the gas to the centre of the first cell (convection, radiation + half-cell conduction)"""
        return 1.0 / (1.0 / h + self._half_in)

    def prepare(self, dt):
        """Equivalent x0 = A0 + B0·q0 of this step's wall, seen from the first surface cell

        - q0 [W/m2]: heat flow from the gas into the first cell
        - the gas node uses this equivalent for the wall loss -> same heat flow as the backward Euler update of the wall (step)
        - with the first-cell temperature of the previous step instead, the first cell (1.5 mm), heated almost to the gas
          temperature within one step (60 s), let the gas lose more heat than the wall received
          (5.5 % of the heat release lost in a 2 h test)
        """
        n, dx, rc = self.n, self.dx, self.rc
        b = [0.0] * n
        d = [0.0] * n
        for i in range(n):
            cap = rc[i] * dx[i] / dt
            b[i] = cap
            d[i] = cap * self.T[i]
            if i > 0:
                b[i] += self.Uf[i - 1]
            if i == n - 1:
                b[i] += self.U_out
                d[i] += self.U_out * T_FAR
            else:
                b[i] += self.Uf[i]
        e = [0.0] * n
        e[0] = 1.0
        for i in range(1, n):            # forward elimination (a_i = c_{i-1} = −Uf_{i-1})
            w = -self.Uf[i - 1] / b[i - 1]
            b[i] += w * self.Uf[i - 1]
            d[i] -= w * d[i - 1]
            e[i] -= w * e[i - 1]
        xd, xe = d[n - 1] / b[n - 1], e[n - 1] / b[n - 1]
        for i in range(n - 2, -1, -1):
            xd = (d[i] + self.Uf[i] * xd) / b[i]
            xe = (e[i] + self.Uf[i] * xe) / b[i]
        self._A0, self._B0 = xd, xe

    def q_in(self, Tg, h):
        """Heat flow actually entering the wall in this step [W/m2] for gas Tg and surface coefficient h (after prepare)"""
        U = self.U_in(h)
        return U * (Tg - self._A0) / (1.0 + self._B0 * U)

    def surface_T(self, Tg, h):
        """Surface temperature, needed for radiation (value after this step's update)"""
        return Tg - self.q_in(Tg, h) / h

    def step(self, dt, Tg, h):
        n, dx, rc = self.n, self.dx, self.rc
        a = [0.0] * n
        b = [0.0] * n
        c = [0.0] * n
        d = [0.0] * n
        Uin = self.U_in(h)
        for i in range(n):
            cap = rc[i] * dx[i] / dt
            b[i] = cap
            d[i] = cap * self.T[i]
            if i == 0:
                b[i] += Uin
                d[i] += Uin * Tg
            else:
                a[i] = -self.Uf[i - 1]
                b[i] += self.Uf[i - 1]
            if i == n - 1:
                b[i] += self.U_out
                d[i] += self.U_out * T_FAR
            else:
                c[i] = -self.Uf[i]
                b[i] += self.Uf[i]
        # Thomas
        for i in range(1, n):
            w = a[i] / b[i - 1]
            b[i] -= w * c[i - 1]
            d[i] -= w * d[i - 1]
        x = [0.0] * n
        x[n - 1] = d[n - 1] / b[n - 1]
        for i in range(n - 2, -1, -1):
            x[i] = (d[i] - c[i] * x[i + 1]) / b[i]
        self.T = x
        return Uin * (Tg - x[0]) * self.A      # heat flow into the wall in this step [W]

    def stored(self, Tref):
        return sum(self.rc[i] * self.dx[i] * (self.T[i] - Tref)
                   for i in range(self.n)) * self.A


# ── draught (buoyancy driven, quasi-steady) ──────────────────
def calibrate_A_hot(H_stack, A_in, mdot, T_amb, T_bulk):
    """Effective hot flow area of each form, back-calculated from one CFD inflow point"""
    rho_a = P_ATM / (R_AIR * T_amb)
    rho_g = P_ATM / (R_AIR * T_bulk)
    dp = G * H_stack * (rho_a - rho_g)
    tot = 2.0 * dp / mdot ** 2                       # = Σ K/(ρA²)
    inlet = 1.0 / (C_IN ** 2 * rho_a * A_in ** 2)
    hot = tot - inlet
    if hot <= 0:
        raise ValueError("보정 실패: 화구 저항만으로 CFD 유량을 넘어선다")
    return 1.0 / math.sqrt(hot * rho_g)


def draft(Tg, phi, H_stack, A_in, A_hot, T_amb):
    """Inflow mass flow at the firemouth opening ratio phi [kg/s]"""
    if phi <= 0.0:
        return 0.0
    rho_a = P_ATM / (R_AIR * T_amb)
    rho_g = P_ATM / (R_AIR * Tg)
    dp = G * H_stack * (rho_a - rho_g)
    if dp <= 0.0:
        return 0.0
    res = (1.0 / (C_IN ** 2 * rho_a * (phi * A_in) ** 2)
           + 1.0 / (rho_g * A_hot ** 2))
    return math.sqrt(2.0 * dp / res)


# ── model ────────────────────────────────────────────────────
# - gas nodes connected in flow order
# - at least 2 nodes for the check against the measured firebox–flue difference (300 -> 120 ℃)
# - ware chamber split axially (seg_m of geom.extract) -> which segment reaches firing temperature,
#   i.e. the effective firing volume
def build_nodes(geo):
    """Flow order [(name, [zones...]), ...]; split of the ware chamber taken into account automatically"""
    wk = geo.get("ware_keys", ["ware"])
    if len(wk) == 1:
        return [("comb", ("stoke", "comb")), ("ware", ("ware", "flue"))]
    return ([("comb", ("stoke", "comb"))]
            + [(k, (k,)) for k in wk]
            + [("flue", ("flue",))])


class Ware:
    """Pottery loaded in one segment of the ware chamber — one lumped heat capacity

        mass          m  = ρ (1−ε) V_load,   V_load = LOAD_FRAC × gas volume of the segment
        surface area  A  = 6(1−ε)/dp × V_load        (specific surface of a packed bed)
    - exchanges heat with the gas by convection and radiation, heats up and slows the heating
    - thin vessel walls (~1 cm), small Biot number -> lumped
    """

    def __init__(self, V_gas, T0):
        V_load = LOAD_FRAC * V_gas
        solid = (1.0 - WARE_EPS) * WARE_HOLLOW * V_load
        self.m_cp = WARE_RHO * WARE_CP * solid
        self.A = 6.0 * (1.0 - WARE_EPS) / WARE_DP * V_load
        self.T = T0

    def step(self, dt, Tg, h):
        """One backward Euler step; returns the heat flow from the gas to the pottery [W]"""
        if self.m_cp <= 0.0:
            return 0.0
        c = self.m_cp / dt
        self.T = (c * self.T + h * self.A * Tg) / (c + h * self.A)
        return h * self.A * (Tg - self.T)

    def stored(self, Tref):
        return self.m_cp * (self.T - Tref)


class Kiln:
    def __init__(self, geo, A_hot, h_conv_ref, mdot_ref, T_amb=292.45, eps_rad=EPS_RAD):
        """geo: result of rom.geom.extract(); T_amb default 19.3 ℃

        - 19.3 ℃: mean air temperature during the drying of the kiln (2009-05-12–22), Hong 2011, footnote 2;
          the ambient during firing is not reported, so this is used instead
        - A_hot, h_conv_ref, mdot_ref: steady CFD calibration values, passed by calibrate.build
        """
        self.geo = geo
        self.T_amb = T_amb
        self.eps = eps_rad
        self.H = geo["H_stack"]
        self.A_in = geo["A_in"]
        self.A_hot = A_hot
        self.h_ref = h_conv_ref
        self.mdot_ref = mdot_ref
        self.stacks = dict((z, Stack(a, T_amb))
                           for z, a in geo["zone_area"].items() if a > 0)
        for st in self.stacks.values():
            st.gf = 1.0
        self.nodes = [(nm, [self.stacks[z] for z in zs if z in self.stacks])
                      for nm, zs in build_nodes(geo)]
        # load of each node (ware chamber segments only; no pottery in the firebox or flue)
        vol = geo.get("zone_vol", {})
        self.ware = []
        for nm, zs in build_nodes(geo):
            V = sum(vol.get(z, 0.0) for z in zs if z.startswith("ware"))
            self.ware.append(Ware(V, T_amb))
        # load blocks the line of sight; only the free section (1−LOAD_FRAC) passes axial radiation
        blk = LOAD_FRAC if BLOCK_FRAC is None else BLOCK_FRAC
        self.C_ax = F_RAD_AX * SIGMA * geo["A_cross"] * (1.0 - blk)
        # axial radiation **not between neighbours only**
        # - with neighbours only, end-to-end transfer weakens as 1/N: the same kiln split more finely doubles the
        #   temperature difference (6 segments: 263 ℃ vs 120 measured)
        # - in a tunnel radiation reaches distant segments directly -> exchange between all segments, decaying as 1/(1+(d/D)²)
        #   (view factor from a point to a disc; tail 1.3–1.5 times heavier than between coaxial discs, i.e. towards a smaller difference)
        # - nearest-neighbour weight normalised to 1 -> unsplit case (2 nodes) exactly as before (F_RAD_AX calibration and
        #   comparison with the measurements kept); splitting only adds the long-range terms
        n = len(self.nodes)
        D = math.sqrt(4.0 * geo["A_cross"] / math.pi)      # hydraulic diameter
        dx = geo.get("seg_len") or 1.0
        D = D * RAD_RANGE
        phi1 = 1.0 / (1.0 + (dx / D) ** 2)
        self.rad_w = [[0.0] * n for _ in range(n)]
        for i in range(n):
            for j in range(n):
                if i != j:
                    self.rad_w[i][j] = (1.0 / (1.0 + (abs(i - j) * dx / D) ** 2)) / phi1
        # representative section of each zone = zone volume / zone axial length
        vol = geo.get("zone_vol", {})
        seg = geo.get("seg_len") or 1.0
        axlen = {"stoke": APRON_L, "comb": COMB_L,
                 "flue": FLUE_L}
        A_sec = {}
        for z in self.stacks:
            A_sec[z] = vol.get(z, 0.0) / (seg if z.startswith("ware") else
                                          axlen.get(z, 1.0))
        # G ∝ 1/A -> h ∝ G^0.8 ∝ A^-0.8; wetted-area weighted mean set to 1
        raw = dict((z, (A_sec[z] ** -H_EXP if A_sec[z] > 0 else 1.0))
                   for z in self.stacks)
        wsum = sum(self.stacks[z].A for z in self.stacks)
        avg = sum(raw[z] * self.stacks[z].A for z in self.stacks) / wsum
        self.gfac = dict((z, raw[z] / avg) for z in self.stacks)
        for z, st in self.stacks.items():
            st.gf = self.gfac[z]
        # load sees the local velocity of its own zone (factor of the ware chamber zone, else 1)
        self.ware_gf = []
        for nm, zs in build_nodes(geo):
            wz = [z for z in zs if z.startswith("ware") and z in self.gfac]
            self.ware_gf.append(self.gfac[wz[0]] if wz else 1.0)
        self.T = [T_amb for _ in self.nodes]
        self.mdot = 0.0
        self.t = 0.0

    # -- convective coefficient: extrapolated from the CFD point with Re^0.8 --------
    def h_conv(self, mdot):
        """Kiln-mean forced convection coefficient h_ref (ṁ/ṁ_ref)^0.8, without lower bound

        - value used on each surface: h_surf
        - lower bound applied **after** the zone factor (bound first, then factor, would give 2.0–2.3 W/m2K,
          below the bound, in the ware chamber zones with factors 0.67–0.76)
        """
        if mdot <= 1e-6:
            return 0.0
        return self.h_ref * (mdot / self.mdot_ref) ** H_EXP

    @staticmethod
    def h_surf(hc, gf):
        """Convective coefficient of a zone surface — scaled with the **local mass flux** G = ṁ/A_section, then natural convection lower bound

        - flow rate ṁ alone misses the higher velocity in narrower sections
        - zone factor gf normalised to a wetted-area weighted mean of 1 at the reference condition -> CFD calibration (h_ref) kept
        """
        return max(H_NAT, hc * gf)

    def _h_of(self, st, Tg, hc):
        """Convection + radiation; short iteration, since the surface temperature feeds back on radiation"""
        Ts = st.T[0]
        h = hc
        for _ in range(3):
            hr = self.eps * SIGMA * (Tg * Tg + Ts * Ts) * (Tg + Ts)
            h = hc + hr
            Ts = st.surface_T(Tg, h)
        return h

    def _node_resid(self, T, stacks, Q, Tin, mdot, hc, Tnb, ware=None, wgf=1.0):
        """Node residual: inflow enthalpy + heat release − outflow enthalpy − wall absorption ∓ axial radiation

        - without the axial radiation term the firebox–flue difference at 1,200 ℃ becomes 1.4 times the measured
          (maximum 300 ℃); at these temperatures radiative exchange between the two spaces exceeds convection and advection
        """
        loss = sum(st.q_in(T, self._h_of(st, T, self.h_surf(hc, st.gf))) * st.A
                   for st in stacks)
        # net axial radiation loss; Tnb = (Σ_j w_ij, Σ_j w_ij T_j⁴) folded beforehand, O(1) inside the bisection;
        # negative (= absorption) when hotter neighbours dominate
        wsum, wT4 = Tnb
        qx = self.C_ax * (wsum * T ** 4 - wT4)
        qw = 0.0
        if ware is not None and ware.A > 0.0:
            hw = self.h_surf(hc, wgf) + self.eps * SIGMA * (T * T + ware.T * ware.T) * (T + ware.T)
            # same heat flow as the backward Euler of Ware.step (after this step's rise of the load temperature)
            c = ware.m_cp / self._dt
            qw = hw * ware.A * c / (c + hw * ware.A) * (T - ware.T)
        return Q + mdot * CP_AIR * (Tin - T) - loss - qx - qw

    def _solve_node(self, stacks, Q, Tin, mdot, hc, Tnb, ware=None, wgf=1.0):
        args = (stacks, Q, Tin, mdot, hc, Tnb, ware, wgf)
        lo, hi = self.T_amb, 2600.0
        if self._node_resid(lo, *args) <= 0:
            return lo
        for _ in range(30):
            mid = 0.5 * (lo + hi)
            if self._node_resid(mid, *args) > 0:
                lo = mid
            else:
                hi = mid
        return 0.5 * (lo + hi)

    def _solve_field(self, Q, phi, dt):
        """Flow, node temperatures and axial radiation solved together (converged after 5 outer iterations)"""
        self._dt = dt
        for st in self.stacks.values():
            st.prepare(dt)
        T = list(self.T)
        mdot = self.mdot
        hc = self.h_conv(mdot)
        n = len(self.nodes)
        for _ in range(5):
            Tin = self.T_amb
            for i, (_, stacks) in enumerate(self.nodes):
                q = Q if i == 0 else 0.0
                w = self.rad_w[i]
                nb = (sum(w), sum(w[j] * T[j] ** 4 for j in range(n)))
                T[i] = self._solve_node(stacks, q, Tin, mdot, hc, nb,
                                        self.ware[i], self.ware_gf[i])
                Tin = T[i]
            Tmean = sum(T) / len(T)
            mdot = draft(Tmean, phi, self.H, self.A_in, self.A_hot, self.T_amb)
            hc = self.h_conv(mdot)
        return T, mdot, hc

    def step(self, dt, Q, phi):
        T, mdot, hc = self._solve_field(Q, phi, dt)
        q_wall = 0.0
        q_ware = 0.0
        for i, (_, stacks) in enumerate(self.nodes):
            for st in stacks:
                q_wall += st.step(dt, T[i], self._h_of(st, T[i], self.h_surf(hc, st.gf)))
            w = self.ware[i]
            if w.A > 0.0:
                hw = (self.h_surf(hc, self.ware_gf[i])
                      + self.eps * SIGMA * (T[i] ** 2 + w.T ** 2) * (T[i] + w.T))
                q_ware += w.step(dt, T[i], hw)
        self.T, self.mdot = T, mdot
        self.t += dt
        q_exh = mdot * CP_AIR * (T[-1] - self.T_amb)
        return dict(t=self.t, T_comb=T[0], T_flue=T[-1], dT=T[0] - T[-1],
                    mdot=mdot, Q=Q, phi=phi, q_wall=q_wall, q_exh=q_exh,
                    q_ware=q_ware, h_conv=hc,
                    T_ware=[w.T for w in self.ware])

    # -- save / restore state (rewinding per interval in the inverse problem) ---------
    def save(self):
        return ([list(st.T) for st in self.stacks.values()],
                list(self.T), self.mdot, self.t, [w.T for w in self.ware])

    def restore(self, s):
        for st, T in zip(self.stacks.values(), s[0]):
            st.T = list(T)
        self.T, self.mdot, self.t = list(s[1]), s[2], s[3]
        if len(s) > 4:
            for w, Tw in zip(self.ware, s[4]):
                w.T = Tw

    def stored(self):
        return (sum(st.stored(self.T_amb) for st in self.stacks.values())
                + sum(w.stored(self.T_amb) for w in self.ware))


# ── fuel schedule (measured, Hong 2011) ──────────────────────
LHV_EFF = 14.7e6          # effective lower heating value of pine at 20 % moisture [J/kg]
FUEL_TOTAL = 3600.0       # measured total fuel [kg]


def load_schedule(path, total_kg=FUEL_TOTAL):
    """Stepwise schedule; the heat release of each row holds from its time to the next

    - read as a linear interpolation table, fuel_schedule.csv lets the heat release fall to 0 after 52 h;
      the experiment kept 100–150 kg/h over 53–78 h -> stepwise
    - input rate of the last interval set so that the total equals the measured 3,600 kg
      (footnote 4 of the report gives this interval only as 100–150 kg/h)
    - interval fuel of 54–77 h in Table 4 of the same report used only as a check (S3 Table)
    """
    pts = []
    with open(path) as f:
        for line in f:
            if line.startswith("#") or line.startswith("t_s"):
                continue
            p = line.split(",")
            if len(p) >= 4:
                pts.append([float(p[0]), float(p[3])])
    # last active interval (before heat release 0) rescaled to the total
    last = max(i for i in range(len(pts)) if pts[i][1] > 0)
    fixed = sum(pts[i][1] * (pts[i + 1][0] - pts[i][0]) for i in range(last))
    span = pts[last + 1][0] - pts[last][0]
    pts[last][1] = (total_kg * LHV_EFF - fixed) / span
    return [tuple(p) for p in pts]


def Q_at(pts, t):
    q = pts[0][1]
    for tk, qk in pts:
        if t >= tk:
            q = qk
        else:
            break
    return q
