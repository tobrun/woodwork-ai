"""Build the CNC model of a closet in FreeCAD from parts.json. Runs inside freecadcmd.

    WOODWORK_PARTS=out/parts.json WOODWORK_OUT=out/cnc freecadcmd src/woodwork/freecad_build.py

`woodwork cnc SPEC` sets these for you. Every part becomes a machined solid
(holes, pockets, edge holes cut), with STEP and DXF per part, an assembly STEP,
an STL preview, the .FCStd document and manifest.json.
"""

from __future__ import annotations

import json
import os
import sys


def _setup_path() -> None:
    src = os.environ.get("WOODWORK_SRC")
    if not src:
        here = globals().get("__file__")
        src = os.path.dirname(os.path.dirname(os.path.abspath(here))) if here else os.getcwd()
    if src not in sys.path:
        sys.path.insert(0, src)


def build(parts_json: str, out_dir: str) -> dict:
    from woodwork.fc import Model, Panel
    from woodwork.parts import Op

    with open(parts_json) as fh:
        data = json.load(fh)
    model = Model(data["name"])
    mats = data["materials"]
    for p in data["parts"]:
        fr = p["frame"]
        panel = Panel(
            name=p["name"],
            outline=[tuple(q) for q in p["outline"]],
            thickness=p["thickness"],
            origin=tuple(fr["origin"]),
            U=tuple(fr["U"]),
            V=tuple(fr["V"]),
            material=mats[p["material"]]["name"],
            cut_id=f"{p['cut_id']}-{p['uid']}",
            qty_group=p["cut_id"],
            world_profile=[tuple(q) for q in p["profile"]],
            y_range=(p["y0"], p["y1"]),
            notes=p["notes"],
        )
        for o in p["ops"]:
            panel.ops.append(
                Op(
                    o["kind"],
                    o["face"],
                    o["u"],
                    o["v"],
                    d=o.get("d", 0.0),
                    depth=o.get("depth", 0.0),
                    u1=o.get("u1"),
                    v1=o.get("v1"),
                    direction=tuple(o["direction"]) if o.get("direction") else None,
                    purpose=o.get("purpose", ""),
                    through=o.get("through", False),
                )
            )
        model.add(panel)
    model.hardware = [{k: h[k] for k in ("name", "spec", "where", "qty")} for h in data["hardware"]]
    # Mitred tops are rounded to 0.01 mm in parts.json, which leaves slivers of a few mm3 against the back.
    return model.export(out_dir, overlap_tolerance=200.0)


def _report(result: dict) -> None:
    """Hand the result to the woodwork CLI (file) and print it for interactive use."""
    path = os.environ.get("WOODWORK_RESULT_FILE")
    if path:
        with open(path, "w") as fh:
            json.dump(result, fh)
    print("WOODWORK_RESULT " + json.dumps(result))


def main() -> None:
    _setup_path()
    parts_json = os.environ.get("WOODWORK_PARTS")
    out_dir = os.environ.get("WOODWORK_OUT")
    if not parts_json or not out_dir:
        raise SystemExit("set WOODWORK_PARTS and WOODWORK_OUT")
    manifest = build(parts_json, out_dir)
    bad = [p for p in manifest["panels"] if not p["valid"]]
    _report(
        {"panels": len(manifest["panels"]), "invalid": len(bad), "out": out_dir, "checks": manifest["checks"]}
    )


if os.environ.get("WOODWORK_PARTS"):
    main()
