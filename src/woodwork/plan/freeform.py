"""Building plan for a free-form `woodwork.fc` model, in the same page style as the closet plan.

It reads the model's output folder (panels.json, written by `Model.export`) and writes
plan/index.html (the carpenter's plan) and plan/panels.html (one machining sheet per cut ID).

Two ways to use it:

- `woodwork fc-plan <out dir> --rev A` builds the generic plan: site checks, renders, a front
  and a side view with overall dimensions, shaped parts, cut list, hardware and notes. The
  texts come from `Model.meta["plan"]` (see docs/freeform-models.md).
- A project script imports this module, draws its own dimensioned elevations and sections with
  `woodwork.plan.drawings`, and passes them to `render()` as `Drawing`s. Everything else
  (cut list, shaped parts, hardware, panel sheets) stays shared.

Nothing here knows a design: every number comes from panels.json.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import math
import re
import shutil
from collections import Counter
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from types import SimpleNamespace

from . import sheets
from .drawings import circle, hdim, poly, svg, vdim

E = html.escape
SHEET = (2800.0, 2070.0)  # raw board, for the sheet estimate

EXTRA_CSS = """
.void { fill: var(--sheet); stroke: var(--ink); stroke-width: .8; }
.pipe { fill: var(--warn); stroke: none; }
.site { fill: none; stroke: var(--muted); stroke-width: 1; stroke-dasharray: 9 5; }
.box { fill: none; stroke: var(--muted); stroke-width: .8; stroke-dasharray: 5 3; }
.mirror { fill: var(--wall); stroke: var(--ink); stroke-width: 1.1; }
.renders.three { grid-template-columns: repeat(3, 1fr); }
@media (max-width: 900px) { .renders.three { grid-template-columns: 1fr; } }
.sw.mirror { background: var(--wall); }
.sw.pipe { background: var(--warn); border: 0; border-radius: 50%; width: 11px; height: 11px; }
.sw.site { border: 0; border-top: 2px dashed var(--muted); height: 0; }
.parts figcaption { max-width: 46ch; }
.dwg.sec { min-width: 420px; max-width: 620px; }
.dwg.view { min-width: 320px; max-width: 720px; }
.dwg.view .dt { font-size: var(--fs); }
"""


@dataclass
class Drawing:
    """One numbered drawing sheet: `body` is HTML (lead paragraph, the SVG, a legend)."""

    title: str
    body: str
    nav: str = ""  # short name for the navigation bar, defaults to the title


# --- data ------------------------------------------------------------------------------------
def load(out: Path) -> SimpleNamespace:
    """The exported model: name, meta, hardware and panels with attribute access."""
    path = Path(out) / "panels.json"
    if not path.exists():
        raise SystemExit(f"{path} not found: run the model first (woodwork fc <model.py> -o {out})")
    data = json.loads(path.read_text())
    panels = []
    for p in data["panels"]:
        ops = [
            SimpleNamespace(**{"u1": None, "v1": None, "direction": None, "d": 0.0, "depth": 0.0, **o})
            for o in p["ops"]
        ]
        us, vs = [q[0] for q in p["outline"]], [q[1] for q in p["outline"]]
        panels.append(
            SimpleNamespace(
                **{**p, "ops": ops},
                size=(max(us) - min(us), max(vs) - min(vs)),
                lo=p["bbox"][0],
                hi=p["bbox"][1],
                label=p["name"],
            )
        )
    return SimpleNamespace(
        name=data["name"],
        meta=data.get("meta", {}),
        hardware=data.get("hardware", []),
        panels=panels,
        out=Path(out),
    )


def is_(p, *prefixes: str) -> bool:
    """True when the panel's cut ID is one of the prefixes followed by a number (V1, DL3, ...)."""
    return any(p.cut_id.startswith(x) and p.cut_id[len(x) :].isdigit() for x in prefixes)


def front(p) -> list[tuple[float, float]]:
    """The panel seen along +y (from the room, for the closet frame), as an x-z polygon."""
    if p.world_profile:
        return [tuple(q) for q in p.world_profile]
    if abs(p.N[1]) > 0.9:
        return [
            (p.origin[0] + u * p.U[0] + v * p.V[0], p.origin[2] + u * p.U[2] + v * p.V[2])
            for u, v in p.outline
        ]
    return [(p.lo[0], p.lo[2]), (p.hi[0], p.lo[2]), (p.hi[0], p.hi[2]), (p.lo[0], p.hi[2])]


def cut_span(p, x: float) -> tuple[float, float] | None:
    """Where the plane at `x` cuts a horizontal board: its extent in y, following a shaped outline."""
    if not (p.lo[0] - 1e-3 <= x <= p.hi[0] + 1e-3):
        return None
    if abs(p.N[2]) < 0.9 or len(p.outline) <= 4:
        return p.lo[1], p.hi[1]
    u = x - p.origin[0]
    hits = []
    pts = p.outline
    for (u0, v0), (u1, v1) in zip(pts, pts[1:] + pts[:1], strict=True):
        if (u0 - u) * (u1 - u) < 0 or (u0 == u and u1 != u):
            hits.append(v0 + (v1 - v0) * (u - u0) / (u1 - u0))
    if len(hits) < 2:
        return None
    return p.origin[1] + min(hits), p.origin[1] + max(hits)


# --- cut list ----------------------------------------------------------------------------------
def cut_rows(panels) -> list[SimpleNamespace]:
    """One row per cut ID. Parts that share an ID must be the same board."""
    rows: dict[str, SimpleNamespace] = {}
    for p in panels:
        rows.setdefault(p.cut_id, SimpleNamespace(cut_id=p.cut_id, parts=[])).parts.append(p)
    for r in rows.values():
        first = r.parts[0]
        for q in r.parts[1:]:
            same = all(abs(a - b) < 0.05 for a, b in zip(first.size, q.size, strict=True))
            if not same or q.thickness != first.thickness or q.material != first.material:
                raise SystemExit(f"cut ID {r.cut_id} is used for different boards: {first.name} / {q.name}")
        words = [n.name.split() for n in r.parts]
        common = [w for w in words[0] if all(w in other for other in words[1:])]
        r.name = " ".join(dict.fromkeys(common)) if len(r.parts) > 1 and common else first.name
        r.name = re.sub(r" \d+\.\d+$", "", r.name)  # a trailing position number such as "2.1"
        r.qty = len(r.parts)
        r.differs = len({tuple((round(o.u), round(o.v), o.face) for o in q.ops) for q in r.parts}) > 1
        for q in r.parts:
            q.label = r.name
    return list(rows.values())


def grouped(rows, groups) -> list[tuple[str, list]]:
    """Rows per cut-list group. `groups` is [(title, [cut ID prefixes])]; without it, one group per material."""
    if groups:
        out = [(title, [r for r in rows if is_(r.parts[0], *prefixes)]) for title, prefixes in groups]
        left = [r for r in rows if not any(r in g for _, g in out)]
        return [(t, g) for t, g in out if g] + ([("Other", left)] if left else [])
    mats = dict.fromkeys(r.parts[0].material for r in rows)
    return [(m, [r for r in rows if r.parts[0].material == m]) for m in mats]


def machining(p) -> str:
    c = Counter()
    for o in p.ops:
        if o.kind == "hole" and o.through:
            c["through hole"] += 1
        else:
            c[{"hole": "hole", "pocket": "pocket", "edge_hole": "edge hole"}[o.kind]] += 1
    done = ", ".join(f"{n} {k}{'s' if n > 1 else ''}" for k, n in c.items())
    if is_shaped(p):
        return "cut to outline" + (", " + done if done else "")
    return done or "saw to size"


def cut_table(rows, groups=None) -> str:
    out = []
    for title, grp in grouped(rows, groups):
        out.append(f'<tr class="grp"><th colspan="9" scope="colgroup">{E(title)}</th></tr>')
        for r in grp:
            p = r.parts[0]
            note = " ".join(dict.fromkeys(n for q in r.parts for n in q.notes))
            if r.differs:
                note = ("Machining differs per piece, see the sheets. " + note).strip()
            out.append(
                f"<tr><td class='id'>{E(r.cut_id)}</td><td>{E(r.name)}</td><td class='n'>{r.qty}</td>"
                f"<td class='n'>{p.size[0]:.1f}</td><td class='n'>{p.size[1]:.1f}</td><td class='n'>{p.thickness:g}</td>"
                f"<td>{E(p.material)}</td><td class='nt'>{E(machining(p))}</td><td class='nt'>{E(note)}</td></tr>"
            )
    return "".join(out)


def quantities(panels) -> str:
    """Area per material, with a sheet estimate for sheet goods (thin boards up to 25 mm)."""
    area: dict[str, tuple[float, float]] = {}
    for p in panels:
        a, _ = area.get(p.material, (0.0, 0.0))
        area[p.material] = (a + p.size[0] * p.size[1] / 1e6, p.thickness)
    out = []
    for mat, (a, t) in sorted(area.items()):
        v = f"{a:.2f} m²"
        if t <= 25 and "mirror" not in mat.lower() and "glass" not in mat.lower():
            n = math.ceil(a * 1.3 / (SHEET[0] * SHEET[1] / 1e6))
            v += f" · {n} sheet{'s' if n > 1 else ''}"
        out.append(f"<div><span class='label'>{E(mat)}</span><span class='v'>{v}</span></div>")
    return "".join(out)


# --- drawings ------------------------------------------------------------------------------------
def is_shaped(p) -> bool:
    w, h = p.size
    area = (
        abs(
            sum(
                a[0] * b[1] - b[0] * a[1]
                for a, b in zip(p.outline, p.outline[1:] + p.outline[:1], strict=True)
            )
        )
        / 2
    )
    return abs(area - w * h) > 1.0


def shape_fig(p, qty: int) -> str:
    """A shaped part on face A with the length of every edge."""
    pts = [tuple(q) for q in p.outline]
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1], strict=True))
    if area < 0:
        pts = pts[::-1]
    n_pts = len(pts)
    u0 = min(q[0] for q in pts)
    v0 = min(q[1] for q in pts)
    pts = [(u - u0, v - v0) for u, v in pts]
    w, h = p.size
    fs = max(w, h) / 480  # label size follows the part, so it reads the same in every figure

    def reflex(i: int) -> bool:
        (ax, az), (bx, bz), (cx, cz) = pts[i - 1], pts[i], pts[(i + 1) % n_pts]
        return (bx - ax) * (cz - bz) - (bz - az) * (cx - bx) < 0

    b = [poly(pts, "door")]
    min_edge = max(12.0, max(w, h) / 25)  # a curve drawn as many short segments gets no labels
    for i, ((x0, z0), (x1, z1)) in enumerate(zip(pts, pts[1:] + pts[:1], strict=True)):
        dx, dz = x1 - x0, z1 - z0
        n = math.hypot(dx, dz)
        if n < min_edge:
            continue
        # Outside the part, except along a notch: there the label goes on the material.
        side = -1 if reflex(i) or reflex((i + 1) % n_pts) else 1
        nx, nz = side * dz / n, -side * dx / n
        ang = math.degrees(math.atan2(dz, dx))
        if ang > 90.5 or ang < -89.5:
            ang += 180
        mx, mz = (x0 + x1) / 2 + nx * 30 * fs, (z0 + z1) / 2 + nz * 30 * fs
        b.append(
            f'<text class="dt" style="font-size:{34 * fs:.0f}px" x="{mx:.1f}" y="{-mz:.1f}" text-anchor="middle" '
            f'dominant-baseline="central" transform="rotate({-ang:.2f} {mx:.1f} {-mz:.1f})">{n:.0f}</text>'
        )
    for o in p.ops:
        if o.kind == "hole" and o.d >= 20:
            b.append(circle(o.u - u0, o.v - v0, o.d / 2, "cup"))
    pad = 75 * fs
    vb = (-pad, -(h + pad), w + 2 * pad, h + 2 * pad)
    px = 250 * vb[2] / max(vb[2], vb[3])
    notes = " ".join(p.notes)
    return (
        f"<figure>{svg(vb, ''.join(b), 'part', f'width:{px:.0f}px')}"
        f"<figcaption><b>{E(p.cut_id)}</b> {E(p.label)}, {qty} ×, {p.thickness:g} thick. {E(notes)}</figcaption></figure>"
    )


def overall_view(panels, axis: str) -> str:
    """Front (`axis="x"`: x-z) or side (`axis="y"`: y-z) view of all panels with the overall dimensions."""
    i = 0 if axis == "x" else 1
    lo = [min(p.lo[k] for p in panels) for k in range(3)]
    hi = [max(p.hi[k] for p in panels) for k in range(3)]
    w, h = hi[i] - lo[i], hi[2] - lo[2]
    fs = max(w, h) / 1500
    body = []
    depth = 1 - i  # draw far boards first
    for p in sorted(panels, key=lambda p: -p.lo[depth]):
        if axis == "x":
            pts = [(x - lo[0], z - lo[2]) for x, z in front(p)]
        else:
            pts = [
                (a - lo[1], b - lo[2])
                for a, b in ((p.lo[1], p.lo[2]), (p.hi[1], p.lo[2]), (p.hi[1], p.hi[2]), (p.lo[1], p.hi[2]))
            ]
        body.append(poly(pts, "carc"))
    body += [hdim(0, w, -70 * fs, 0, fs=fs, above=False), vdim(0, h, -70 * fs, 0, fs=fs)]
    pad = 170 * fs
    style = f"--fs:{34 * fs:.1f}px"
    return svg((-pad * 1.3, -(h + pad * 0.5), w + pad * 1.9, h + pad * 1.6), "".join(body), "dwg view", style)


# --- pages -----------------------------------------------------------------------------------------------
def head(title: str) -> str:
    tpl = resources.files(__package__).joinpath("template.html").read_text()
    return tpl[: tpl.index("</style>")].replace("{{TITLE}}", E(title))


def sheet(id_: str, title: str, tag: str, body: str) -> str:
    return (
        f'<section class="sheet" id="{id_}"><div class="sheet-head"><h2>{E(title)}</h2>'
        f'<span class="dno">{E(tag)}</span></div>{body}</section>'
    )


def panels_page(rows, name: str, groups=None) -> str:
    cards = []
    for _title, grp in grouped(rows, groups):
        for r in grp:
            p = r.parts[0]
            files = ", ".join(Path(q.dxf).name for q in r.parts[:2]) + (" …" if r.qty > 2 else "")
            notes = "".join(f"<div class='meta'>{E(n)}</div>" for n in p.notes)
            cards.append(
                f"<article><h3><span class='id'>{E(r.cut_id)}</span>{E(r.name)}</h3>"
                f"<div class='meta'>{r.qty} × · {p.size[0]:.1f} × {p.size[1]:.1f} × {p.thickness:g} · {E(p.material)}"
                f"{' · machining differs per piece, use each DXF' if r.differs else ''}</div>"
                f"{sheets._panel_svg(r)}<ul>{sheets._ops_summary(r)}</ul>{notes}"
                f"<div class='meta'>DXF: {E(files)}</div></article>"
            )
    return (
        head(name + " · panels") + sheets.SHEET_CSS + "</style></head><body><div class='wrap'>"
        f"<header class='sheet'><div class='sheet-head'><h2>{E(name)}: panel machining</h2>"
        "<span class='dno'>CNC sheets</span></div><p class='lead'>Every unique panel, drawn in its flat "
        "frame exactly as in its DXF file. u runs right, v runs up. Face A is the face you look at; face B "
        "is the hidden face, so turn the panel over to machine it. Where a cut ID covers several pieces "
        "with different drilling, the first piece is drawn and each piece has its own DXF. "
        "<a href='index.html'>Back to the building plan.</a></p>"
        "<div class='legend'><span><i class='hole-a'></i>Hole from face A</span><span><i class='hole-b'></i>"
        "Hole from face B</span><span><i class='hole-t'></i>Through hole</span><span><i class='edge-h'></i>"
        "Edge hole</span><span><i class='sw adj'></i>Pocket or groove</span></div></header>"
        f"<section class='sheets'>{''.join(cards)}</section></div></body></html>"
    )


def render(
    model,
    rev: str = "A",
    *,
    drawings: list[Drawing] | None = None,
    label: str | None = None,
    intro: str | None = None,
    facts: list[tuple[str, str]] | None = None,
    status: str | None = None,
    site_checks: list[str] | None = None,
    notes: list[str] | None = None,
    groups: list[tuple[str, list[str]]] | None = None,
    shaped: list[str] | None = None,
    shaped_lead: str = "",
    captions: dict[str, str] | None = None,
    date: str | None = None,
) -> tuple[str, str]:
    """Build (index.html, panels.html). Arguments left out fall back to `meta["plan"]`, then to a default.

    `site_checks` are HTML (use <b> for the lead-in); `notes` and all other texts are plain text.
    `shaped` lists the cut IDs to draw as shaped parts; by default every non-rectangular outline.
    `captions` maps a file in renders/ to its caption, in display order; by default every PNG there.
    """
    plan = model.meta.get("plan", {})
    panels = model.panels
    rows = cut_rows(panels)
    groups = groups or [(t, list(px)) for t, px in plan.get("groups", [])] or None
    label = label or plan.get("label", "Building plan")
    intro = intro if intro is not None else plan.get("intro", "")
    site_checks = site_checks if site_checks is not None else [E(c) for c in plan.get("site_checks", [])]
    status = status or plan.get(
        "status", "For construction after the site checks." if site_checks else "For construction."
    )
    notes = notes if notes is not None else plan.get("notes", [])
    captions = captions if captions is not None else plan.get("captions")
    if captions is None:
        found = sorted((model.out / "renders").glob("*.png")) if (model.out / "renders").exists() else []
        captions = {f.name: f.stem.replace("_", " ").capitalize() for f in found}
    lo = [min(p.lo[k] for p in panels) for k in range(3)]
    hi = [max(p.hi[k] for p in panels) for k in range(3)]
    if facts is None:
        facts = [
            ("Overall", f"{hi[0] - lo[0]:.0f} × {hi[1] - lo[1]:.0f} × {hi[2] - lo[2]:.0f}"),
            ("Parts", f"{len(panels)}"),
        ]
    if drawings is None:
        drawings = [
            Drawing(
                "Front and side view",
                '<p class="lead">All boards, with the overall size. The panel sheets give the machining of every board.</p>'
                f'<div class="two"><div class="dscroll">{overall_view(panels, "x")}</div>'
                f'<div class="dscroll">{overall_view(panels, "y")}</div></div>',
                nav="Views",
            )
        ]
    by_id = {r.cut_id: r for r in rows}
    shaped_ids = shaped if shaped is not None else [r.cut_id for r in rows if is_shaped(r.parts[0])]
    unknown = [i for i in shaped_ids if i not in by_id]
    if unknown:
        raise SystemExit(f"shaped parts: unknown cut IDs {unknown}")
    if shaped_ids:
        drawings = [
            *drawings,
            Drawing(
                "Shaped parts",
                '<p class="lead">Parts that are not plain rectangles, each seen on face A with the length of every '
                f"straight edge. {E(shaped_lead)}</p>"
                f'<div class="parts">{"".join(shape_fig(by_id[i].parts[0], by_id[i].qty) for i in shaped_ids)}</div>',
            ),
        ]
    nav = ['<a href="#site">Site checks</a>'] if site_checks else []
    if captions:
        nav.append('<a href="#overview">Overview</a>')
    sections = []
    for n, d in enumerate(drawings, 1):
        nav.append(f'<a href="#d{n:02d}">{n:02d} {E(d.nav or d.title)}</a>')
        sections.append(sheet(f"d{n:02d}", d.title, f"Drawing {n:02d}", d.body))
    nav += ['<a href="#cutlist">Cut list</a>', '<a href="#hardware">Hardware</a>']
    if notes:
        nav.append('<a href="#notes">Construction notes</a>')
    nav.append('<a href="panels.html">Panel sheets</a>')
    wide = len(facts) - 1 if len(facts) % 2 else -1  # an odd last fact spans both columns
    fact_html = "".join(
        f"<div{' class=full' if i == wide else ''}><dt>{E(k)}</dt><dd>{E(v)}</dd></div>"
        for i, (k, v) in enumerate(facts)
    )
    renders = "".join(
        f'<figure><img src="renders/{E(f)}" alt="{E(c)}" loading="lazy"><figcaption>{E(c)}</figcaption></figure>'
        for f, c in captions.items()
    )
    hw = "".join(
        f"<tr><td>{E(h['name'])}</td><td class='n'>{h['qty']}</td><td class='nt'>{E(h['spec'])}</td>"
        f"<td class='nt'>{E(h['where'])}</td></tr>"
        for h in model.hardware
    )
    body = [
        f'<header class="tb"><div class="tb-main"><span class="label">{E(label)}</span><h1>{E(model.name)}</h1>'
        f"<p>{E(intro)}</p></div><dl>{fact_html}"
        "<div><dt>Units</dt><dd>mm</dd></div><div><dt>Scale</dt><dd>NTS, use dims</dd></div>"
        f"<div><dt>Date</dt><dd>{date or dt.date.today().isoformat()}</dd></div>"
        f"<div><dt>Revision</dt><dd>{E(rev)}</dd></div>"
        f'<div class="full"><dt>Status</dt><dd class="st">{E(status)}</dd></div></dl></header>',
        f'<nav aria-label="Sections">{"".join(nav)}</nav>',
    ]
    if site_checks:
        body.append(
            '<section class="checks" id="site"><h2>Check on site before cutting</h2>'
            f"<ol>{''.join(f'<li>{c}</li>' for c in site_checks)}</ol></section>"
        )
    if captions:
        cls = "renders three" if len(captions) % 3 == 0 else "renders"
        body.append(
            sheet("overview", "Overview", f"{len(panels)} parts", f'<div class="{cls}">{renders}</div>')
        )
    body += sections
    body.append(
        sheet(
            "cutlist",
            "Cut list",
            "Finished sizes",
            '<p class="lead">Length × width are the finished sizes of the blank. Every part '
            "has a DXF and a STEP file named after its ID in <code>panels/</code>. The "
            '<a href="panels.html">panel machining sheets</a> show the drilling of each panel.</p>'
            '<div class="tscroll"><table class="cut"><thead><tr><th>ID</th><th>Part</th><th>Qty</th><th>Length</th>'
            "<th>Width</th><th>Thick</th><th>Material</th><th>Machining</th><th>Notes</th></tr></thead>"
            f"<tbody>{cut_table(rows, groups)}</tbody></table></div>"
            f'<div class="qty">{quantities(panels)}</div>'
            f'<p class="lead">Sheet counts assume {SHEET[0]:g} × {SHEET[1]:g} boards plus 30% waste.</p>',
        )
    )
    body.append(
        sheet(
            "hardware",
            "Hardware",
            "Schedule",
            '<div class="tscroll"><table><thead><tr><th>Item</th><th>Qty</th><th>Spec</th><th>Where</th></tr></thead>'
            f"<tbody>{hw}</tbody></table></div>",
        )
    )
    if notes:
        body.append(
            sheet(
                "notes",
                "Construction notes",
                "Assembly",
                f'<ol class="notes">{"".join(f"<li>{E(n)}</li>" for n in notes)}</ol>',
            )
        )
    index = (
        head(model.name + " · building plan")
        + EXTRA_CSS
        + "</style></head><body><div class='wrap'>"
        + "".join(body)
        + "</div></body></html>"
    )
    for f in captions:
        if not (model.out / "renders" / f).exists():
            raise SystemExit(f"render {f} not found in {model.out / 'renders'}: run woodwork fc-render first")
    return index, panels_page(rows, model.name, groups)


def write(model, index: str, panels: str, captions: dict[str, str] | None = None) -> Path:
    """Write plan/index.html and plan/panels.html and copy the renders next to them."""
    plan = model.out / "plan"
    if (plan / "renders").exists():
        shutil.rmtree(plan / "renders")
    (plan / "renders").mkdir(parents=True)
    for f in re.findall(r'src="renders/([^"]+)"', index):
        shutil.copyfile(model.out / "renders" / html.unescape(f), plan / "renders" / html.unescape(f))
    (plan / "index.html").write_text(index)
    (plan / "panels.html").write_text(panels)
    return plan / "index.html"
