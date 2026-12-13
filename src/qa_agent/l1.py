"""Nivel 1: contratos API desde OpenAPI. Determinista, sin modelo."""

from __future__ import annotations

import base64
import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

from qa_agent import standards as _standards
from qa_agent.report import Finding, Report

Auth = tuple[str, str] | None


def _headers(auth: Auth) -> dict:
    if not auth:
        return {}
    raw = base64.b64encode(f"{auth[0]}:{auth[1]}".encode()).decode()
    return {"Authorization": f"Basic {raw}"}


METHODS = ("get", "post", "put", "patch", "delete")

STANDARDS: dict[str, str] = _standards.load()["l1"]


def _tag(findings: list[Finding]) -> None:
    for finding in findings:
        ref = STANDARDS.get(finding.rule, "-")
        finding.detail = f"[{ref}] {finding.detail}"


@dataclass
class Target:
    base_url: str
    openapi: str | None = None
    timeout_s: float = 10.0
    latency_budget_ms: float = 2000.0
    auth: Auth = None


def load_spec(source: str, auth: Auth = None) -> dict:
    if source.startswith(("http://", "https://")):
        req = urllib.request.Request(source, headers=_headers(auth))
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.load(r)
    with open(source) as fh:
        return json.load(fh)


def _get(url: str, timeout_s: float, auth: Auth = None) -> tuple[int | None, float]:
    start = time.monotonic()
    try:
        req = urllib.request.Request(url, headers=_headers(auth))
        with urllib.request.urlopen(req, timeout=timeout_s) as r:
            return r.status, (time.monotonic() - start) * 1000
    except urllib.error.HTTPError as e:
        return e.code, (time.monotonic() - start) * 1000
    except Exception:  # noqa: BLE001
        return None, (time.monotonic() - start) * 1000


def run_l1(target: Target) -> Report:
    findings: list[Finding] = []
    if not target.openapi:
        findings.append(Finding("spec-present", "blocker", "-", "sin OpenAPI"))
        _tag(findings)
        return Report("L1", findings)
    try:
        spec = load_spec(target.openapi)
    except Exception as e:  # noqa: BLE001
        findings.append(Finding("spec-parse", "blocker", target.openapi, str(e)[:120]))
        _tag(findings)
        return Report("L1", findings)

    if not isinstance(spec.get("paths"), dict) or not spec["paths"]:
        findings.append(Finding("spec-paths", "blocker", "paths", "sin paths"))
    if "openapi" not in spec and "swagger" not in spec:
        findings.append(Finding("spec-version", "major", "-", "sin version OpenAPI"))

    status, ms = _get(target.base_url, target.timeout_s, target.auth)
    if status is None:
        findings.append(Finding("base-reachable", "blocker", target.base_url, "sin respuesta"))
    elif status in (401, 403) and not target.auth:
        findings.append(
            Finding("base-auth", "blocker", target.base_url, f"HTTP {status} sin credenciales")
        )
    elif status >= 500:
        findings.append(Finding("base-reachable", "major", target.base_url, f"HTTP {status}"))
    if ms > target.latency_budget_ms:
        findings.append(
            Finding("base-latency", "major", target.base_url, f"{ms:.0f}ms > presupuesto")
        )

    for path, item in (spec.get("paths") or {}).items():
        for method in METHODS:
            op = (item or {}).get(method)
            if op is None:
                continue
            where = f"{method.upper()} {path}"
            responses = op.get("responses") or {}
            if not responses:
                findings.append(Finding("op-responses", "blocker", where, "sin responses"))
                continue
            if not any(str(code).startswith("2") for code in responses):
                findings.append(Finding("op-success", "major", where, "sin respuesta 2xx"))
            if not op.get("operationId") and not op.get("summary"):
                findings.append(Finding("op-identified", "minor", where, "sin id ni resumen"))
            sec = op.get("security", spec.get("security"))
            if not sec and target.base_url.startswith("http://"):
                findings.append(Finding("op-auth", "major", where, "http sin seguridad"))
    _tag(findings)
    return Report("L1", findings)
