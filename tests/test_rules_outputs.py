"""Design rules, cut list, DXF and plan output."""

from __future__ import annotations

import re

from conftest import variant
from woodwork.cutlist import assign_cut_ids, quantities, to_csv
from woodwork.dxf import part_dxf
from woodwork.parts import build_design
from woodwork.plan import render_plan
from woodwork.plan.sheets import render_sheets
from woodwork.rules import check
from woodwork.spec import parse_spec


def findings(data):
    return {f.code for f in check(build_design(parse_spec(data)))}


def test_example_has_no_errors_or_warnings(attic_data, flat_data):
    for data in (attic_data, flat_data):
        sev = {f.severity for f in check(build_design(parse_spec(data)))}
        assert sev <= {"info"}


def test_hinge_on_low_side_is_an_error(attic_data):
    d = variant(attic_data)
    d["columns"][3]["fronts"]["hinges"] = ["R"]
    assert "hinge-low-side" in findings(d)


def test_hinge_without_panel_is_an_error(attic_data):
    d = variant(attic_data)
    d["columns"][0]["fronts"]["hinges"] = ["L", "L"]
    assert "hinge-no-panel" in findings(d)


def test_rail_too_close_to_shelf(attic_data):
    d = variant(attic_data)
    d["columns"][0]["interior"][1]["z"] = 2030
    assert "rail-clearance" in findings(d)


def test_shelf_above_top(attic_data):
    d = variant(attic_data)
    d["columns"][3]["interior"][4]["z"] = 1290
    assert "shelf-above-top" in findings(d)


def test_wide_door_warning(attic_data):
    d = variant(attic_data)
    d["columns"][0]["fronts"] = {"doors": 1, "hinges": ["L"]}
    assert "door-wide" in findings(d)


def test_part_too_big_for_sheet(attic_data):
    d = variant(attic_data, sheet={"length": 2000, "width": 1000})
    assert "part-too-big" in findings(d)


def test_cut_ids_cover_every_part(attic):
    design, rows = attic
    assert sum(r.qty for r in rows) == len(design.parts)
    assert len({r.cut_id for r in rows}) == len(rows)
    assert all(p.cut_id for p in design.parts)
    csv = to_csv(rows, design)
    assert csv.splitlines()[0].startswith("id,part,qty")
    q = quantities(design, rows)
    assert q["carcass"]["sheets"] >= 3


def test_dxf_layers_match_ops(attic):
    design, _ = attic
    p = design.by_uid("partition_3")
    text = part_dxf(p)
    assert text.startswith("0\nSECTION")
    assert text.rstrip().endswith("EOF")
    circles = text.count("\nCIRCLE\n")
    assert circles == sum(1 for o in p.ops if o.kind == "hole")
    assert re.search(r"\nB_DRILL_D5_Z8\n", text)
    assert "\nEDGE_DRILL_D8_Z25\n" in text


def test_plan_renders_complete(attic):
    design, rows = attic
    page = render_plan(design, rows, check(design), date="2026-01-01")
    assert "{{" not in page
    for r in rows:
        assert f">{r.cut_id}<" in page
    assert "hinge on their high side" in page
    sheets = render_sheets(design, rows)
    assert sheets.count("<article>") == len(rows)


def test_plan_shows_design_errors(attic_data):
    d = variant(attic_data)
    d["columns"][3]["fronts"]["hinges"] = ["R"]
    design = build_design(parse_spec(d))
    rows = assign_cut_ids(design)
    page = render_plan(design, rows, check(design))
    assert 'id="design-check"' in page and "hits it" in page
