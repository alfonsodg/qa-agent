"""Descubrimiento: journeys desde OpenAPI y paginas desde crawl local."""

import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from qa_agent import l3
from qa_agent.strategy import journeys_from_spec


def _spec():
    return {
        "openapi": "3.1.0",
        "paths": {
            "/items": {
                "post": {
                    "operationId": "create",
                    "requestBody": {
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "required": ["name"],
                                    "properties": {
                                        "name": {"type": "string"},
                                        "qty": {"type": "integer"},
                                    },
                                }
                            }
                        }
                    },
                    "responses": {"201": {"description": "creado"}},
                }
            },
            "/items/{id}": {
                "get": {"operationId": "leer", "responses": {"200": {}}},
                "delete": {"operationId": "borrar", "responses": {"204": {}}},
            },
        },
    }


def test_journeys_derivan_crud_encadenado():
    journeys = journeys_from_spec(_spec())
    assert len(journeys) == 1
    steps = journeys[0]["steps"]
    assert [s["method"] for s in steps] == ["POST", "GET", "DELETE"]
    assert steps[0]["body"] == {"name": "test"}
    assert steps[1]["path"] == "/items/{prev.id}"


def test_sin_post_no_hay_journeys():
    spec = {"openapi": "3.1.0", "paths": {"/x": {"get": {"responses": {"200": {}}}}}}
    assert journeys_from_spec(spec) == []


def test_resuelve_ref_en_body():
    spec = {
        "paths": {
            "/items": {
                "post": {
                    "requestBody": {
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/Item"}
                            }
                        }
                    },
                    "responses": {"201": {}},
                }
            },
            "/items/{id}": {"get": {"responses": {"200": {}}}},
        },
        "components": {
            "schemas": {
                "Item": {
                    "type": "object",
                    "required": ["name"],
                    "properties": {"name": {"type": "string"}},
                }
            }
        },
    }
    journeys = journeys_from_spec(spec)
    assert journeys[0]["steps"][0]["body"] == {"name": "test"}


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        if self.path == "/":
            body = b'<html><body><a href="/a">A</a><a href="/b">B</a></body></html>'
        else:
            body = b"<html><body>page</body></html>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):  # noqa: ANN002, ANN202
        pass


def test_crawl_encuentra_paginas_mismo_origen():
    server = HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{server.server_port}"
        pages = l3.discover_pages(base, max_pages=5)
        assert pages[0] == base
        assert len(pages) == 3
        assert all(p.startswith(base) for p in pages)
    finally:
        server.shutdown()
