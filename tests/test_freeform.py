"""The free-form path: woodwork.fc helpers that need no FreeCAD, and the plan built from panels.json."""

from __future__ import annotations

import json

import pytest

from woodwork.fc import Model, dowel, spread
from woodwork.plan import freeform

T = 18.0


def carcass() -> tuple[Model, dict]:
    """Two sides with a bottom between them. x right, y = 0 at the back, front at -300, z up."""
    m = Model("Test box")
    upright = {"U": (0, 0, 1), "V": (0, -1, 0)}  # N = +x: face A looks right
    left = m.panel("Side left", 400, 300, T, origin=(0, 0, 0), cut_id="S1", **upright)
    right = m.panel("Side right", 400, 300, T, origin=(500 - T, 0, 0), cut_id="S1", **upright)
    bottom = m.panel("Bottom", 500 - 2 * T, 300, T, origin=(T, -300, 0), cut_id="B1")
    return m, {"left": left, "right": right, "bottom": bottom}


def test_spread():
    assert spread(0, 300, 3, 40) == [40, 150, 260]
    assert spread(0, 300, 1, 40) == [150]


def test_dowel_drills_both_boards_at_the_same_world_point():
    m, b = carcass()
    for y in spread(-300, 0, 3, 40):
        dowel(b["left"], b["bottom"], (T, y, T / 2))
        dowel(b["right"], b["bottom"], (500 - T, y, T / 2))
    face = [o for o in b["left"].ops if o.kind == "hole"]
    edge = [o for o in b["bottom"].ops if o.kind == "edge_hole"]
    assert len(face) == 3 and len(edge) == 6
    assert {o.face for o in face} == {"A"}  # the inner face of the left side looks right
    assert {o.face for o in b["right"].ops} == {"B"}
    assert {o.direction for o in edge} == {(1, 0), (-1, 0)}
    assert m.machining_problems() == []


def test_dowel_rejects_a_point_that_is_not_on_the_joint():
    m, b = carcass()
    # a divider drawn through the bottom, so the bottom's top face crosses it away from its edges
    sunk = m.panel("Divider", 400, 300, T, origin=(200, 0, 0), U=(0, 0, 1), V=(0, -1, 0))
    with pytest.raises(ValueError, match="not on a face"):
        dowel(b["left"], b["bottom"], (T + 5, -100, T / 2))
    with pytest.raises(ValueError, match="not in the middle"):
        dowel(b["left"], b["bottom"], (T, -100, T))
    with pytest.raises(ValueError, match="not on an edge"):
        dowel(b["bottom"], sunk, (200 + T / 2, -100, T))


def test_machining_problems_finds_meeting_and_overlapping_holes():
    m, b = carcass()
    side = b["left"]
    side.drill(100, 100, 8, 12, face="A", purpose="dowel")
    side.drill(102, 100, 5, 12, face="B", purpose="shelf pin")  # 12 + 12 > 18: they meet
    side.drill(200, 100, 8, 12, face="A", purpose="dowel")
    side.drill(205, 100, 8, 12, face="A", purpose="dowel")  # overlap on one face
    side.drill(300, 100, 5, 8, face="A", purpose="shelf pin")
    side.drill(300, 100, 5, 8, face="B", purpose="shelf pin")  # 8 + 8 = 16: fine in 18
    found = m.machining_problems()
    assert len(found) == 2
    assert any("opposite holes meet" in f for f in found) and any("holes overlap" in f for f in found)


def exported(tmp_path, meta=None) -> freeform.SimpleNamespace:
    """panels.json as Model.export writes it, without FreeCAD: rectangles have an exact bbox."""
    m, b = carcass()
    dowel(b["left"], b["bottom"], (T, -150, T / 2))
    b["bottom"].outline = [(0, 0), (464, 0), (464, 300), (300, 300), (300, 200), (0, 200)]  # notched
    b["bottom"].notes.append("Notch for the pipe.")
    panels = []
    for p in m.panels:
        corners = [
            tuple(p.origin[k] + u * p.U[k] + v * p.V[k] + w * p.N[k] for k in range(3))
            for u, v in p.outline
            for w in (0, p.thickness)
        ]
        panels.append(
            {
                "name": p.name,
                "cut_id": p.cut_id,
                "material": p.material,
                "thickness": p.thickness,
                "outline": p.outline,
                "origin": p.origin,
                "U": p.U,
                "V": p.V,
                "N": p.N,
                "world_profile": None,
                "ops": [o.as_dict() for o in p.ops],
                "notes": p.notes,
                "bbox": [
                    [min(c[k] for c in corners) for k in range(3)],
                    [max(c[k] for c in corners) for k in range(3)],
                ],
                "dxf": f"panels/{p.cut_id}__{p.name}.dxf",
                "step": f"panels/{p.cut_id}__{p.name}.step",
            }
        )
    hardware = [{"name": "Dowels", "spec": "Ø8 × 35", "where": "all joints", "qty": 1}]
    (tmp_path / "panels.json").write_text(
        json.dumps(
            {"name": m.name, "units": "mm", "meta": meta or {}, "hardware": hardware, "panels": panels}
        )
    )
    return freeform.load(tmp_path)


def test_plan_from_panels_json(tmp_path):
    model = exported(tmp_path, {"plan": {"intro": "A <test> box.", "site_checks": ["Measure the niche."]}})
    index, sheets = freeform.render(model, "B")
    rows = freeform.cut_rows(model.panels)
    assert [(r.cut_id, r.qty, r.name) for r in rows] == [("S1", 2, "Side"), ("B1", 1, "Bottom")]
    assert rows[0].differs  # only the left side is drilled
    assert "A &lt;test&gt; box." in index and "Measure the niche." in index
    assert "Shaped parts" in index and "Notch for the pipe." in index
    assert "cut to outline, 1 edge hole" in index
    assert ">B</dd>" in index and "Dowels" in index
    assert sheets.count("<article>") == 2
    path = freeform.write(model, index, sheets)
    assert path.exists() and (path.parent / "panels.html").exists()


def test_plan_refuses_one_cut_id_for_different_boards(tmp_path):
    model = exported(tmp_path)
    model.panels[1].size = (400, 250)
    with pytest.raises(SystemExit, match="S1 is used for different boards"):
        freeform.cut_rows(model.panels)


def test_cut_span_follows_a_notched_outline(tmp_path):
    bottom = exported(tmp_path).panels[2]
    assert freeform.cut_span(bottom, T + 100) == (-300, -100)  # through the notch
    assert freeform.cut_span(bottom, T + 400) == (-300, 0)
    assert freeform.cut_span(bottom, 5) is None
