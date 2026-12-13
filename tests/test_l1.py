"""L1 contra servidor local y specs sinteticas: determinista, sin red."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from qa_agent.l1 import Target, run_l1


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        if self.path == "/noroot":
            self.send_response(405)
            self.end_headers()
            return
        if self.path == "/privado":
            if self.headers.get("Authorization") != "Basic dTpw":
                self.send_response(401)
                self.end_headers()
                return
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):  # noqa: ANN002, ANN202
        pass


@pytest.fixture()
def base_url():
    server = HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def _spec(paths: dict) -> dict:
    return {"openapi": "3.1.0", "info": {"title": "t", "version": "1"}, "paths": paths}


def test_l1_pasa_con_spec_sana(base_url, tmp_path):
    spec = _spec(
        {
            "/items": {
                "get": {
                    "operationId": "list",
                    "security": [{}],
                    "responses": {"200": {"description": "ok"}},
                }
            }
        }
    )
    path = tmp_path / "openapi.json"
    path.write_text(json.dumps(spec))
    report = run_l1(Target(base_url, str(path)))
    assert report.passed, report.as_dict()


def test_l1_bloquea_sin_responses(base_url, tmp_path):
    spec = _spec({"/items": {"post": {"operationId": "create"}}})
    path = tmp_path / "openapi.json"
    path.write_text(json.dumps(spec))
    report = run_l1(Target(base_url, str(path)))
    assert not report.passed
    assert any(f.rule == "op-responses" for f in report.findings)


def test_l1_cita_estandar_en_hallazgo(base_url, tmp_path):
    spec = _spec({"/items": {"post": {"operationId": "create"}}})
    path = tmp_path / "openapi.json"
    path.write_text(json.dumps(spec))
    report = run_l1(Target(base_url, str(path)))
    tagged = [f for f in report.findings if f.rule == "op-responses"]
    assert tagged and tagged[0].detail.startswith("[OpenAPI]")


def test_l1_bloquea_base_caida(tmp_path):
    spec = _spec({"/items": {"get": {"operationId": "l", "responses": {"200": {}}}}})
    path = tmp_path / "openapi.json"
    path.write_text(json.dumps(spec))
    report = run_l1(Target("http://127.0.0.1:9", str(path), timeout_s=0.5))
    assert not report.passed
    assert any(f.rule == "base-reachable" for f in report.findings)


def test_base_con_405_no_bloquea(base_url, tmp_path):
    spec = _spec({"/items": {"get": {"operationId": "l", "responses": {"200": {}}}}})
    path = tmp_path / "openapi.json"
    path.write_text(json.dumps(spec))
    report = run_l1(Target(base_url + "/noroot", str(path)))
    assert report.passed, report.as_dict()


def test_base_con_auth_basica_pasa(base_url, tmp_path):
    spec = _spec({"/items": {"get": {"operationId": "l", "responses": {"200": {}}}}})
    path = tmp_path / "openapi.json"
    path.write_text(json.dumps(spec))
    sin = run_l1(Target(base_url + "/privado", str(path)))
    con = run_l1(Target(base_url + "/privado", str(path), auth=("u", "p")))
    assert not sin.passed
    assert con.passed, con.as_dict()


def test_auth_por_entorno(base_url, tmp_path, capsys, monkeypatch):
    from qa_agent.__main__ import main

    monkeypatch.setenv("QA_USER", "u")
    monkeypatch.setenv("QA_PASSWORD", "p")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    code = main(["run", "--target", base_url, "--openapi", str(tmp_path / "x.json")])
    assert code == 1  # spec inexistente, pero el auth no estorba
    assert "spec-parse" in capsys.readouterr().out


def test_cli_exit_code(base_url, tmp_path, capsys):
    import sys

    sys.argv = ["qa-agent", "run", "--target", base_url]
    from qa_agent.__main__ import main

    assert main(["run", "--target", base_url]) == 1  # sin OpenAPI = blocker
    out = capsys.readouterr().out
    assert '"passed": false' in out
