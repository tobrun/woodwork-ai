"""woodwork command line. Run `uv run woodwork --help`."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from . import cutlist, plan, rules
from .dxf import part_dxf
from .parts import build_design
from .plan.sheets import render_sheets
from .spec import SpecError, load_spec

SRC = Path(__file__).resolve().parent.parent  # .../src
PKG = Path(__file__).resolve().parent
BLENDER = os.environ.get("BLENDER_BIN", "/Applications/Blender.app/Contents/MacOS/Blender")
FREECAD = os.environ.get("FREECAD_CMD", "/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd")


def _out_dir(spec_path: Path, out: str | None) -> Path:
    return Path(out) if out else spec_path.parent / "out"


def _run_tool(cmd: list[str], env: dict | None = None) -> dict:
    """Run Blender or freecadcmd. The script writes its result JSON to WOODWORK_RESULT_FILE;
    stdout is only used for error reporting (OCCT interleaves trace output into it)."""
    with tempfile.TemporaryDirectory() as tmp:
        result_file = Path(tmp) / "result.json"
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            env={**os.environ, **(env or {}), "WOODWORK_RESULT_FILE": str(result_file)},
        )
        result = json.loads(result_file.read_text()) if result_file.exists() else None
    if proc.returncode != 0 or result is None:
        tail = "\n".join((proc.stdout + "\n" + proc.stderr).strip().splitlines()[-30:])
        raise SystemExit(f"{Path(cmd[0]).name} failed (exit {proc.returncode}):\n{tail}")
    return result


_NOISE = ("FreeCAD ", "(C) ", "FreeCAD is free", "OCCT", "*", "Step File", "\x1b[", "WOODWORK_RESULT")


def _user_line(line: str) -> bool:
    """Drop FreeCAD banners and OCCT/STEP trace output, keep what the script printed."""
    s = line.strip()
    return bool(s) and not s.startswith(_NOISE) and "\x1b[" not in s and "OCCT" not in s


def cmd_build(spec_path: Path, out: Path, quiet: bool = False):
    spec = load_spec(spec_path)
    design = build_design(spec)
    rows = cutlist.assign_cut_ids(design)
    findings = rules.check(design)
    out.mkdir(parents=True, exist_ok=True)
    (out / "parts.json").write_text(json.dumps(design.as_dict(), indent=1))
    (out / "cutlist.csv").write_text(cutlist.to_csv(rows, design))
    (out / "findings.json").write_text(json.dumps([f.as_dict() for f in findings], indent=2))
    dxf_dir = out / "dxf"
    if dxf_dir.exists():
        shutil.rmtree(dxf_dir)
    dxf_dir.mkdir()
    for p in design.parts:
        (dxf_dir / f"{p.cut_id}__{p.uid}.dxf").write_text(part_dxf(p))
    if not quiet:
        print(f"{spec.name}: {len(design.parts)} parts in {len(rows)} cut-list lines -> {out}")
        for f in findings:
            print(f"  [{f.severity}] {f.message}")
    return spec, design, rows, findings


def cmd_render(out: Path) -> dict:
    blend = out / "model.blend"
    return _run_tool(
        [
            BLENDER,
            "-b",
            "--factory-startup",
            "-P",
            str(PKG / "blender_build.py"),
            "--",
            str(out / "parts.json"),
            "--render",
            str(out / "renders"),
            "--save",
            str(blend),
        ]
    )


def cmd_plan(design, rows, findings, out: Path, revision: str) -> Path:
    plan_dir = out / "plan"
    plan_dir.mkdir(parents=True, exist_ok=True)
    renders = []
    for view, alt, cap in (
        ("closed", "Wardrobe with the fronts closed", "Fronts closed."),
        ("open", "Wardrobe interior with the fronts removed", "Fronts removed."),
    ):
        src = out / "renders" / f"render_{view}.jpg"
        if src.exists():
            shutil.copy(src, plan_dir / src.name)
            renders.append((src.name, alt, cap))
    page = plan.render_plan(design, rows, findings, renders, revision=revision)
    (plan_dir / "panels.html").write_text(render_sheets(design, rows))
    return plan.write_plan(plan_dir, page)


def cmd_cnc(out: Path) -> dict:
    cnc = out / "cnc"
    if cnc.exists():
        shutil.rmtree(cnc)
    cnc.mkdir(parents=True)
    return _run_tool(
        [FREECAD, str(PKG / "freecad_build.py")],
        {
            "WOODWORK_PARTS": str((out / "parts.json").resolve()),
            "WOODWORK_OUT": str(cnc.resolve()),
            "WOODWORK_SRC": str(SRC),
        },
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="woodwork", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, help_ in (
        ("validate", "check a spec against the design rules"),
        ("build", "write parts.json, cutlist.csv, findings.json and per-part DXF"),
        ("render", "build, then render and save the Blender model headless"),
        ("plan", "build, then write the carpenter's HTML building plan"),
        ("cnc", "build, then generate the FreeCAD CNC model (STEP, DXF, FCStd)"),
        ("all", "build, render, plan and cnc"),
        ("mcp-snippet", "print Python for the Blender MCP to build the model live"),
    ):
        p = sub.add_parser(name, help=help_)
        p.add_argument("spec", type=Path)
        p.add_argument("-o", "--out", help="output folder (default: <spec folder>/out)")
        p.add_argument("--rev", default="A", help="plan revision letter")
    p = sub.add_parser("fc", help="run a FreeCAD script (freecadcmd) with woodwork importable")
    p.add_argument("script", type=Path)
    p.add_argument("-o", "--out", required=True, help="output folder, passed as WOODWORK_OUT")
    p = sub.add_parser(
        "fc-render", help="render a free-form model in its room (Model.meta['scene']) with Blender"
    )
    p.add_argument("out", type=Path, help="output folder of the model (holds panels.json and assembly.obj)")
    p.add_argument("--samples", type=int, default=96, help="Cycles samples; 24 is enough for a quick look")
    p = sub.add_parser("fc-plan", help="write the building plan and panel sheets of a free-form model")
    p.add_argument("out", type=Path, help="output folder of the model (holds panels.json)")
    p.add_argument("--rev", default="A", help="plan revision letter")
    p = sub.add_parser("preview", help="render a FreeCAD assembly (.obj or .stl) to PNG with Blender")
    p.add_argument("stl", type=Path, metavar="mesh")
    p.add_argument("png", type=Path)
    args = ap.parse_args(argv)

    try:
        if args.cmd == "fc":
            out = Path(args.out).resolve()
            out.mkdir(parents=True, exist_ok=True)
            proc = subprocess.run(
                [FREECAD, str(args.script.resolve())],
                env={**os.environ, "WOODWORK_SRC": str(SRC), "WOODWORK_OUT": str(out)},
                capture_output=True,
                text=True,
            )
            sys.stdout.write("\n".join(line for line in proc.stdout.splitlines() if _user_line(line)) + "\n")
            sys.stderr.write(proc.stderr)
            # freecadcmd exits 0 even when the script raised; the output folder is then stale.
            failed = "Exception while processing file" in proc.stdout + proc.stderr
            return 1 if failed else proc.returncode
        if args.cmd == "fc-render":
            r = _run_tool(
                [
                    BLENDER,
                    "-b",
                    "--factory-startup",
                    "-P",
                    str(PKG / "blender_scene.py"),
                    "--",
                    str(args.out.resolve()),
                ],
                env={"WOODWORK_SAMPLES": str(args.samples)},
            )
            print(f"  renders: {', '.join(r['renders'])}\n  blender: {r['blend']}")
            return 0
        if args.cmd == "fc-plan":
            from .plan import freeform

            model = freeform.load(args.out.resolve())
            print(f"  plan: {freeform.write(model, *freeform.render(model, args.rev))}")
            return 0
        if args.cmd == "preview":
            r = _run_tool(
                [
                    BLENDER,
                    "-b",
                    "--factory-startup",
                    "-P",
                    str(PKG / "blender_preview.py"),
                    "--",
                    str(args.stl.resolve()),
                    str(args.png.resolve()),
                ]
            )
            print(json.dumps(r))
            return 0

        spec_path = args.spec.resolve()
        out = _out_dir(spec_path, args.out).resolve()
        if args.cmd == "mcp-snippet":
            cmd_build(spec_path, out, quiet=True)
            print(
                f'ns = {{"__name__": "woodwork"}}\n'
                f'exec(open("{PKG / "blender_build.py"}").read(), ns)\n'
                f'result = ns["build"]("{out / "parts.json"}")\n'
                f'result["renders"] = ns["render"]("{out / "renders"}")\n'
                f'result["view"] = ns["show"](fronts=True)  # show(fronts=False) shows the interior'
            )
            return 0
        spec, design, rows, findings = cmd_build(spec_path, out, quiet=args.cmd == "validate")
        if args.cmd == "validate":
            for f in findings:
                print(f"[{f.severity}] {f.code}: {f.message}")
            if not findings:
                print("No findings.")
            return 1 if rules.has_errors(findings) else 0
        if args.cmd in ("render", "all"):
            r = cmd_render(out)
            print(f"  renders: {', '.join(r['renders'].values())}\n  blender: {r['saved']}")
        if args.cmd in ("plan", "all"):
            print(f"  plan: {cmd_plan(design, rows, findings, out, args.rev)}")
        if args.cmd in ("cnc", "all"):
            r = cmd_cnc(out)
            print(f"  cnc: {r['panels']} panels, {r['invalid']} invalid -> {r['out']}")
            for c in r["checks"]:
                print(f"  [cnc] {c}")
            if r["invalid"]:
                return 1
        return 1 if rules.has_errors(findings) else 0
    except SpecError as e:
        print(f"spec error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
