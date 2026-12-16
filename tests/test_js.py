import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).parent.parent


@pytest.mark.skipif(shutil.which("node") is None, reason="node não instalado")
def test_layout_do_diagrama():
    r = subprocess.run(["node", "--test", "tests/js/layout.test.mjs"], cwd=RAIZ, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


@pytest.mark.skipif(shutil.which("node") is None, reason="node não instalado")
def test_toggle_do_gerador():
    r = subprocess.run(["node", "--test", "tests/js/gerador.test.mjs"], cwd=RAIZ, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
