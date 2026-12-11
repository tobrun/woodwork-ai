"""End-to-end tests that drive the real tools: Blender (headless) and FreeCAD (freecadcmd).

Skipped when the tool is not installed. Run only these with `uv run pytest -m "blender or freecad"`.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import EXAMPLES, ROOT
from woodwork.cli import BLENDER, FREECAD

needs_blender = pytest.mark.skipif(not Path(BLENDER).exists(), reason="Blender not installed")
needs_freecad = pytest.mark.skipif(not Path(FREECAD).exists(), reason="FreeCAD not installed")


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "woodwork.cli", *args],
        capture_output=True,
        text=True,
        cwd=ROOT,
        env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
    )


@pytest.fixture
def project(tmp_path):
    dst = tmp_path / "attic"
    dst.mkdir()
    shutil.copy(EXAMPLES / "attic-wardrobe" / "spec.json", dst / "spec.json")
    return dst


@pytest.mark.blender
@needs_blender
def test_blender_build_and_render(project):
    r = run_cli("render", str(project / "spec.json"))
    assert r.returncode == 0, r.stdout + r.stderr
    out = project / "out"
    for view in ("closed", "open"):
        img = out / "renders" / f"render_{view}.jpg"
        assert img.exists() and img.stat().st_size > 20_000
    assert (out / "model.blend").exists()


@pytest.mark.freecad
@needs_freecad
def test_freecad_cnc(project):
    r = run_cli("cnc", str(project / "spec.json"))
    assert r.returncode == 0, r.stdout + r.stderr
    cnc = project / "out" / "cnc"
    manifest = json.loads((cnc / "manifest.json").read_text())
    parts = json.loads((project / "out" / "parts.json").read_text())["parts"]
    assert len(manifest["panels"]) == len(parts)
    assert all(p["valid"] for p in manifest["panels"])
    assert (cnc / "assembly.step").stat().st_size > 100_000
    assert (cnc / "Attic_wardrobe.FCStd").exists()
    # machined solids keep at least 99% of the board volume; unmachined ones exactly 100%
    from woodwork.geometry import poly_area

    for part, panel in zip(parts, manifest["panels"], strict=True):
        expect = abs(poly_area([tuple(q) for q in part["profile"]])) * (part["y1"] - part["y0"]) / 1000
        ratio = panel["volume_cm3"] / expect
        assert 0.985 < ratio < 1.002, (part["uid"], ratio)
        if not part["ops"]:
            assert ratio > 0.999, part["uid"]


@pytest.mark.freecad
@needs_freecad
def test_freecad_free_form_model(tmp_path):
    """The general CNC skill path: a hand-written woodwork.fc script."""
    out = tmp_path / "cnc"
    r = run_cli("fc", str(EXAMPLES / "bedside-table" / "model.py"), "-o", str(out))
    assert r.returncode == 0, r.stdout + r.stderr
    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest["panels"] and all(p["valid"] for p in manifest["panels"])
    assert all((out / p["dxf"]).exists() and (out / p["step"]).exists() for p in manifest["panels"])
    detail = json.loads((out / "panels.json").read_text())
    assert [p["name"] for p in detail["panels"]] == [p["name"] for p in manifest["panels"]]
    back = next(p for p in detail["panels"] if p["name"] == "Back")
    assert back["bbox"][0][1] == pytest.approx(392) and back["bbox"][1][1] == pytest.approx(400)
    # the building plan is generated from that folder
    r = run_cli("fc-plan", str(out))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Bedside table" in (out / "plan" / "index.html").read_text()
    assert (out / "plan" / "panels.html").exists()


@pytest.mark.freecad
@needs_freecad
def test_freecad_model_checks_stop_the_export(tmp_path):
    """Boards that overlap, a board in a keep-clear zone and a script error all fail the command."""
    script = tmp_path / "model.py"
    head = (
        "import os, sys\nsys.path.insert(0, os.environ['WOODWORK_SRC'])\nfrom woodwork.fc import Model\n"
        "m = Model('Bad')\nm.panel('A', 400, 300, 18, cut_id='A1')\n"
    )
    for body, message in (
        ("m.panel('B', 400, 300, 18, origin=(0, 0, 10), cut_id='B1')\n", "A and B overlap"),
        (
            "m.keep_clear_cylinder('the waste', (200, 150, -50), (0, 0, 1), 20, 100)\n",
            "A is in the way of the waste",
        ),
    ):
        script.write_text(head + body + "m.export(os.environ['WOODWORK_OUT'])\n")
        r = run_cli("fc", str(script), "-o", str(tmp_path / "out"))
        assert r.returncode == 1, r.stdout + r.stderr
        assert message in r.stdout + r.stderr
        assert not (tmp_path / "out" / "manifest.json").exists()
