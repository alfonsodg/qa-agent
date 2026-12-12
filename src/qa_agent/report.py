"""Hallazgo y reporte de un nivel: veredicto más evidencia."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Finding:
    rule: str
    severity: str  # blocker | major | minor
    where: str
    detail: str

    def as_dict(self) -> dict:
        return {
            "rule": self.rule,
            "severity": self.severity,
            "where": self.where,
            "detail": self.detail,
        }


@dataclass
class Report:
    level: str
    findings: list[Finding] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not any(f.severity == "blocker" for f in self.findings)

    def as_dict(self) -> dict:
        return {
            "level": self.level,
            "passed": self.passed,
            "findings": [f.as_dict() for f in self.findings],
        }
