"""L3 sin red ni key: parseo y flujo con juez simulado."""

import qa_agent.l3 as l3
from qa_agent.l3 import JUDGE_PROMPT, parse_findings


def test_prompt_fija_criterios_explicitos():
    for criterio in ("WCAG 1.4.3", "WCAG 1.1.1", "WCAG 3.3.2", "Nielsen 9"):
        assert criterio in JUDGE_PROMPT


def test_juez_usa_razonamiento_como_respaldo(monkeypatch):
    import io
    import json as _json
    import urllib.request as _url

    payload = {
        "choices": [
            {"message": {"content": None, "reasoning": "major - x - y"}, "finish_reason": "length"}
        ]
    }

    class _Fake:
        def __enter__(self):
            return io.BytesIO(_json.dumps(payload).encode())

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(_url, "urlopen", lambda req, timeout: _Fake())
    assert l3.judge(b"png", "m", "k") == "major - x - y"


def test_parseo_clasifica_severidad():
    text = (
        "blocker - sin alt en logo - cabecera\n"
        "major - contraste bajo en aviso - cuerpo\n"
        "nota sin formato que se ignora\n"
        "minor - input sin etiqueta - formulario"
    )
    findings = parse_findings(text)
    assert [f.severity for f in findings] == ["blocker", "major", "minor"]
    assert all(f.rule == "ux-vision" for f in findings)


def test_parseo_vacio_sin_hallazgos():
    assert parse_findings("todo bien, sin problemas") == []


def test_l3_sin_key_es_blocker(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    report = l3.run_l3("http://127.0.0.1:9", shot_dir=tmp_path)
    assert not report.passed
    assert report.findings[0].rule == "ux-key"


def test_l3_flujo_con_juez_simulado(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    def _fake_shot(url, out, auth=None):
        out.write_bytes(b"png")
        return out

    monkeypatch.setattr(l3, "screenshot", _fake_shot)
    monkeypatch.setattr(l3, "judge", lambda image, model, key: "major - boton sin texto - cabecera")
    report = l3.run_l3("http://x", pages=["http://x/a"], shot_dir=tmp_path)
    assert report.passed  # major no bloquea
    assert report.findings[0].where == "http://x/a :: cabecera"


def test_screenshot_real_archivo_local(tmp_path):
    page = tmp_path / "p.html"
    page.write_text("<html><body><h1>Hola</h1></body></html>")
    out = tmp_path / "shot.png"
    l3.screenshot(page.as_uri(), out)
    assert out.exists() and out.stat().st_size > 0
