"""Building-plan generator: one self-contained HTML page for the carpenter."""

from __future__ import annotations

import datetime as _dt
import html
import math
from importlib import resources
from pathlib import Path

from ..cutlist import GROUP_ORDER, GROUP_TITLE, CutRow, quantities
from ..parts import Design
from ..rules import Finding
from . import drawings

E = html.escape


def _column_layout(design: Design, i: int) -> str:
    info = design.columns[i]
    bits = []
    for r in info["rails"]:
        bits.append(f"rail at {r['z']:g}")
    fixed = [s for s in info["shelves"] if s["fixed"] and not s["cover"]]
    adj = [s for s in info["shelves"] if not s["fixed"]]
    if info["drawers"]:
        d = info["drawers"]
        bits.append(f"{d['count']} drawers up to {d['top']:g}")
    if fixed:
        heights = ", ".join(f"{s['z']:g}" for s in fixed)
        bits.append(f"fixed shelf at {heights}")
    if adj:
        bits.append(f"{len(adj)} adjustable shel{'f' if len(adj) == 1 else 'ves'}")
    text = "; ".join(bits)
    return text[:1].upper() + text[1:] + "." if text else "Open."


def _hardware_rows(design: Design) -> str:
    merged: dict[tuple[str, str], list] = {}
    for h in design.hardware:
        k = (h.name, h.spec)
        if k not in merged:
            merged[k] = [0, []]
        merged[k][0] += h.qty
        if h.where not in merged[k][1]:
            merged[k][1].append(h.where)
    rows = []
    for (name, spec), (qty, where) in merged.items():
        w = ", ".join(where) if len(where) <= 4 else f"{', '.join(where[:3])} and {len(where) - 3} more"
        rows.append(
            f"<tr><td>{E(name)}</td><td class='n'>{qty}</td><td class='nt'>{E(spec)}</td>"
            f"<td class='nt'>{E(w)}</td></tr>"
        )
    return "".join(rows)


def _cut_rows(design: Design, rows: list[CutRow]) -> str:
    out = []
    for g in GROUP_ORDER:
        grp = [r for r in rows if r.group == g]
        if not grp:
            continue
        out.append(f'<tr class="grp"><th colspan="8" scope="colgroup">{GROUP_TITLE[g]}</th></tr>')
        for r in grp:
            mat = design.spec.materials[r.material].name
            out.append(
                f"<tr><td class='id'>{r.cut_id}</td><td>{E(r.name)}</td><td class='n'>{r.qty}</td>"
                f"<td class='n'>{E(r.size_label)}</td><td class='n'>{r.width:.0f}</td><td>{E(mat)}</td>"
                f"<td>{E(r.edges)}</td><td class='nt'>{E(' '.join(r.notes))}</td></tr>"
            )
    return "".join(out)


def _findings_block(findings: list[Finding]) -> str:
    serious = [f for f in findings if f.severity in ("error", "warning")]
    if not serious:
        return ""
    err = any(f.severity == "error" for f in serious)
    items = "".join(
        f"<li><b>{'Error' if f.severity == 'error' else 'Warning'}.</b> {E(f.message)}</li>" for f in serious
    )
    return (
        f'<section class="checks{" err" if err else ""}" id="design-check"><h2>Design check</h2>'
        f"<ul>{items}</ul></section>"
    )


def render_plan(
    design: Design,
    rows: list[CutRow],
    findings: list[Finding],
    renders: list[tuple[str, str, str]] | None = None,
    revision: str = "A",
    date: str | None = None,
) -> str:
    """renders: (relative src, alt text, caption) for images placed next to the page."""
    s = design.spec
    date = date or _dt.date.today().isoformat()
    top_pts = design.top.polyline(0, s.width)
    h_left, h_right = design.top(0) + s.top_clearance, design.top(s.width) + s.top_clearance
    sloped = any(abs(a[1] - b[1]) > 1 for a, b in zip(top_pts, top_pts[1:], strict=False))
    max_slope = 0.0
    for (x0, z0), (x1, z1) in zip(top_pts, top_pts[1:], strict=False):
        max_slope = max(max_slope, abs(math.degrees(math.atan2(z1 - z0, x1 - x0))))

    # site checks
    site = []
    if s.ceiling_estimated:
        site.append(
            "<b>Ceiling profile.</b> The ceiling heights in this plan are estimates. Measure the height at "
            "both ends and at every change of slope, at the wall and at the front of the wardrobe. Every "
            "part that follows the ceiling depends on these numbers."
        )
    else:
        site.append("<b>Ceiling profile.</b> Check the measured ceiling heights again before cutting.")
    site.append(
        "<b>Scribe allowance.</b> "
        + (
            "The drawings run the carcass right up to the ceiling. Build 15-20 short of the ceiling and walls, and close "
            "the gaps with scribed fillers."
            if s.top_clearance < 10
            else f"The carcass stops {s.top_clearance:g} below the ceiling. Close the gap with a scribed filler."
        )
    )
    for note in s.site_notes:
        site.append(E(note))
    site.append(
        "<b>Electrics.</b> Check for sockets, switches or cables inside the footprint before fixing "
        "the wall anchors."
    )
    site.append("<b>Floor and walls.</b> Check the floor for level and the walls for plumb.")
    biggest = max(design.parts, key=lambda p: p.size[0] * p.size[1])
    site.append(
        f"<b>Access.</b> The largest panel is {biggest.size[0]:.0f} × {biggest.size[1]:.0f} "
        f"({E(biggest.name.lower())}). It must fit up the stairs and into the room."
    )

    # renders
    if renders:
        figs = "".join(
            f'<figure><img src="{E(src)}" alt="{E(alt)}"><figcaption>{E(cap)}</figcaption></figure>'
            for src, alt, cap in renders
        )
        renders_html = f'<div class="renders">{figs}</div>'
        overview_tag = "3D model renders"
    else:
        renders_html = ""
        overview_tag = "Columns"

    col_rows = "".join(
        f"<tr><td class='id'>{E(c.id)}</td><td class='n'>{c.width:g}</td>"
        f"<td class='n'>{design.columns[i]['inner_width']:.0f}</td><td>{E(c.use)}</td>"
        f"<td class='nt'>{E(_column_layout(design, i))}</td></tr>"
        for i, c in enumerate(s.columns)
    )

    sec_svg, sec_col, layers = drawings.section(design)
    depth_rows = [
        ("Door", layers["door"]),
        ("Hinge gap", layers["gap"]),
        ("Carcass incl. back", layers["carcass"]),
        ("<b>Total depth</b>", layers["total"]),
        ("Inner depth (front edge to back panel)", layers["inner"]),
    ]
    if layers["rail"]:
        depth_rows.append(("Rail centre from carcass front", layers["rail"]))
    depth_rows.append(("Plinth set back from carcass front", s.plinth_setback))
    depth_html = "".join(f"<tr><td>{a}</td><td class='n'>{b:.0f}</td></tr>" for a, b in depth_rows)

    shaped = [r for r in rows if r.shaped and r.parts[0].normal == "y"]
    if shaped:
        figs = "".join(
            f"<figure>{drawings.part_drawing(r.parts[0], max_slope)}<figcaption><b>{r.cut_id}</b> "
            f"{E(r.name)}{(' × ' + str(r.qty)) if r.qty > 1 else ''}. "
            f"{E(r.parts[0].notes[0] if r.parts[0].notes and r.group == 'fronts' else '')}</figcaption></figure>"
            for r in shaped
        )
        parts_sheet = (
            '<section class="sheet" id="d04"><div class="sheet-head"><h2>Shaped parts</h2>'
            '<span class="dno">Drawing 04</span></div><p class="lead">Parts with a sloped edge, drawn as seen '
            "from the front. Blue circles mark the 35 mm hinge cups.</p>"
            f'<div class="parts">{figs}</div></section>'
        )
        nav_parts = '<a href="#d04">04 Shaped parts</a>'
    else:
        parts_sheet, nav_parts = "", ""

    q = quantities(design, rows)
    qty_html = "".join(
        f"<div><span class='label'>{E(v['name'])}</span><span class='v'>{v['area_m2']:.1f} m² · "
        f"{v['sheets']} sheet{'s' if v['sheets'] != 1 else ''}</span></div>"
        for v in q.values()
    )
    edge_html = "".join(
        f"<div><span class='label'>Edge band, {E(s.materials[k].name.split(',')[-1].strip())}</span>"
        f"<span class='v'>{v['edge_m']} m</span></div>"
        for k, v in q.items()
        if v["edge_m"]
    )

    notes = [
        "Assemble the carcass in place from panels. The sides run to the floor and form the plinth ends.",
        f"The bottom sits between the sides with its top face at {s.bottom_top:g}. Partitions stand on the bottom "
        "and carry the top.",
        "Fixed shelves are doweled into partitions and screwed through the outer sides with Confirmat screws. "
        "They stiffen the partitions.",
    ]
    if len([p for p in design.parts if p.group == "carcass" and p.uid.startswith("top_")]) > 1:
        notes.append(
            "The top is made of mitred segments that follow the ceiling. Glue each mitre and align it "
            "with dominos or biscuits."
        )
    nback = len([p for p in design.parts if p.group == "back"])
    if s.back_rebate > 0:
        notes.append(
            f"The back sits in a {s.back_rebate:g} deep rebate in the sides, top and bottom"
            + (f", in {nback} pieces that meet on partitions." if nback > 1 else ".")
        )
    else:
        notes.append(
            "The back is inset between the sides and screwed to the partitions"
            + (f", in {nback} pieces that meet on partitions." if nback > 1 else ".")
        )
    shared = {}
    for d in design.doors:
        if d.hinge_panel:
            shared.setdefault(d.hinge_panel, []).append(d)
    for _uid, ds in shared.items():
        if len(ds) > 1:
            notes.append(
                f"{' and '.join(x.part.name for x in ds)} hinge on the same panel from opposite faces. "
                "Their hinge heights are staggered by 48 so the mounting screws do not meet."
            )
    if sloped:
        notes.append(
            "Every door under the slope hinges on its high side, so the free edge swings towards the "
            "higher ceiling."
        )
    notes += [
        "Anchor the carcass to the wall before hanging the doors.",
        "Fit drawers after the doors, and adjust them to keep even gaps.",
        "Keep at least 600 clear in front of the wardrobe for door swing and drawer travel.",
    ]

    status = (
        "For quotation. Ceiling dimensions are estimates: measure on site before cutting."
        if s.ceiling_estimated
        else "For construction. Verify on site before cutting."
    )
    intro = (
        f"A built-in wardrobe of {len(s.columns)} columns: "
        + "; ".join(f"{c.id} for {c.use.lower()}" if c.use else c.id for c in s.columns)
        + ". All dimensions in millimetres, heights from the finished floor."
    )
    hmax, hmin = max(z for _, z in s.ceiling), min(z for _, z in s.ceiling)
    repl = {
        "{{TITLE}}": E(s.name) + " Plan",
        "{{NAME}}": E(s.name),
        "{{INTRO}}": E(intro),
        "{{OVERALL}}": f"{s.width:g} W × {s.depth:g} D",
        "{{HEIGHT}}": f"{h_left:.0f} → {h_right:.0f}" if abs(hmax - hmin) > 1 else f"{h_left:.0f}",
        "{{DATE}}": date,
        "{{REV}}": E(revision),
        "{{STATUS}}": E(status),
        "{{NAV_PARTS}}": nav_parts,
        "{{FINDINGS}}": _findings_block(findings),
        "{{SITE_CHECKS}}": "".join(f"<li>{x}</li>" for x in site),
        "{{OVERVIEW_TAG}}": overview_tag,
        "{{RENDERS}}": renders_html,
        "{{COLUMN_ROWS}}": col_rows,
        "{{GAP}}": f"{s.door_gap:g}",
        "{{SLOPE_HINGE_NOTE}}": (
            " Doors under the slope hinge on their high side; hinged on the low side, the tall "
            "free edge would hit the ceiling as the door opens."
        )
        if sloped
        else "",
        "{{ELEV_CLOSED}}": drawings.elevation_closed(design),
        "{{FRONT_MAT}}": E(s.materials["fronts"].name),
        "{{CEIL_EST}}": " (estimated)" if s.ceiling_estimated else "",
        "{{ELEV_OPEN}}": drawings.elevation_open(design),
        "{{CARCASS_MAT}}": E(s.materials["carcass"].name),
        "{{BACK_MAT}}": E(s.materials["back"].name),
        "{{SECTION_COL}}": E(sec_col),
        "{{SECTION}}": sec_svg,
        "{{DEPTH_ROWS}}": depth_html,
        "{{PARTS_SHEET}}": parts_sheet,
        "{{CUT_ROWS}}": _cut_rows(design, rows),
        "{{QTY}}": qty_html + edge_html,
        "{{SHEET}}": f"{s.sheet[0]:g} × {s.sheet[1]:g}",
        "{{HW_ROWS}}": _hardware_rows(design),
        "{{NOTES}}": "".join(f"<li>{E(n)}</li>" for n in notes),
    }
    page = resources.files(__package__).joinpath("template.html").read_text()
    for k, v in repl.items():
        page = page.replace(k, v)
    assert "{{" not in page, "unfilled template slot"
    return page


def write_plan(out_dir: Path, page: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / "index.html"
    p.write_text(page)
    return p
