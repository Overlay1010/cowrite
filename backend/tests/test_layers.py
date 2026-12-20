"""폴더끼리 부르는 방향: models ← harmony ← generate · arrange ← tools ← agent ← api. 거꾸로 부르면 순환 import가 된다."""

import re
import subprocess
import sys
from pathlib import Path

import pytest

APP = Path(__file__).parent.parent / "app"
LEVEL = {"models": 0, "harmony": 1, "midi_io": 1, "store": 1, "generate": 2, "arrange": 2, "tools": 3, "agent": 4, "api": 5}


def test_no_folder_calls_upward():
    wrong = [
        f"{path.relative_to(APP)} → app.{other}"
        for name, level in LEVEL.items()
        for path in (APP / name).rglob("*.py")
        for other in re.findall(r"^\s*(?:from|import) app\.(\w+)", path.read_text("utf-8"), re.M)
        if LEVEL.get(other, 0) > level
    ]
    assert not wrong


@pytest.mark.parametrize("module", ["app.generate.melody", "app.generate.bass", "app.generate.chords", "app.arrange.review", "app.tools.samples"])
def test_module_loads_first(module):
    done = subprocess.run([sys.executable, "-c", f"import {module}"], cwd=APP.parent, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-500:]
