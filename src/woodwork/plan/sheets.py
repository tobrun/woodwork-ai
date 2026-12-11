"""Panel machining sheets: one drawing per cut-list line, matching the DXF files."""

from __future__ import annotations

import html
from collections import Counter
from importlib import resources

from ..cutlist import CutRow
from ..parts import Design
from .drawings import hdim, vdim

E = html.escape
PX_WIDTH = 520


def _y(v: float) -> float:
    return -v


def _panel_svg(row: CutRow) -> str:
    p = row.parts[0]
    a, b = p.size
    pad = 0.12 * max(a, b) + 60
    fs = max(a, b) / 1400
    body = ['<polygon class="door" points="' + " ".join(f"{u:.1f},{_y(v):.1f}" for u, v in p.outline) + '"/>']
    for op in p.ops:
        if op.kind == "pocket":
            body.append(
                f'<rect class="pocket" x="{op.u:.1f}" y="{_y(op.v1):.1f}" width="{op.u1 - op.u:.1f}" '
                f'height="{op.v1 - op.v:.1f}"/>'
            )
    for op in p.ops:
        if op.kind == "hole":
            cls = "hole-a" if op.face == "A" else "hole-b"
            if op.through:
                cls = "hole-t"
            r = max(op.d / 2, 2.5 * fs)
            body.append(f'<circle class="{cls}" cx="{op.u:.1f}" cy="{_y(op.v):.1f}" r="{r:.1f}"/>')
        elif op.kind == "edge_hole":
            du, dv = op.direction or (0, 0)
            body.append(
                f'<line class="edge-h" x1="{op.u:.1f}" y1="{_y(op.v):.1f}" '
                f'x2="{op.u + du * op.depth:.1f}" y2="{_y(op.v + dv * op.depth):.1f}"/>'
            )
    body.append(hdim(0, a, -60 * fs * 2, 0, fs=fs * 2.2, above=False))
    body.append(vdim(0, b, -60 * fs * 2, 0, fs=fs * 2.2))
    vb = (-pad * 1.4, -(b + pad), a + pad * 2.2, b + pad * 2.4)
    return (
        f'<svg class="sheetdwg" viewBox="{vb[0]:.0f} {vb[1]:.0f} {vb[2]:.0f} {vb[3]:.0f}" '
        f'style="--fs:{fs * 2.2 * 34:.1f}px" role="img">{"".join(body)}</svg>'
    )


def _ops_summary(row: CutRow) -> str:
    p = row.parts[0]
    c = Counter()
    for op in p.ops:
        if op.kind == "hole":
            face = "through" if op.through else f"face {op.face}"
            c[f"{op.purpose}: Ø{op.d:g} × {op.depth:g}, {face}"] += 1
        elif op.kind == "pocket":
            c[
                f"{op.purpose}: pocket {op.u1 - op.u:.1f} × {op.v1 - op.v:.0f}, {op.depth:g} deep, face {op.face}"
            ] += 1
        else:
            c[f"{op.purpose}: edge hole Ø{op.d:g} × {op.depth:g}"] += 1
    if not c:
        return "<li>No machining. Saw to size.</li>"
    return "".join(f"<li><span class='n'>{n}×</span> {E(k)}</li>" for k, n in sorted(c.items()))


SHEET_CSS = """
.sheets { display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 18px; }
.sheets article { background: var(--sheet); border: 1px solid var(--rule); padding: 16px 18px; display: grid;
  gap: 10px; min-width: 0; align-content: start; }
.sheets h3 { font-family: var(--f-head); font-size: 17px; display: flex; gap: 10px; align-items: baseline; }
.sheets h3 .id { font-family: var(--f-num); color: var(--muted); font-size: 14px; }
.sheets ul { margin: 0; padding-left: 18px; font-size: 13px; color: var(--muted); display: grid; gap: 3px; }
.sheets .n { font-family: var(--f-num); color: var(--ink); }
.sheetdwg { width: 100%; height: auto; max-height: 420px; }
.sheetdwg .dt { font-size: var(--fs); }
.hole-a { fill: var(--dim); stroke: none; }
.hole-b { fill: none; stroke: var(--dim); stroke-width: 1.2; }
.hole-t { fill: var(--warn); stroke: none; }
.edge-h { stroke: var(--warn); stroke-width: 2; }
.pocket { fill: var(--oak-adj); stroke: var(--muted); stroke-width: .8; stroke-dasharray: 4 3; }
.meta { font-size: 13px; color: var(--muted); }
.legend i.hole-a, .legend i.hole-b, .legend i.hole-t { width: 11px; height: 11px; border-radius: 50%;
  display: inline-block; }
.legend i.hole-a { background: var(--dim); } .legend i.hole-b { border: 1.5px solid var(--dim); }
.legend i.hole-t { background: var(--warn); }
.legend i.edge-h { width: 16px; height: 0; border-top: 2px solid var(--warn); display: inline-block; }
"""


def render_sheets(design: Design, rows: list[CutRow]) -> str:
    tpl = resources.files(__package__).joinpath("template.html").read_text()
    head = tpl[: tpl.index("</style>")].replace("{{TITLE}}", E(design.spec.name) + " Panels")
    cards = []
    for row in rows:
        p = row.parts[0]
        mat = design.spec.materials[row.material].name
        files = ", ".join(f"{q.cut_id}__{q.uid}.dxf" for q in row.parts[:2]) + (" …" if row.qty > 2 else "")
        mirrored = len({tuple((round(o.u), round(o.v), o.face) for o in q.ops) for q in row.parts}) > 1
        cards.append(
            f"<article><h3><span class='id'>{row.cut_id}</span>{E(row.name)}</h3>"
            f"<div class='meta'>{row.qty} × · {p.size[0]:.0f} × {p.size[1]:.0f} × {p.thickness:g} · {E(mat)}"
            f"{' · machining differs per piece, use each DXF' if mirrored else ''}</div>"
            f"{_panel_svg(row)}<ul>{_ops_summary(row)}</ul><div class='meta'>DXF: {E(files)}</div></article>"
        )
    return (
        head + SHEET_CSS + "</style></head><body><div class='wrap'>"
        f"<header class='sheet'><div class='sheet-head'><h2>{E(design.spec.name)}: panel machining</h2>"
        "<span class='dno'>CNC sheets</span></div><p class='lead'>Every unique panel, drawn in its flat "
        "frame exactly as in its DXF file. u runs right, v runs up. Face A is the face you look at; face B "
        "is the hidden face, so turn the panel over to machine it.</p>"
        "<div class='legend'><span><i class='hole-a'></i>Hole from face A</span><span><i class='hole-b'></i>"
        "Hole from face B</span><span><i class='hole-t'></i>Through hole</span><span><i class='edge-h'></i>"
        "Edge hole</span><span><i class='sw adj'></i>Pocket or rebate</span></div></header>"
        f"<section class='sheets'>{''.join(cards)}</section></div></body></html>"
    )
