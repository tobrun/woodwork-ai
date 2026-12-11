from __future__ import annotations

import pytest

from conftest import variant
from woodwork.spec import SpecError, parse_spec


def test_example_parses(attic_data):
    s = parse_spec(attic_data)
    assert s.width == 2300 and s.depth == 560
    assert s.carcass_depth == 540
    assert s.inner_depth == 532
    assert s.partition_centers() == [800, 1400, 1900]
    assert [round(b - a) for a, b in s.column_bounds()] == [773, 582, 482, 373]


def test_column_widths_must_add_up(attic_data):
    with pytest.raises(SpecError, match="add up to"):
        parse_spec(variant(attic_data, width=2400))


def test_one_hinge_side_per_door(attic_data):
    d = variant(attic_data)
    d["columns"][0]["fronts"] = {"doors": 2, "hinges": ["L"]}
    with pytest.raises(SpecError, match="one hinge side per door"):
        parse_spec(d)


def test_profile_must_increase(attic_data):
    d = variant(attic_data, ceiling={"profile": [[0, 2400], [0, 2300]]})
    with pytest.raises(SpecError, match="strictly increasing"):
        parse_spec(d)


def test_unknown_interior_item(attic_data):
    d = variant(attic_data)
    d["columns"][0]["interior"].append({"type": "trouser_rack"})
    with pytest.raises(SpecError, match="unknown interior item"):
        parse_spec(d)


def test_flat_ceiling_shorthand(attic_data):
    d = variant(attic_data, ceiling=2500)
    s = parse_spec(d)
    assert s.ceiling == ((0.0, 2500.0), (2300.0, 2500.0))


def test_error_names_the_field(attic_data):
    d = variant(attic_data)
    d["columns"][1]["interior"][0]["z"] = "high"
    with pytest.raises(SpecError, match=r"columns\[1\]\.interior\[0\]\.z"):
        parse_spec(d)
