"""Design engine tests, including a regression against the hand-built attic plan."""

from __future__ import annotations

import math

import pytest

from conftest import variant
from woodwork.geometry import OffsetLine, TopLine, board_frame
from woodwork.parts import build_design
from woodwork.spec import parse_spec


def by_uid(design, uid):
    return design.by_uid(uid)


# --- regression: the numbers of the attic wardrobe plan made by hand --------------------
def test_attic_carcass_dimensions(attic):
    d, _ = attic
    assert round(by_uid(d, "side_left").size[0]) == 2400
    assert round(by_uid(d, "side_right").size[0]) == 1314
    assert round(by_uid(d, "bottom").size[0]) == 2264
    assert [round(by_uid(d, f"partition_{i}").size[0]) for i in (1, 2, 3)] == [2284, 1893, 1500]
    t1, t2 = by_uid(d, "top_1"), by_uid(d, "top_2")
    assert [round(x) for x in t1.face_lengths] == [876, 882]
    assert sorted(round(x) for x in t2.face_lengths) == [1758, 1765]


def test_attic_doors(attic):
    d, _ = attic
    sizes = {
        dr.part.uid: (round(dr.part.size[0]), *[round(h) for h in dr.part.edge_heights()]) for dr in d.doors
    }
    assert sizes["door_A1"] == (397, 2317, 2317)
    assert sizes["door_B1"] == (597, 2317, 1925)
    assert sizes["door_C1"] == (497, 1114, 723)
    assert sizes["door_D1"] == (397, 1530, 1218)
    assert [dr.hinge for dr in d.doors] == ["L", "R", "L", "L", "L"]
    assert sum(len(dr.hinge_z) for dr in d.doors) == 21


def test_attic_hardware(attic):
    d, _ = attic
    qty = {}
    for h in d.hardware:
        qty[h.name] = qty.get(h.name, 0) + h.qty
    assert qty["Concealed hinge, full overlay"] == 5
    assert qty["Concealed hinge, half overlay"] == 16
    assert qty["Shelf pins"] == 28
    assert qty["Drawer runners (pair)"] == 4


# --- geometry -------------------------------------------------------------------------
def test_offset_line_is_perpendicular_thickness():
    top = TopLine([(0, 2400), (900, 2400), (2300, 1300)])
    under = OffsetLine(top, 18)
    ang = math.atan(1100 / 1400)
    assert under(400) == pytest.approx(2382)
    assert top(2000) - under(2000) == pytest.approx(18 / math.cos(ang))


def test_board_frame_round_trip():
    prof = [(0, 0), (18, 0), (18, 1314), (0, 1300)]
    frame, outline, t, _ = board_frame(prof, -540, 0, (-1.0, 0.0))
    assert t == pytest.approx(18)
    for x, z in prof:
        w = frame.world(*_local(frame, (x, -540, z)))
        assert w == pytest.approx((x, -540, z))


def _local(frame, p):
    d = [p[i] - frame.origin[i] for i in range(3)]
    return (
        sum(d[i] * frame.U[i] for i in range(3)),
        sum(d[i] * frame.V[i] for i in range(3)),
        sum(d[i] * frame.N[i] for i in range(3)),
    )


@pytest.mark.parametrize("name", ["attic_data", "flat_data"])
def test_every_part_has_board_thickness(name, request):
    d = build_design(parse_spec(request.getfixturevalue(name)))
    for p in d.parts:
        assert p.thickness == pytest.approx(d.spec.materials[p.material].thickness, abs=0.01), p.uid


@pytest.mark.parametrize("name", ["attic_data", "flat_data"])
def test_machining_is_consistent(name, request):
    """Every hole maps back to its world position, lies on the board and does not collide."""
    d = build_design(parse_spec(request.getfixturevalue(name)))
    for p in d.parts:
        us = [q[0] for q in p.outline]
        vs = [q[1] for q in p.outline]
        holes = [o for o in p.ops if o.kind == "hole"]
        for o in holes:
            w = p.thickness if o.face == "A" else 0.0
            assert p.frame.world(o.u, o.v, w) == pytest.approx(o.world, abs=0.01), (p.uid, o.purpose)
            assert min(us) <= o.u <= max(us) and min(vs) <= o.v <= max(vs), (p.uid, o.purpose)
        for i, a in enumerate(holes):
            for b in holes[i + 1 :]:
                if math.hypot(a.u - b.u, a.v - b.v) < (a.d + b.d) / 2:
                    assert a.face != b.face and not (a.through or b.through), (p.uid, a.purpose, b.purpose)
                    assert a.depth + b.depth <= p.thickness - 2, (p.uid, a.purpose, b.purpose)


def test_shared_partition_hinges_are_staggered(attic):
    d, _ = attic
    a2 = next(x for x in d.doors if x.part.uid == "door_A2")
    b1 = next(x for x in d.doors if x.part.uid == "door_B1")
    assert a2.hinge_panel == b1.hinge_panel == "partition_1"
    assert min(abs(za - zb) for za in a2.hinge_z for zb in b1.hinge_z) >= 48


def test_flat_ceiling_single_top(flat_data):
    d = build_design(parse_spec(flat_data))
    tops = [p for p in d.parts if p.uid.startswith("top_")]
    assert (
        len(tops) == 1
        and not tops[0].face_lengths
        or tops[0].face_lengths[0] == pytest.approx(tops[0].face_lengths[1])
    )
    assert d.top(0) == 2500  # 2520 ceiling - 20 clearance


def test_mirrored_slope(attic_data):
    """Slope rising to the right: the generic engine handles any profile."""
    data = variant(attic_data, ceiling={"profile": [[0, 1300], [1400, 2400], [2300, 2400]]})
    data["columns"] = list(reversed(data["columns"]))
    for c in data["columns"]:
        c["fronts"]["hinges"] = ["R"] * c["fronts"]["doors"] if c["fronts"]["doors"] == 1 else ["L", "R"]
    d = build_design(parse_spec(data))
    assert round(by_uid(d, "side_left").size[0]) == 1314
    assert round(by_uid(d, "side_right").size[0]) == 2400
    from woodwork.rules import check

    assert not [f for f in check(d) if f.severity == "error"]


def test_back_split_fits_sheet(attic):
    d, _ = attic
    L, W = d.spec.sheet
    backs = [p for p in d.parts if p.group == "back"]
    assert len(backs) == 2
    for p in backs:
        a, b = p.size
        assert (a <= W and b <= L) or (a <= L and b <= W)
