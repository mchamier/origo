"""Validation: load a spec, run every rule, and return the findings in a stable order."""

from pathlib import Path

from origo.findings import Finding
from origo.rules import RULES
from origo.store import Spec, load_spec


def _key(finding: Finding) -> tuple[str, int, str, str, str]:
    where = finding.location
    return (
        where.path.as_posix(),
        where.line or 0,
        finding.rule,
        finding.object_id or "",
        finding.message,
    )


def run_validation(spec_dir: Path) -> tuple[Spec, list[Finding]]:
    spec, findings = load_spec(spec_dir)
    for rule in RULES:
        findings.extend(rule.check(spec))
    return spec, sorted(findings, key=_key)
