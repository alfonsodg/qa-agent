"""Estrategia: el alcance sale del sistema, no de la mano humana."""

from __future__ import annotations

import re


def _dummy_value(schema: dict) -> object:
    kind = (schema or {}).get("type", "string")
    if kind == "integer":
        return 1
    if kind == "number":
        return 1.5
    if kind == "boolean":
        return True
    if kind == "array":
        return [_dummy_value((schema or {}).get("items", {}))]
    if kind == "object":
        props = (schema or {}).get("properties", {})
        return {k: _dummy_value(v) for k, v in props.items()}
    return "test"


def resolve(spec: dict, schema: object) -> dict:
    """Resuelve $ref locales (#/...) hasta el esquema final."""
    seen = 0
    while isinstance(schema, dict) and isinstance(schema.get("$ref"), str) and seen < 10:
        ref = schema["$ref"]
        if not ref.startswith("#/"):
            break
        node: object = spec
        for part in ref[2:].split("/"):
            node = node.get(part, {}) if isinstance(node, dict) else {}
        schema = node
        seen += 1
    return schema if isinstance(schema, dict) else {}


def _required_body(spec: dict, op: dict) -> object:
    try:
        raw = op["requestBody"]["content"]["application/json"]["schema"]
    except (KeyError, TypeError):
        return None
    schema = resolve(spec, raw)
    if schema.get("type") == "object":
        required = set(schema.get("required", []))
        props = schema.get("properties", {})
        keys = [k for k in required if k in props] or list(props)[:3]
        return {k: _dummy_value(props[k]) for k in keys}
    return _dummy_value(schema)


def journeys_from_spec(spec: dict) -> list[dict]:
    """Un journey crear-leer-borrar por cada POST con GET/DELETE hermanos."""
    journeys: list[dict] = []
    paths = spec.get("paths") or {}
    for path, item in paths.items():
        post = (item or {}).get("post")
        if not post or "{" in path:
            continue
        prefix = path.rstrip("/") + "/{"
        siblings = [p for p in paths if p.startswith(prefix)]
        if "get" not in (item or {}) and not any("get" in (paths[s] or {}) for s in siblings):
            continue
        base = siblings[0] if siblings else path.rstrip("/") + "/{id}"
        instance = re.sub(r"\{[^}]+\}", "{prev.id}", base, count=1)
        steps = [
            {
                "name": f"crear {path}",
                "method": "POST",
                "path": path,
                "expect_status": 201,
                "expect_fields": ["id"],
            }
        ]
        body = _required_body(spec, post)
        if body is not None:
            steps[0]["body"] = body
        steps.append(
            {"name": f"leer {path}", "method": "GET", "path": instance, "expect_fields": []}
        )
        if any("delete" in (paths[s] or {}) for s in siblings):
            steps.append(
                {
                    "name": f"borrar {path}",
                    "method": "DELETE",
                    "path": instance,
                    "expect_status": 204,
                }
            )
        journeys.append({"resource": path, "steps": steps})
    return journeys
