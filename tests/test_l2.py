"""L2 contra API local: journeys que pasan, fallan y encadenan ids."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from qa_agent.l2 import run_l2

_STORE: dict = {}


class _Handler(BaseHTTPRequestHandler):
    def _send(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        self.rfile.read(length)
        if self.path == "/lax":
            self._send(200, {"id": "z"})
            return
        if self.path == "/login":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Set-Cookie", "session=abc; Path=/")
            body = b'{"ok": true}'
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        _STORE["item"] = {"id": "abc", "name": "x"}
        self._send(201, _STORE["item"])

    def do_GET(self):  # noqa: N802
        if self.path == "/solo-con-sesion":
            if self.headers.get("Cookie") != "session=abc":
                self.send_response(401)
                self.end_headers()
                return
            self._send(200, {"secreto": 1})
            return
        if self.path == "/items/abc" and "item" in _STORE:
            self._send(200, _STORE["item"])
        else:
            self._send(404, {"error": "no existe"})

    def do_DELETE(self):  # noqa: N802
        _STORE.pop("item", None)
        self._send(204, {})

    def log_message(self, *args):  # noqa: ANN002, ANN202
        pass


@pytest.fixture()
def base_url():
    _STORE.clear()
    server = HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def test_l2_journey_completo_pasa(base_url):
    journey = [
        {
            "name": "crear",
            "method": "POST",
            "path": "/items",
            "body": {"name": "x"},
            "expect_status": 201,
            "expect_fields": ["id"],
        },
        {"name": "leer", "method": "GET", "path": "/items/{prev.id}", "expect_fields": ["name"]},
        {"name": "borrar", "method": "DELETE", "path": "/items/{prev.id}", "expect_status": 204},
    ]
    report = run_l2(base_url, journey)
    assert report.passed, report.as_dict()


def test_l2_falla_en_paso_roto(base_url):
    journey = [{"name": "fantasma", "method": "GET", "path": "/items/zzz"}]
    report = run_l2(base_url, journey)
    assert not report.passed
    assert report.findings[0].rule == "step-status"
    assert report.findings[0].detail.startswith("[HTTP RFC 9110]")


def test_l2_mantiene_sesion_entre_pasos(base_url):
    journey = [
        {
            "name": "login",
            "method": "POST",
            "path": "/login",
            "body": {"username": "u"},
            "form": True,
            "expect_status": 200,
        },
        {
            "name": "zona privada",
            "method": "GET",
            "path": "/solo-con-sesion",
            "expect_fields": ["secreto"],
        },
    ]
    assert run_l2(base_url, journey).passed


def test_l2_deriva_2xx_es_major_no_blocker(base_url):
    journey = [
        {
            "name": "laxo",
            "method": "POST",
            "path": "/lax",
            "expect_status": 201,
            "expect_fields": ["id"],
        }
    ]
    report = run_l2(base_url, journey)
    assert report.passed
    assert report.findings[0].severity == "major"
