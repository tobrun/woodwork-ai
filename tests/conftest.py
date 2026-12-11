from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from woodwork.cutlist import assign_cut_ids
from woodwork.parts import build_design
from woodwork.spec import parse_spec

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"


def load_example(name: str) -> dict:
    return json.loads((EXAMPLES / name / "spec.json").read_text())


@pytest.fixture
def attic_data() -> dict:
    return load_example("attic-wardrobe")


@pytest.fixture
def flat_data() -> dict:
    return load_example("flat-wardrobe")


@pytest.fixture
def attic(attic_data):
    design = build_design(parse_spec(attic_data))
    rows = assign_cut_ids(design)
    return design, rows


def variant(data: dict, **changes) -> dict:
    d = copy.deepcopy(data)
    d.update(changes)
    return d
