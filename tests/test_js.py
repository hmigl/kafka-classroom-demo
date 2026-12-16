import json
import shutil
import subprocess
from pathlib import Path

import pytest

from common.clocks import compare

RAIZ = Path(__file__).parent.parent


@pytest.mark.skipif(shutil.which("node") is None, reason="node não instalado")
def test_layout_do_diagrama():
    r = subprocess.run(["node", "--test", "tests/js/layout.test.mjs"], cwd=RAIZ, capture_output=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout + r.stderr


@pytest.mark.skipif(shutil.which("node") is None, reason="node não instalado")
def test_toggle_do_gerador():
    r = subprocess.run(["node", "--test", "tests/js/gerador.test.mjs"], cwd=RAIZ, capture_output=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout + r.stderr


@pytest.mark.skipif(shutil.which("node") is None, reason="node não instalado")
def test_causal_do_diagrama():
    r = subprocess.run(["node", "--test", "tests/js/causal.test.mjs"], cwd=RAIZ, capture_output=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout + r.stderr


@pytest.mark.skipif(shutil.which("node") is None, reason="node não instalado")
def test_paridade_compare_python_e_js():
    casos = [
        ([2, 0, 0], [2, 1, 0]),  # T#2 → A#1
        ([2, 1, 0], [2, 0, 0]),  # ←
        ([2, 2, 0], [2, 0, 2]),  # A#2 ∥ C#2
        ([1, 2, 3], [1, 2, 3]),  # =
        ([0, 0, 0], [1, 0, 0]),
        ([2, 3, 0], [3, 3, 0]),
        ([2, 3, 0], [3, 0, 3]),
        ([4, 3, 3], [6, 3, 5]),
    ]
    script = (
        "const C = require('./observer/static/causal.js');"
        "const casos = JSON.parse(process.argv[1]);"
        "console.log(JSON.stringify(casos.map(([a, b]) => C.comparar(a, b))));"
    )
    r = subprocess.run(["node", "-e", script, json.dumps(casos)], cwd=RAIZ, capture_output=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout + r.stderr
    resultados_js = json.loads(r.stdout)
    resultados_py = [compare(a, b) for a, b in casos]
    assert resultados_js == resultados_py


@pytest.mark.skipif(shutil.which("node") is None, reason="node não instalado")
def test_script_do_dashboard_e_js_valido(tmp_path):
    # um SyntaxError (ex.: const declarado duas vezes) descarta o script inteiro e a página fica parada
    import re
    html = (RAIZ / "observer/static/index.html").read_text(encoding="utf-8")
    script = tmp_path / "pagina.js"
    script.write_text("\n".join(re.findall(r"<script>(.*?)</script>", html, re.S)), encoding="utf-8")
    r = subprocess.run(["node", "--check", str(script)], capture_output=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
