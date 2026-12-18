#!/usr/bin/env python3
"""
Temperature colour scales of the panels of Fig 6 and Fig 8

    rainbow(f)   0..1 -> RGB  (default)
    inferno(f)   0..1 -> RGB  (PALETTE=inferno)
    jet(f)       0..1 -> RGB  (PALETTE=jet) — same colours as ParaView 'Jet' in Fig 3 (used in the article)
"""

# RGBPoints of the ParaView 5.10 'Jet' preset (read with lut.ApplyPreset("Jet") in pvbatch of this environment,
# normalised to 0..1, linear interpolation in RGB); same colours in the CFD sections of Fig 3 and in Fig 6 and Fig 8 -> one legend
_JET = [(0.0, (0.0, 0.0, 0.5625)), (0.111111, (0.0, 0.0, 1.0)), (0.36508, (0.0, 1.0, 1.0)),
        (0.492063, (0.5, 1.0, 0.5)), (0.619047, (1.0, 1.0, 0.0)), (0.873016, (1.0, 0.0, 0.0)),
        (1.0, (0.5, 0.0, 0.0))]


def jet(f):
    """0..1 -> RGB (ParaView Jet)"""
    f = max(0.0, min(1.0, f))
    for i in range(1, len(_JET)):
        x1, c1 = _JET[i - 1]
        x2, c2 = _JET[i]
        if f <= x2:
            t = (f - x1) / (x2 - x1)
            return tuple(int(round(255 * (c1[k] + t * (c2[k] - c1[k])))) for k in range(3))
    return tuple(int(round(255 * c)) for c in _JET[-1][1])


def rainbow(f):
    """0..1 -> RGB; blue -> cyan -> green -> yellow -> red

    - larger colour change than inferno over a narrow temperature range -> isotherms stand out
    """
    stops = [(0.00, (0, 0, 140)), (0.12, (0, 0, 255)), (0.30, (0, 200, 255)),
             (0.50, (0, 220, 60)), (0.68, (255, 240, 0)), (0.85, (255, 120, 0)),
             (1.00, (170, 0, 0))]
    f = max(0.0, min(1.0, f))
    for i in range(1, len(stops)):
        x1, c1 = stops[i - 1]
        x2, c2 = stops[i]
        if f <= x2:
            t = (f - x1) / (x2 - x1)
            return tuple(int(c1[k] + t * (c2[k] - c1[k])) for k in range(3))
    return stops[-1][1]


def inferno(f):
    """0..1 -> RGB; ramp in which the hottest parts do not vanish on a white background (black -> yellow)"""
    stops = [(0.00, (12, 8, 38)), (0.15, (60, 15, 85)), (0.30, (114, 31, 96)),
             (0.50, (168, 46, 80)), (0.68, (213, 80, 46)), (0.84, (243, 137, 22)),
             (0.94, (250, 195, 44)), (1.00, (252, 254, 164))]
    f = max(0.0, min(1.0, f))
    for i in range(1, len(stops)):
        x1, c1 = stops[i - 1]
        x2, c2 = stops[i]
        if f <= x2:
            t = (f - x1) / (x2 - x1)
            return tuple(int(c1[k] + t * (c2[k] - c1[k])) for k in range(3))
    return stops[-1][1]
