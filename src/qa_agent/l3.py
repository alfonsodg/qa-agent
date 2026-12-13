"""Nivel 3: capturas mas juez de vision con severidad. Solo corre si L2 pasa."""

from __future__ import annotations

import base64
import json
import os
import urllib.request
from pathlib import Path

from qa_agent import standards as _standards
from qa_agent.report import Finding, Report


def _build_prompt() -> str:
    items = ", ".join(f"[{c['id']}] {c['check']}" for c in _standards.load()["l3"])
    return (
        "Audit this screenshot against these criteria, citing each id: "
        f"{items}. "
        "Format: one line per issue like 'SEVERITY - [ID] what - where'. "
        "Severity is blocker, major or minor. Max 12 lines, no intro."
    )


JUDGE_PROMPT = _build_prompt()
DEFAULT_MODEL = "z-ai/glm-5.3-flash"


def _launch(p):  # type: ignore[no-untyped-def]
    executable = "/usr/bin/chromium" if Path("/usr/bin/chromium").exists() else None
    kwargs = {"executable_path": executable} if executable else {}
    return p.chromium.launch(**kwargs)


def _new_page(browser, auth):  # type: ignore[no-untyped-def]
    if auth:
        ctx = browser.new_context(
            viewport={"width": 1280, "height": 800},
            http_credentials={"username": auth[0], "password": auth[1]},
        )
        return ctx.new_page()
    return browser.new_page(viewport={"width": 1280, "height": 800})


def screenshot(url: str, out_path: Path, auth: object = None) -> Path:
    from playwright.sync_api import sync_playwright

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = _launch(p)
        page = _new_page(browser, auth)
        page.goto(url, timeout=30000)
        page.screenshot(path=str(out_path))
        browser.close()
    return out_path


def parse_findings(text: str) -> list[Finding]:
    findings: list[Finding] = []
    for line in text.splitlines():
        line = line.strip().lstrip("-*0123456789. ")
        parts = [p.strip() for p in line.split(" - ", 2)]
        if len(parts) != 3:
            continue
        severity, what, where = parts
        severity = severity.lower()
        if severity not in ("blocker", "major", "minor"):
            continue
        findings.append(Finding("ux-vision", severity, where[:160], f"{what[:200]} (juez vision)"))
    return findings


def discover_pages(base_url: str, max_pages: int = 5, auth: object = None) -> list[str]:
    """Crawl a un nivel: enlaces mismo origen desde la portada."""
    from playwright.sync_api import sync_playwright
    from urllib.parse import urljoin, urlparse

    origin = f"{urlparse(base_url).scheme}://{urlparse(base_url).netloc}"
    found: list[str] = [base_url.rstrip("/") or base_url]
    with sync_playwright() as p:
        browser = _launch(p)
        page = _new_page(browser, auth)
        page.goto(base_url, timeout=30000)
        for href in page.eval_on_selector_all("a[href]", "els => els.map(e => e.href)"):
            abs_url = urljoin(base_url, href).split("#")[0].rstrip("/")
            if abs_url.startswith(origin) and abs_url not in found:
                found.append(abs_url)
            if len(found) >= max_pages:
                break
        browser.close()
    return found


def judge(image: bytes, model: str, api_key: str) -> str:
    body = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": JUDGE_PROMPT},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": "data:image/png;base64," + base64.b64encode(image).decode()
                        },
                    },
                ],
            }
        ],
        "max_tokens": 1500,
        "temperature": 0.0,
    }
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "qa-agent/0.1",
            "HTTP-Referer": "https://github.com/alfonsodg/qa-agent",
            "X-Title": "qa-agent L3",
        },
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        out = json.load(r)
    message = out["choices"][0]["message"]
    content = message.get("content") or message.get("reasoning") or ""
    if not content.strip():
        raise ValueError("juez sin respuesta utilizable")
    return content


def run_l3(
    target_url: str,
    model: str = DEFAULT_MODEL,
    api_key: str | None = None,
    pages: list[str] | None = None,
    shot_dir: Path = Path("reports"),
    max_pages: int = 5,
    auth: object = None,
) -> Report:
    key = api_key or os.environ.get("OPENROUTER_API_KEY")
    if not key:
        return Report("L3", [Finding("ux-key", "blocker", "-", "falta OPENROUTER_API_KEY")])
    targets = pages if pages is not None else discover_pages(target_url, max_pages, auth)
    findings: list[Finding] = []
    for i, page_url in enumerate(targets):
        shot = screenshot(page_url, shot_dir / f"l3-{i}.png", auth)
        try:
            text = judge(shot.read_bytes(), model, key)
        except Exception as e:  # noqa: BLE001
            findings.append(Finding("ux-judge", "blocker", page_url, str(e)[:160]))
            continue
        for finding in parse_findings(text):
            finding.where = f"{page_url} :: {finding.where}"
            findings.append(finding)
    return Report("L3", findings)
