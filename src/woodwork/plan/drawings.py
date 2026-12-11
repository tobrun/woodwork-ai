"""SVG drawings for the building plan, drawn straight from a Design.

Drawings use world millimetres as SVG user units with z flipped (svg y = -z),
so dimensions in the drawing are exact. Styling comes from CSS classes in the
page template, which keeps them theme-aware.
"""

from __future__ import annotations

import math

from ..parts import Design, Part


def _r(v: float) -> int:
    return int(round(v))


def P(pts) -> str:
    return " ".join(f"{x:.1f},{-z:.1f}" for x, z in pts)


def poly(pts, cls: str) -> str:
    return f'<polygon class="{cls}" points="{P(pts)}"/>'


def polyline(pts, cls: str) -> str:
    return f'<polyline class="{cls}" points="{P(pts)}"/>'


def rect(x0, z0, x1, z1, cls: str) -> str:
    return poly([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], cls)


def line(x0, z0, x1, z1, cls: str = "ln") -> str:
    return f'<line class="{cls}" x1="{x0:.1f}" y1="{-z0:.1f}" x2="{x1:.1f}" y2="{-z1:.1f}"/>'


def text(x, z, s, cls: str = "t", anchor: str = "middle", rot: float = 0) -> str:
    tr = f' transform="rotate({rot:.2f} {x:.1f} {-z:.1f})"' if rot else ""
    return f'<text class="{cls}" x="{x:.1f}" y="{-z:.1f}" text-anchor="{anchor}"{tr}>{s}</text>'


def circle(x, z, r, cls: str) -> str:
    return f'<circle class="{cls}" cx="{x:.1f}" cy="{-z:.1f}" r="{r:.1f}"/>'


def _tick(x, z, s):
    return line(x - s, z - s, x + s, z + s, "dm tk")


DIM_CHAR_W = 21.0  # approximate advance of one dimension digit at the base font size (34)


def hdim(x0, x1, z, zref=None, label=None, fs=1.0, above=True) -> str:
    out = []
    if zref is not None:
        e = 15 if z > zref else -15
        out += [line(x0, zref, x0, z + e, "dm ex"), line(x1, zref, x1, z + e, "dm ex")]
    out += [line(x0, z, x1, z, "dm"), _tick(x0, z, 14 * fs), _tick(x1, z, 14 * fs)]
    lab = label if label is not None else f"{_r(abs(x1 - x0))}"
    zt = z + (14 * fs if above else -44 * fs)
    if abs(x1 - x0) < len(str(lab)) * DIM_CHAR_W * fs + 40 * fs:
        # too narrow to hold its label between the ticks: put it outside, left of the dimension
        out.append(text(min(x0, x1) - 24 * fs, zt, lab, "dt", anchor="end"))
    else:
        out.append(text((x0 + x1) / 2, zt, lab, "dt"))
    return "".join(out)


def vdim(z0, z1, x, xref=None, label=None, fs=1.0, left=True) -> str:
    out = []
    if xref is not None:
        e = 15 if x > xref else -15
        out += [line(xref, z0, x + e, z0, "dm ex"), line(xref, z1, x + e, z1, "dm ex")]
    out += [line(x, z0, x, z1, "dm"), _tick(x, z0, 14 * fs), _tick(x, z1, 14 * fs)]
    lab = label if label is not None else f"{_r(abs(z1 - z0))}"
    out.append(text(x + (-14 * fs if left else 40 * fs), (z0 + z1) / 2, lab, "dt", rot=-90))
    return "".join(out)


def svg(vb, body: str, cls: str = "dwg", style: str = "") -> str:
    x, y, w, h = vb
    return (
        f'<svg class="{cls}" viewBox="{x:.0f} {y:.0f} {w:.0f} {h:.0f}" role="img" '
        f'preserveAspectRatio="xMidYMid meet" style="{style}">{body}</svg>'
    )


def _centroid(pts) -> tuple[float, float]:
    xs, zs = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2


def _ceiling(design: Design, x0: float, x1: float) -> str:
    """Ceiling line, only where it was measured (never extrapolated past the profile)."""
    prof = design.spec.ceiling
    x0, x1 = max(x0, prof[0][0]), min(x1, prof[-1][0])
    pts = [
        (x0, _ceil_at(design, x0)),
        *[(x, z) for x, z in design.spec.ceiling if x0 < x < x1],
        (x1, _ceil_at(design, x1)),
    ]
    return polyline(pts, "ceil")


def _ceil_at(design: Design, x: float) -> float:
    return design.top(x) + design.spec.top_clearance


def _slope_labels(design: Design) -> str:
    out = []
    pts = design.top.polyline(0, design.spec.width)
    for (x0, z0), (x1, z1) in zip(pts, pts[1:], strict=False):
        if abs(z1 - z0) < 1:
            continue
        ang = math.degrees(math.atan2(z1 - z0, x1 - x0))
        xm = x0 + (x1 - x0) * 0.4
        out.append(text(xm, design.top(xm) + 70, f"{abs(ang):.1f}°", "dt", rot=-ang))
    return "".join(out)


def _hw_boxes(design: Design, kind: str):
    for h in design.hardware:
        if h.kind == kind and h.geometry:
            yield h.geometry


def _max_h(design: Design) -> float:
    return max(z for _, z in design.top.polyline(0, design.spec.width)) + design.spec.top_clearance


# ---------------------------------------------------------------------------
def elevation_closed(design: Design) -> str:
    s = design.spec
    W, T, P = s.width, s.t, s.plinth_height
    H = _max_h(design)
    b = [
        _ceiling(design, -250, W + 250),
        text(
            -240,
            _ceil_at(design, -250) + 30,
            "ceiling" + (" (estimated)" if s.ceiling_estimated else ""),
            "note",
            "start",
        ),
        line(-250, 0, W + 250, 0, "floor"),
    ]
    if P > 0:
        b += [rect(0, 0, T, P, "carc"), rect(W - T, 0, W, P, "carc"), rect(T, 0, W - T, P, "plinth")]
    for p in design.parts:
        if p.group != "fronts":
            continue
        b.append(poly(p.profile, "door"))
        cx, cz = _centroid(p.profile)
        if p.meta.get("kind") == "door":
            xs = [q[0] for q in p.profile]
            zs = [q[1] for q in p.profile]
            xa, xb, z0 = min(xs), max(xs), min(zs)
            ha = max(q[1] for q in p.profile if abs(q[0] - xa) < 0.1)
            hb = max(q[1] for q in p.profile if abs(q[0] - xb) < 0.1)
            if p.meta["hinge"] == "L":
                mid = (z0 + ha) / 2
                b += [line(xb, z0, xa, mid, "swing"), line(xb, hb, xa, mid, "swing")]
            else:
                mid = (z0 + hb) / 2
                b += [line(xa, z0, xb, mid, "swing"), line(xa, ha, xb, mid, "swing")]
            b.append(text(cx, min(cz + 250, (z0 + min(ha, hb)) / 2 + 250), p.cut_id, "tag"))
        else:
            b.append(text(cx, cz - 40, p.cut_id, "tag sm"))
    for g in _hw_boxes(design, "handle"):
        (x0, _, z0), (x1, _, z1) = g["min"], g["max"]
        b.append(rect(x0, z0, x1, z1, "hdl"))
    edges = [0.0, *s.partition_centers(), W]
    door_edges = sorted(
        {
            round(x, 3)
            for c, (x0, x1) in zip(s.columns, zip(edges, edges[1:], strict=False), strict=False)
            for x in [x0 + (x1 - x0) * k / max(1, c.doors) for k in range(max(1, c.doors) + 1)]
        }
    )
    for x0, x1 in zip(door_edges, door_edges[1:], strict=False):
        b.append(hdim(x0, x1, -150, 0))
    b.append(hdim(0, W, -290, 0))
    for xb in design.top.breaks(0, W):
        b.append(
            hdim(0, xb, H + 120, design.top(xb), f"{_r(xb)} (slope{' est.' if s.ceiling_estimated else ''})")
        )
    b.append(vdim(0, design.top(0), -170, 0))
    if abs(design.top(W) - design.top(0)) > 0.5:  # a second height only when the top is not level
        b.append(vdim(0, design.top(W), W + 110, W, left=False))
    if P > 0:
        b.append(vdim(0, P, -60, 0, fs=0.8))
    off = 0
    for ci, col in enumerate(s.columns):
        if col.drawers:
            zt = col.drawers.top + T / 2
            fh = (zt - P - col.drawers.count * s.door_gap) / col.drawers.count
            b.append(
                vdim(
                    P, zt, W + 260 + off, edges[ci + 1], f"{col.drawers.count} × {fh:.0f} + gaps", left=False
                )
            )
            off += 130
    b.append(_slope_labels(design))
    return svg((-420, -(H + 260), W + 900 + off, H + 260 + 420), "".join(b))


def elevation_open(design: Design) -> str:
    s = design.spec
    W, T, P = s.width, s.t, s.plinth_height
    H = _max_h(design)
    b = [_ceiling(design, -250, W + 250), line(-250, 0, W + 250, 0, "floor")]
    for p in design.parts:
        if p.group == "back":
            b.append(poly(p.profile, "back"))
    for p in design.parts:
        if p.uid == "plinth_front":
            b.append(poly(p.profile, "plinth"))
    for p in design.parts:
        if p.group == "carcass":
            b.append(poly(p.profile, "carc"))
    for p in design.parts:
        if p.group == "shelves":
            b.append(poly(p.profile, "carc" if p.meta.get("fixed") else "carc adj"))
            xs = [q[0] for q in p.profile]
            zt = max(q[1] for q in p.profile)
            b.append(text(max(xs) - 12, zt + 14, f"▽ {_r(zt)}", "lvl", "end"))
    for g in _hw_boxes(design, "rail"):
        a, c, d = g["a"], g["b"], g["d"]
        b.append(rect(a[0] - 5, a[2] - d / 2, c[0] + 5, a[2] + d / 2, "rail"))
        b.append(text((a[0] + c[0]) / 2, a[2] - 50, f"rail Ø{d:g} · {a[2]:g}", "lvl"))
    for info, col in zip(design.columns, s.columns, strict=False):
        a, c = info["x"]
        if info["drawers"]:
            for k, box in enumerate(info["drawers"]["boxes"]):
                xa, xb = box["x"]
                b.append(rect(xa, box["z0"], xb, box["z0"] + box["height"], "drw"))
                b.append(text((xa + xb) / 2, box["z0"] + box["height"] / 2 - 8, f"drawer {k + 1}", "lvl"))
        # clear-height labels in tall gaps
        levels = [(P, s.bottom_top)] + [(sh["z"], sh["z"] + T) for sh in info["shelves"]]
        levels.sort()
        tops = [t for _, t in levels]
        unders = [u for u, _ in levels[1:]] + [min(design.under(a), design.under(c))]
        for t0, u1 in zip(tops, unders, strict=False):
            if info["drawers"] and t0 < info["drawers"]["top"]:
                continue
            gap = u1 - t0
            if gap < 230:
                continue
            rails = [r for r in info["rails"] if t0 < r["z"] < u1]
            xm = (a + c) / 2
            zm = t0 + min(gap, max(gap * 0.45, 160))
            if rails:
                drop = min(r["z"] for r in rails) - t0
                b.append(text(xm, zm, "hanging", "zone sm"))
                b.append(text(xm, zm - 60, f"{_r(drop)} clear", "lvl"))
            elif gap > 300:
                b.append(text(xm, zm, f"{_r(gap)} clear", "lvl"))
        b.append(text((a + c) / 2, -410, f"{col.id} · {col.use}" if col.use else col.id, "tag sm"))
    for info in design.columns:
        a, c = info["x"]
        b.append(hdim(a, c, -150, s.bottom_top))
    b.append(hdim(0, W, -290, 0))
    b.append(vdim(0, design.top(0), -170, 0))
    if abs(design.top(W) - design.top(0)) > 0.5:  # a second height only when the top is not level
        b.append(vdim(0, design.top(W), W + 110, W, left=False))
    return svg((-420, -(H + 160), W + 820, H + 160 + 500), "".join(b))


def section(design: Design) -> tuple[str, str, dict]:
    """Section through the first column with a rail (else the first column)."""
    s = design.spec
    T, P, TB, TF = s.t, s.plinth_height, s.t_back, s.t_front
    D, DC = s.depth, s.carcass_depth
    ci = next((i for i, c in enumerate(design.columns) if c["rails"]), 0)
    info = design.columns[ci]
    col = s.columns[ci]
    xc = sum(info["x"]) / 2
    H = design.top(xc)
    CF = D - DC  # carcass front measured from door face
    WALL = D
    b = [
        rect(WALL, -20, WALL + 120, H + 80, "wall"),
        line(-200, 0, WALL + 120, 0, "floor"),
        line(-200, H + s.top_clearance, WALL, H + s.top_clearance, "ceil"),
        rect(CF, 0, WALL, H, "outl"),
        rect(CF, H - T, WALL, H, "cut"),
        rect(CF, P, WALL, s.bottom_top, "cut"),
        rect(WALL - TB, s.bottom_top - s.back_rebate, WALL, H - T + s.back_rebate, "cut"),
    ]
    if P > 0:
        b += [
            rect(CF + s.plinth_setback, 0, CF + s.plinth_setback + T, P, "cut"),
            rect(WALL - T, 0, WALL, P, "cut"),
        ]
    zdoor0 = (col.drawers.top + T / 2 if col.drawers else P) + s.door_gap / 2
    if col.doors:
        b.append(rect(0, zdoor0, TF, H - s.door_gap / 2, "cutdoor"))
    shelf_top = None
    for sh in info["shelves"]:
        b.append(rect(CF + sh["setback"], sh["z"], WALL - TB, sh["z"] + T, "cut"))
        shelf_top = sh["z"] + T
    rail = info["rails"][-1] if info["rails"] else None
    rc = CF + s.inner_depth / 2
    if rail:
        b.append(circle(rc, rail["z"], rail["d"] / 2, "rail"))
        b.append(text(rc, rail["z"] - 60, "rail", "lvl"))
    b.append(text(WALL + 60, H / 2, "wall", "note", rot=-90))
    b += [hdim(0, TF, -110, 0, fs=0.8), hdim(CF, WALL, -110, 0), hdim(0, WALL, -230, 0)]
    if info["shelves"]:
        sh = info["shelves"][-1]
        b.append(
            hdim(
                CF + sh["setback"],
                WALL - TB,
                sh["z"] + T + 90,
                sh["z"] + T,
                f"{_r(s.inner_depth - sh['setback'])} shelf",
            )
        )
    if rail:
        b.append(hdim(CF, rc, rail["z"] - 220, rail["z"], f"{_r(s.inner_depth / 2)}"))
    if P > 0:
        b += [
            hdim(CF, CF + s.plinth_setback, 170, P, f"{s.plinth_setback:g}", fs=0.7),
            vdim(0, P, WALL + 190, WALL, left=False, fs=0.8),
        ]
    b.append(vdim(0, H, -150, 0))
    xo = WALL + 300
    if rail:
        b.append(vdim(0, rail["z"], xo, rc, f"{rail['z']:g} rail", left=False))
        xo += 110
    if shelf_top:
        b.append(vdim(0, shelf_top, xo, WALL - TB, f"{_r(shelf_top)}", left=False))
    layers = {
        "door": TF,
        "gap": s.hinge_gap,
        "carcass": DC,
        "total": D,
        "inner": s.inner_depth,
        "rail": s.inner_depth / 2 if rail else None,
    }
    return svg((-320, -(H + 120), D + 820, H + 120 + 340), "".join(b), "dwg narrow"), col.id, layers


PART_SCALE = 0.17  # px per mm
PART_FS = 1.9


def part_drawing(part: Part, slope_deg: float) -> str:
    out = part.outline
    w = max(p[0] for p in out)
    hl, hr = part.edge_heights()
    F = PART_FS
    b = [
        poly(out, "door"),
        hdim(0, w, -90, 0, fs=F, above=False),
        vdim(0, hl, -90, 0, fs=F),
        vdim(0, hr, w + 90, w, left=False, fs=F),
    ]
    top_pts = sorted([p for p in out if p[1] > 1], key=lambda p: p[0])
    for p in top_pts:
        if 0.5 < p[0] < w - 0.5:
            b.append(hdim(0, p[0], max(hl, hr) + 80, p[1], f"{_r(p[0])}", fs=F))
    hinge = part.meta.get("hinge")
    if hinge:
        if hinge == "L":
            b += [line(w, 0, 0, hl / 2, "swing"), line(w, hr, 0, hl / 2, "swing")]
        else:
            b += [line(0, 0, w, hr / 2, "swing"), line(0, hl, w, hr / 2, "swing")]
    for op in part.ops:
        if op.kind == "hole" and op.purpose == "hinge cup":
            b.append(circle(op.u, op.v, op.d / 2, "cup"))
    if slope_deg > 0.1 and abs(hl - hr) > 1:
        ang = math.degrees(math.atan2(hr - hl, w))
        b.append(text(w * 0.6, (hl + hr) / 2 + 80, f"{slope_deg:.1f}°", "dt", rot=-ang))
    pad_l, pad_r, pad_t, pad_b = 240, 300, 230, 230
    H = max(hl, hr)
    vb = (-pad_l, -(H + pad_t), w + pad_l + pad_r, H + pad_t + pad_b)
    return svg(vb, "".join(b), "part", f"width:{vb[2] * PART_SCALE:.0f}px")
