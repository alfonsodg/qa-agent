# LabLab submission copy — qa-agent (paste, do not invent)

## Title

qa-agent — leveled QA with gates: API, functional, UX

## One-liner

An agent that tests your app in three gated levels and
shows evidence: API contracts, user journeys, UX audit.

## Track

01 — Specialized AI Agents (developer QA).

## Tech

Python 3.14, Playwright + system Chromium, OpenRouter
glm-5.3-flash as vision judge. Deterministic L1/L2,
one model call per page in L3.

## Architecture

L1 reads OpenAPI: statuses, schemas, auth (OWASP API2),
latency. L2 runs journeys derived from the spec itself
(CRUD chains with id passing) or from a file. L3 crawls
same-origin pages, screenshots each, and a vision judge
scores WCAG 2.1 AA plus Nielsen against a checklist that
lives in data, not in prompts. A level runs only if the
previous one passed; exit code works as a CI gate.

## Use case

A solo developer points it at a staging URL and gets a
verdict with evidence per level in one command — no test
suite to maintain, no prompt engineering.

## Demo

Run against a public API plus the login page of a real
FastAPI app: L1 clean on 60 endpoints, L2 login plus 4
reads green, L3 with 5 cited UX notes. Evidence JSON in
`docs/naf-*.json`.

## Repo

`https://github.com/alfonsodg/qa-agent` (public).
