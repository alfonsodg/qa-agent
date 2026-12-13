"""Nivel 2: journeys funcionales contra la API real. Solo corre si L1 pasa."""

from __future__ import annotations

import http.cookiejar
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from qa_agent import standards as _standards

from qa_agent.report import Finding, Report

_jar: http.cookiejar.CookieJar | None = None


def _opener() -> urllib.request.OpenerDirector:
    global _jar
    _jar = http.cookiejar.CookieJar()
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(_jar))


_PLACEHOLDER = re.compile(r"\{prev\.([a-zA-Z0-9_.]+)\}")

_STANDARDS: dict[str, str] = _standards.load()["l2"]


def _lookup(data: object, dotted: str) -> object:
    current = data
    for part in dotted.split("."):
        if isinstance(current, dict):
            current = current.get(part)
        else:
            return None
    return current


def _render(value: object, prev: object) -> object:
    if isinstance(value, str):

        def _swap(match: re.Match[str]) -> str:
            found = _lookup(prev, match.group(1))
            return str(found) if found is not None else match.group(0)

        return _PLACEHOLDER.sub(_swap, value)
    if isinstance(value, dict):
        return {k: _render(v, prev) for k, v in value.items()}
    if isinstance(value, list):
        return [_render(v, prev) for v in value]
    return value


def _call(
    method: str,
    url: str,
    body: object,
    timeout_s: float,
    auth: object = None,
    form: bool = False,
) -> tuple[int | None, object]:
    from qa_agent.l1 import _headers

    if form and isinstance(body, dict):
        data: bytes | None = urllib.parse.urlencode(body).encode()
    else:
        data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method.upper(), headers=_headers(auth))  # type: ignore[arg-type]
    req.add_header(
        "Content-Type", "application/x-www-form-urlencoded" if form else "application/json"
    )
    try:
        opener = (
            _opener()
            if _jar is None
            else urllib.request.build_opener(urllib.request.HTTPCookieProcessor(_jar))
        )
        with opener.open(req, timeout=timeout_s) as r:
            raw = r.read().decode() or "null"
            try:
                return r.status, json.loads(raw)
            except json.JSONDecodeError:
                return r.status, {"_text": raw}
    except urllib.error.HTTPError as e:
        raw = e.read().decode() or "null"
        try:
            return e.code, json.loads(raw)
        except json.JSONDecodeError:
            return e.code, {"_text": raw}
    except Exception as e:  # noqa: BLE001
        return None, {"_error": str(e)[:160]}


def run_l2(
    base_url: str, journey: list[dict], timeout_s: float = 10.0, auth: object = None
) -> Report:
    global _jar
    _jar = None
    findings: list[Finding] = []
    prev: object = {}
    for i, step in enumerate(journey):
        name = step.get("name", f"step-{i}")
        method = str(step.get("method", "GET"))
        url = base_url.rstrip("/") + "/" + str(step.get("path", "/")).lstrip("/")
        url = str(_render(url, prev))
        body = _render(step.get("body"), prev)
        expected = int(step.get("expect_status", 200 if method.upper() == "GET" else 201))
        start = time.monotonic()
        status, payload = _call(
            method, url, body, timeout_s, auth, form=bool(step.get("form", False))
        )
        ms = (time.monotonic() - start) * 1000
        prev = payload
        where = f"{method.upper()} {url} [{name}]"
        if status is None:
            findings.append(Finding("step-reachable", "blocker", where, str(payload)[:120]))
            continue
        if status != expected:
            if 200 <= status <= 299:
                findings.append(
                    Finding("step-status", "major", where, f"HTTP {status} != {expected}")
                )
            else:
                findings.append(
                    Finding("step-status", "blocker", where, f"HTTP {status} != {expected}")
                )
                continue
        for field in step.get("expect_fields", []):
            if _lookup(payload, field) is None:
                findings.append(Finding("step-field", "major", where, f"falta {field}"))
        if ms > float(step.get("latency_ms", 5000.0)):
            findings.append(Finding("step-latency", "minor", where, f"{ms:.0f}ms"))
    for finding in findings:
        ref = _STANDARDS.get(finding.rule, "-")
        finding.detail = f"[{ref}] {finding.detail}"
    return Report("L2", findings)
