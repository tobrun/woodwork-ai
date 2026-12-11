"""Building plan for the bathroom vanity and mirror cabinet.

    uv run python projects/badkamer-spiegelkast/plan.py --rev A

Reads out/panels.json (written by model.py) and writes out/plan/index.html (the carpenter's plan)
and out/plan/panels.html (machining sheet per panel). The page, cut list, shaped parts, hardware
and panel sheets come from woodwork.plan.freeform; this file only adds what is specific to this
room: the dimensioned elevations, the section, the site checks and the construction notes.
Everything is drawn from the exported panels: no dimension of the design is repeated here.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
from types import SimpleNamespace

from woodwork.plan import freeform
from woodwork.plan.drawings import circle, hdim, line, poly, polyline, rect, svg, text, vdim
from woodwork.plan.freeform import Drawing, E, cut_span, front, is_

OUT = Path(__file__).resolve().parent / "out"

GROUPS = [
    ("Vanity carcass and worktop", ["V", "W"]),
    ("Drawers", ["F", "DL", "DU"]),
    ("Mirror cabinet", ["M", "H", "L"]),
    ("Mirror doors", ["D", "G"]),
]
SHAPED = ["D4", "M9", "V3", "DU3"]  # outlines worth a drawing; bevel-only boards are described in their notes


# --- drawings ----------------------------------------------------------------------------------
def room(site, x_left: float) -> tuple[str, float]:
    """Wall, door opening, roof line, floor and bath. Returns the drawing and where the flat ceiling starts."""
    L, knee, ceil = site["wall_len"], site["knee_h"], site["ceiling"]
    tan = math.tan(math.radians(site["roof_deg"]))
    x_flat = L - (ceil - knee) / tan
    b = [
        poly([(x_left, 0), (L, 0), (L, knee), (x_flat, ceil), (x_left, ceil)], "wall"),
        poly([(x_left, 0), (0, 0), (0, 2100), (x_left, 2100)], "void"),
        text(x_left / 2, 1050, "DOOR", "zone sm"),
        polyline([(x_left, ceil), (x_flat, ceil), (L, knee), (L, 0)], "ceil"),
        line(x_left, 0, L + 60, 0, "floor"),
        rect(L - site["bath_w"], 0, L, 560, "void"),
        text(L - site["bath_w"] / 2, 260, "BATH", "zone sm"),
    ]
    return "".join(b), x_flat


# --- drawing 01: front, closed ------------------------------------------------------------------
def elevation_closed(d, site, panels) -> str:
    L = site["wall_len"]
    xl = -420.0
    base, _ = room(site, xl)
    b = [base]
    sx0, sx1, sz0, sz1 = site["switch"]
    b += [rect(sx0, sz0, sx1, sz1, "void"), text((sx0 + sx1) / 2, sz0 - 40, "switches", "lvl")]
    for p in panels:
        if is_(p, "W"):
            b.append(poly(front(p), "cut"))
        elif is_(p, "F"):
            pts = front(p)
            b.append(poly(pts, "door"))
            cx, zt = (p.lo[0] + p.hi[0]) / 2, p.hi[2]
            hs = [o for o in p.ops if o.purpose == "handle"]
            span = max(o.u for o in hs) - min(o.u for o in hs)
            b.append(rect(cx - span / 2 - 14, zt - 51, cx + span / 2 + 14, zt - 39, "hdl"))
    for cx, _ in site["bowls"]:
        r, wz = site["bowl_d"] / 2, d.worktop_top
        b.append(
            poly([(cx - r * 0.72, wz), (cx + r * 0.72, wz), (cx + r, wz + 130), (cx - r, wz + 130)], "void")
        )
    doors = sorted((p for p in panels if is_(p, "G")), key=lambda p: p.lo[0])
    for p, side in zip(doors, d.hinge_sides, strict=True):
        pts = front(p)
        b.append(poly(pts, "mirror"))
        x0, x1 = p.lo[0], p.hi[0]
        zl = max(z for x, z in pts if abs(x - x0) < 0.5)
        zr = max(z for x, z in pts if abs(x - x1) < 0.5)
        z0 = p.lo[2]
        if side == "L":
            b += [line(x1, z0, x0, (z0 + zl) / 2, "swing"), line(x1, zr, x0, (z0 + zl) / 2, "swing")]
        else:
            b += [line(x0, z0, x1, (z0 + zr) / 2, "swing"), line(x0, zl, x1, (z0 + zr) / 2, "swing")]
    # dimensions
    vx0, vx1 = d.vanity_x
    b += [
        hdim(0, vx0, -110, 0, above=False),
        hdim(vx0, vx1, -110, 0, above=False),
        hdim(vx1, L, -110, 0, above=False),
    ]
    zs = [0, d.carcass_z[0], d.worktop_top, d.door_z0, d.mirror_z[1]]
    for z0, z1 in zip(zs, zs[1:], strict=False):
        b.append(vdim(z0, z1, xl - 60, None))
    for z in zs[1:]:
        b.append(line(xl - 75, z, min(vx0, d.mirror_x[0]), z, "dm ex"))
    b.append(vdim(0, d.mirror_z[1], xl - 190, None))
    zt = d.mirror_z[1] + 110
    for p in doors:
        b.append(hdim(p.lo[0], p.hi[0], zt, d.mirror_z[1] + 10))
    b.append(hdim(0, d.slope_x, zt + 130, None, label=f"{d.slope_x:.0f} to the start of the slope"))
    b.append(line(d.slope_x, d.mirror_z[1], d.slope_x, zt + 145, "dm ex"))
    b.append(line(0, 2100, 0, zt + 145, "dm ex"))
    xr = vx1 + 150
    b.append(vdim(d.door_z0, d.mirror_top_end, xr, vx1, left=False))
    b.append(vdim(0, d.carcass_z[0] + (d.worktop_top - d.carcass_z[0]), L + 130, L, left=False))
    ang = site["roof_deg"]
    xm = (d.slope_x + L) / 2 + 190
    zm = site["knee_h"] + (L - xm) * math.tan(math.radians(ang)) + 70
    b.append(text(xm, zm, f"roof {ang:.1f}° · cabinet stays {d.roof_clear:.0f} below", "note", rot=ang))
    vb = (xl - 320, -(site["ceiling"] + 60), L - xl + 620, site["ceiling"] + 300)
    return svg(vb, "".join(b))


# --- drawing 02: front, fronts removed ---------------------------------------------------------------
def elevation_open(d, site, panels) -> str:
    L = site["wall_len"]
    xl = -420.0
    base, _ = room(site, xl)
    b = [base]
    order = (
        ("M9",),
        ("V4", "V6", "V7", "H"),
        ("V1", "V2", "V3", "V5", "M1", "M2", "M3", "M4", "M5", "M6", "M7"),
        ("L",),
    )
    cls = ("back", "rail", "carc", "carc adj")
    for ids, c in zip(order, cls, strict=True):
        for p in panels:
            if any(p.cut_id == i or (len(i) == 1 and is_(p, i)) for i in ids):
                b.append(poly(front(p), c))
    for p in panels:
        if is_(p, "W"):
            b.append(poly(front(p), "cut"))
    # drawer boxes, as one dashed outline each
    boxes: dict[str, list] = {}
    for p in panels:
        if is_(p, "DL", "DU"):
            boxes.setdefault(" ".join(p.name.split()[1:3]), []).append(p)
    for ps in boxes.values():
        b.append(
            rect(
                min(p.lo[0] for p in ps),
                min(p.lo[2] for p in ps),
                max(p.hi[0] for p in ps),
                max(p.hi[2] for p in ps),
                "box",
            )
        )
    # site: pipes, light point, switches
    (sx, sz), (wx, wz) = site["pipes"]["supply"], site["pipes"]["waste"]
    b += [circle(sx, sz, 16, "pipe"), circle(wx, wz, 26, "pipe")]
    lx, lz = site["light"]
    b.append(circle(lx, lz, 15, "pipe"))
    sx0, sx1, sz0, sz1 = site["switch"]
    b.append(rect(sx0, sz0, sx1, sz1, "void"))
    # inner widths
    for ids, z in ((("V1", "V3"), d.carcass_z[0] + 150), (("M1", "M4", "M5", "M6"), d.mirror_z[0] + 110)):
        ups = sorted((p for p in panels if p.cut_id in ids), key=lambda p: p.lo[0])
        for a, c in zip(ups, ups[1:], strict=False):
            b.append(hdim(a.hi[0], c.lo[0], z, None, label=f"{c.lo[0] - a.hi[0]:.0f}"))
    # shelf levels
    for p in panels:
        if is_(p, "L"):
            b.append(text((p.lo[0] + p.hi[0]) / 2, p.hi[2] + 12, f"▽ {p.hi[2]:.0f}", "lvl"))
    vx0, vx1 = d.vanity_x
    b += [
        hdim(0, sx, -110, sz, above=False, label=f"{sx:.0f} · supply at {sz:.0f} high"),
        hdim(0, wx, -210, wz, above=False, label=f"{wx:.0f} · waste at {wz:.0f} high"),
        hdim(0, lx, -310, lz, above=False, label=f"{lx:.0f} · light point at {lz:.0f} high"),
    ]
    b.append(hdim(vx0, vx1, -110 - 300, None, above=False))
    zs = [0, d.carcass_z[0], d.carcass_z[1], d.mirror_z[0], d.mirror_z[1]]
    for z0, z1 in zip(zs, zs[1:], strict=False):
        b.append(vdim(z0, z1, xl - 60, None))
    for z in zs[1:]:
        b.append(line(xl - 75, z, vx0, z, "dm ex"))
    hz0, hz1 = d.hang_z
    b.append(text(d.mirror_x[0] + 30, hz0 - 34, f"rail {hz0:.0f}-{hz1:.0f}", "lvl", anchor="start"))
    b.append(vdim(d.mirror_z[0], d.mirror_top_end, vx1 + 150, vx1, left=False))
    vb = (xl - 320, -(site["ceiling"] + 60), L - xl + 620, site["ceiling"] + 560)
    return svg(vb, "".join(b))


# --- drawing 03: section ----------------------------------------------------------------------------
def section(d, site, panels, x_sec: float) -> str:
    b = [rect(0, 0, 110, 2260, "wall"), line(-900, 0, 110, 0, "floor")]
    for p in panels:
        span = cut_span(p, x_sec)
        if span is None:
            continue
        y0, y1 = span
        c = "cut"
        if is_(p, "G"):
            c = "mirror"
        elif is_(p, "F", "D"):
            c = "cutdoor"
        elif is_(p, "DL", "DU"):
            c = "drw"
        elif is_(p, "L"):
            c = "carc adj"
        b.append(rect(y0, p.lo[2], y1, p.hi[2], c))
    # bowl, trap and tap, schematic
    r, wz, by = site["bowl_d"] / 2, d.worktop_top, d.bowl_y
    b.append(poly([(by - r * 0.72, wz), (by + r * 0.72, wz), (by + r, wz + 130), (by - r, wz + 130)], "void"))
    wy, wzz = 0, site["pipes"]["waste"][1]
    b.append(polyline([(by, wz), (by, wzz + 40), (wy, wzz)], "site"))
    b.append(circle(-6, wzz, 22, "pipe"))
    b.append(text(by, wzz - 50, "flat trap", "lvl"))
    b.append(rect(site["tap_y"] - 20, wz, site["tap_y"] + 20, wz + 290, "void"))
    # dimensions
    vd, md = d.vanity_depth, d.mirror_depth
    b += [hdim(-vd, 0, d.carcass_z[0] - 110, d.carcass_z[0], above=False)]
    b += [
        hdim(
            -vd + (vd - d.carcass_depth),
            -vd + (vd - d.carcass_depth) + d.runner,
            d.carcass_z[0] - 230,
            None,
            above=False,
            label=f"box {d.runner:.0f}",
        )
    ]
    b += [hdim(-md, 0, d.mirror_z[1] + 90, d.mirror_z[1])]
    zs = [0, d.carcass_z[0], d.worktop_top, d.door_z0, d.mirror_z[1]]
    for z0, z1 in zip(zs, zs[1:], strict=False):
        b.append(vdim(z0, z1, -vd - 160, None))
    for z in zs[1:]:
        b.append(line(-vd - 175, z, -vd if z <= d.worktop_top else -md, z, "dm ex"))
    b.append(text(by, wz + 150, "bowl, about 130 high", "lvl"))
    return svg((-vd - 330, -(d.mirror_z[1] + 200), vd + 480, d.mirror_z[1] + 480), "".join(b), "dwg sec")


# --- texts ---------------------------------------------------------------------------------------
def texts(d, site, panels) -> tuple[list[str], list[str]]:
    """The site checks (HTML) and the construction notes (plain text)."""
    vx1 = d.vanity_x[1]
    L = site["wall_len"]
    biggest = max(panels, key=lambda p: p.size[0] * p.size[1])
    (sx, sz), (wx, wz) = site["pipes"]["supply"], site["pipes"]["waste"]
    lx, lz = site["light"]
    checks = [
        f"<b>Floor level.</b> Every height on the site sketch was measured from the bare screed. The plan "
        f"sets the worktop at {d.worktop_top:.0f} and the mirror doors from {d.door_z0:.0f} above that same level. "
        "Agree the finished floor build-up first and hang both pieces from the finished floor.",
        f"<b>Roof slope.</b> The plan uses a pitch of {site['roof_deg']:.1f}° and a knee wall of {site['knee_h']:.0f} "
        f"in the corner, which puts the start of the slope at {d.slope_x:.0f} from the door opening for a cabinet top at "
        f"{d.mirror_z[1]:.0f}. Measure the roof line at the wall and again {d.mirror_depth:.0f} out from it. "
        "Make a hardboard template of the sloped end before cutting the back, the sloped door and its mirror.",
        f"<b>Bath.</b> The vanity and the mirror cabinet end at {vx1:.0f} from the door opening, which assumes a bath of "
        f"{site['bath_w']:.0f} against the knee wall ({L:.0f} wall length). Check the real edge of the bath including "
        "tiles, and leave a joint for sealant.",
        f"<b>Pipes.</b> Supply at {sz:.0f} high and {sx:.0f} from the door opening, waste at {wz:.0f} high and {wx:.0f}. "
        "The sketch gives one distance for the two supply pipes; check both. They must come out between the left top "
        "rail and the partition, above the bottom rail. The waste is high: both bowls need a flat, space-saving trap.",
        f"<b>Switches.</b> The switch plate is centred at {(site['switch'][2] + site['switch'][3]) / 2:.0f}. Its top edge "
        f"must stay below the mirror doors at {d.door_z0:.0f}. Its position along the wall was estimated from a photo.",
        f"<b>Light point.</b> The cable comes out of the wall at {lz:.0f} high, {lx:.0f} from the door opening, inside the "
        "mirror cabinet above the hanging rail. Check the position before drilling the back. Have the electrician "
        "confirm that the light fitting and driver suit the bathroom zone.",
        "<b>Wall.</b> The vanity hangs from four rails with Ø8 frame anchors. Check what the wall is made of and "
        "choose the anchors to match. The worktop, two bowls and full drawers are heavy.",
        "<b>Bowls and taps.</b> The holes in the worktop assume round vessel bowls of "
        f"{site['bowl_d']:.0f} with the tap behind them. Confirm against the products that were bought before cutting.",
        f"<b>Access.</b> The largest panel is {biggest.size[0]:.0f} × {biggest.size[1]:.0f} ({E(biggest.label.lower())}). "
        "The mirror cabinet is best carried up assembled without its doors.",
    ]
    notes = [
        "All board parts in 18 mm moisture-resistant MDF are lacquered on every face and edge, including the edges "
        "of holes and cutouts, before assembly of the fronts and after dry-fitting the carcass.",
        "Vanity carcass: glue and dowel the bottom between the sides, stand the partition on the bottom, then fit the "
        "bottom rails, the front stretchers and the two top rails. Check for square on the diagonals.",
        "The vanity has no back. Screw the rails to the wall through the Ø8 holes. The left top rail stops short of "
        "the pipes and its free end is carried by its anchors. The right top rail ends free at the partition cutout; "
        "tie both to the worktop with angle brackets.",
        "Worktop: solid oak moves with the seasons. Do not glue it. Screw it from below through the oversize holes in "
        "the front stretchers with washers, and hold the back edge with slotted angle brackets. Seal the wall joint "
        "with sanitary sealant.",
        "Drawers: boxes in 15 mm birch plywood, Ø6 dowels, the 8 mm bottom slides into the groove from the back and is "
        "screwed up into the back. The upper drawers have a U-shaped cutout around the trap, lined with three cheeks. "
        "Side-mounted full-extension runners need 12.75 mm per side.",
        "Drawer fronts are screwed on from inside the box through the Ø4.5 holes. Set the gaps to "
        f"{d.gap:.0f} mm all round before tightening.",
        "Mirror cabinet: bottom and top between the sides, the two inner partitions between bottom and top. The "
        "partition at the slope runs up to the top face and has its outer top corner chamfered to the roof line.",
        "The sloped top is cut plumb at both ends. Glue and screw it to the partition (screws through the partition) "
        "and onto the bevelled top edge of the right side. Fit the back last; it squares the cabinet.",
        "Hang the mirror cabinet on the three hanging rails with Ø8 anchors through rail and back, plus two screws "
        "through the back in the sloped bay. Lead the light cable through the Ø30 hole in the back first.",
        "Mirror doors: 18 mm MDF with a 4 mm mirror glued on the face with neutral mirror adhesive. They hang "
        f"{d.mirror_z[0] - d.door_z0:.0f} mm below the carcass as a finger grip. Door 1 has full-overlay hinges, the "
        "others half-overlay. The sloped door hinges on its high side.",
        "Order the mirrors from the glazier from the door outlines in the DXF files, with polished edges, after the "
        "doors have been test-fitted.",
    ]
    return checks, notes


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rev", default="A")
    args = ap.parse_args()
    model = freeform.load(OUT)
    d, site, panels = SimpleNamespace(**model.meta["dims"]), model.meta["site"], model.panels
    freeform.cut_rows(panels)  # sets the shared label of every panel, used in the drawings
    checks, notes = texts(d, site, panels)
    depth_rows = "".join(
        f"<tr><td>{E(k)}</td><td class='n'>{v:g}</td></tr>"
        for k, v in (
            ("Vanity: drawer front", 18),
            ("Vanity: gap", d.vanity_depth - d.carcass_depth - 18),
            ("Vanity: carcass", d.carcass_depth),
            ("of which drawer box", d.runner),
            (
                "of which service void and rail",
                d.carcass_depth - d.runner + (d.vanity_depth - d.carcass_depth - 18),
            ),
            ("Vanity overall", d.vanity_depth),
            ("Mirror cabinet: mirror", 4),
            ("Mirror cabinet: door", 18),
            ("Mirror cabinet: gap", d.mirror_depth - d.mirror_carcass_depth - 22),
            ("Mirror cabinet: carcass with 8 back", d.mirror_carcass_depth),
            ("Mirror cabinet overall", d.mirror_depth),
        )
    )
    drawings = [
        Drawing(
            "Front elevation, closed",
            f'<p class="lead">Horizontal dimensions start at the edge of the door opening. Fronts have {d.gap:.0f} mm gaps. '
            "The dashed triangle on each mirror door points to its hinge side; the sloped door hinges on its high side.</p>"
            f'<div class="dscroll">{elevation_closed(d, site, panels)}</div>'
            '<div class="legend"><span><i class="sw door"></i>Drawer front, 18 MR MDF</span><span><i class="sw mirror"></i>Mirror door</span>'
            '<span><i class="sw oak" style="background:var(--oak-cut)"></i>Worktop, 27 oak</span>'
            '<span><i class="sw line"></i>Ceiling and roof line</span><span><i class="sw dim"></i>Dimension</span></div>',
            nav="Front",
        ),
        Drawing(
            "Front elevation, fronts removed",
            '<p class="lead">Inner widths are between panel faces. Each ▽ value is the height of a shelf top above the floor; '
            "the shelves sit on 5 mm pins and can move two holes up or down. Dashed boxes are the drawer boxes. "
            "The three dimensions under the floor line locate the supply, the waste and the light point.</p>"
            f'<div class="dscroll">{elevation_open(d, site, panels)}</div>'
            '<div class="legend"><span><i class="sw oak"></i>Carcass, 18 MR MDF</span><span><i class="sw adj"></i>Adjustable shelf</span>'
            '<span><i class="sw back"></i>Back, 8 MR MDF</span><span><i class="sw" style="background:var(--muted)"></i>Wall rail</span>'
            '<span><i class="sw pipe"></i>Supply, waste, light point</span></div>',
            nav="Interior",
        ),
        Drawing(
            "Section through the left bowl",
            f'<div class="two"><div class="dscroll">{section(d, site, panels, site["bowls"][0][0])}</div>'
            '<div style="display:grid;gap:14px"><p class="lead">The wall is on the right. Behind the drawer boxes a service void '
            "runs the full width for the supply and waste; the right bowl is connected through the cutout in the partition. "
            "The trap drops through the U-shaped cutout of the upper drawer. The top rail in this section stops before the pipes; the waste (dot) comes out of the wall beyond its end.</p>"
            f'<div class="tscroll"><table><thead><tr><th>Layer, front to back</th><th>mm</th></tr></thead><tbody>{depth_rows}</tbody></table></div></div></div>',
            nav="Section",
        ),
    ]
    vx0, vx1 = d.vanity_x
    index, sheets = freeform.render(
        model,
        args.rev,
        drawings=drawings,
        label="Building plan · bathroom vanity and mirror cabinet",
        intro="A wall-hung vanity with two vessel bowls and four drawers, and a mirror cabinet of the same width "
        f"above it that follows the roof slope. Both run from {vx0:.0f} off the door opening up to the bath.",
        facts=[
            ("Vanity", f"{vx1 - vx0:.0f} × {d.vanity_depth:.0f} × {d.worktop_top - d.carcass_z[0]:.0f}"),
            (
                "Mirror cabinet",
                f"{d.mirror_x[1] - d.mirror_x[0]:.0f} × {d.mirror_depth:.0f} × {d.mirror_z[1] - d.door_z0:.0f}",
            ),
        ],
        status="For construction after the site checks. Heights are from the bare screed.",
        site_checks=checks,
        notes=notes,
        groups=GROUPS,
        shaped=SHAPED,
        shaped_lead="Mirror 4 has the same outline as door 4. The sloped top (M7), the partition at the slope (M5) "
        "and the right side (M6) are rectangles with a bevel across the thickness: see their notes in the cut list.",
        captions={
            "closed.png": "The vanity and mirror cabinet in the room, closed.",
            "open.png": "Drawers pulled out and mirror doors open.",
            "front.png": "Straight-on view of the wall.",
        },
    )
    path = freeform.write(model, index, sheets)
    print(f"wrote {path} and panels.html: {len(panels)} parts, rev {args.rev}")


if __name__ == "__main__":
    main()
