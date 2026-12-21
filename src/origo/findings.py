"""Findings: what the loader and the rules report, and how a finding is printed."""

import json
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


class Severity(StrEnum):
    ERROR = "error"
    WARNING = "warning"


RULE_SEVERITY: dict[str, Severity] = {
    "missing-spec-dir": Severity.ERROR,
    "missing-project": Severity.ERROR,
    "encoding": Severity.ERROR,
    "yaml-syntax": Severity.ERROR,
    "file-shape": Severity.ERROR,
    "schema": Severity.ERROR,
    "vision-block": Severity.ERROR,
    "file-placement": Severity.ERROR,
    "duplicate-id": Severity.ERROR,
    "link-target": Severity.ERROR,
    "parent-cycle": Severity.ERROR,
    "implemented-by": Severity.ERROR,
    "marker-target": Severity.ERROR,
    "location-path": Severity.ERROR,
    "location-overlap": Severity.ERROR,
    "uses-self": Severity.ERROR,
    "unexpected-file": Severity.WARNING,
    "marker-scan": Severity.WARNING,
    "code-ahead-of-design": Severity.WARNING,
    "code-outside-component": Severity.WARNING,
}


@dataclass(frozen=True)
class Location:
    """A file, and the 1-based line in it when the finding points at one."""

    path: Path
    line: int | None = None


@dataclass(frozen=True)
class Finding:
    rule: str
    severity: Severity
    message: str
    location: Location
    object_id: str | None = None

    def __post_init__(self) -> None:
        expected = RULE_SEVERITY.get(self.rule)
        if expected is None:
            raise ValueError(f"unknown rule {self.rule!r}")
        if self.severity is not expected:
            raise ValueError(f"rule {self.rule!r} has severity {expected}, not {self.severity}")


def _relative(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def format_text(findings: Iterable[Finding], root: Path) -> str:
    """One line per finding: `path:line: severity [rule] OBJECT: message`."""
    lines = []
    for f in findings:
        where = _relative(f.location.path, root)
        if f.location.line is not None:
            where += f":{f.location.line}"
        subject = f"{f.object_id}: " if f.object_id else ""
        lines.append(f"{where}: {f.severity} [{f.rule}] {subject}{f.message}")
    return "\n".join(lines)


def format_json(findings: Iterable[Finding], root: Path) -> str:
    """One JSON object: the findings, then the error and warning counts."""
    items = list(findings)
    payload = {
        "findings": [
            {
                "rule": f.rule,
                "severity": f.severity.value,
                "message": f.message,
                "object_id": f.object_id,
                "path": _relative(f.location.path, root),
                "line": f.location.line,
            }
            for f in items
        ],
        "errors": sum(f.severity is Severity.ERROR for f in items),
        "warnings": sum(f.severity is Severity.WARNING for f in items),
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def has_errors(findings: Iterable[Finding]) -> bool:
    return any(f.severity is Severity.ERROR for f in findings)
