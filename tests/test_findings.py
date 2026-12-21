"""Tests for findings: rule names, severities and the two output formats (Task 5)."""

import json

import pytest
from support.specs import MINIMAL

from origo.findings import (
    RULE_SEVERITY,
    Finding,
    Location,
    Severity,
    format_json,
    format_text,
    has_errors,
)
from origo.store import load_spec

RULES = {
    "missing-spec-dir", "missing-project", "encoding", "yaml-syntax", "file-shape", "schema",
    "vision-block", "file-placement", "duplicate-id", "link-target", "parent-cycle",
    "implemented-by", "unexpected-file", "marker-scan", "marker-target", "code-ahead-of-design",
    "location-path", "location-overlap", "uses-self", "code-outside-component",
}  # fmt: skip


@pytest.mark.verifies("REQ_FINDING_FORMAT")
def test_rule_names_and_severities(tmp_path):
    assert set(RULE_SEVERITY) == RULES
    assert {r for r, s in RULE_SEVERITY.items() if s is Severity.WARNING} == {
        "unexpected-file",
        "marker-scan",
        "code-ahead-of-design",
        "code-outside-component",
    }
    with pytest.raises(ValueError):
        Finding("file-encoding", Severity.ERROR, "x", Location(tmp_path))
    with pytest.raises(ValueError):
        Finding("schema", Severity.WARNING, "x", Location(tmp_path))


@pytest.mark.verifies("REQ_FINDING_FORMAT")
def test_format_text_and_json(tmp_path):
    f = Finding(
        "link-target",
        Severity.ERROR,
        "parent 'STORY_B' does not exist",
        Location(tmp_path / "spec/stories/STORY_A.yaml", 7),
        "REQ_A",
    )
    assert format_text([f], tmp_path) == (
        "spec/stories/STORY_A.yaml:7: error [link-target] REQ_A: parent 'STORY_B' does not exist"
    )
    assert json.loads(format_json([f], tmp_path)) == {
        "findings": [
            {
                "rule": "link-target",
                "severity": "error",
                "message": "parent 'STORY_B' does not exist",
                "object_id": "REQ_A",
                "path": "spec/stories/STORY_A.yaml",
                "line": 7,
            }
        ],
        "errors": 1,
        "warnings": 0,
    }
    assert has_errors([f])


@pytest.mark.verifies("REQ_FINDING_FORMAT")
def test_format_text_without_a_line(tmp_path):
    f = Finding(
        "unexpected-file",
        Severity.WARNING,
        "not a spec file",
        Location(tmp_path / "spec/notes.yaml"),
    )
    assert (
        format_text([f], tmp_path) == "spec/notes.yaml: warning [unexpected-file] not a spec file"
    )
    [item] = json.loads(format_json([f], tmp_path))["findings"]
    assert (item["line"], item["object_id"]) == (None, None)
    missing = Finding(
        "missing-spec-dir", Severity.ERROR, "no spec directory", Location(tmp_path / "spec")
    )
    assert format_text([missing], tmp_path) == "spec: error [missing-spec-dir] no spec directory"
    assert not has_errors([f])


@pytest.mark.verifies("REQ_FINDING_FORMAT", "REQ_VALIDATE_CLI")
def test_json_is_one_object(tmp_path):
    error = Finding(
        "schema", Severity.ERROR, "bad", Location(tmp_path / "spec/roles.yaml", 3), "ROLE_A"
    )
    warning = Finding(
        "unexpected-file", Severity.WARNING, "x", Location(tmp_path / "spec/notes.yaml")
    )
    result = json.loads(format_json([error, warning], tmp_path))
    assert list(result) == ["findings", "errors", "warnings"]
    assert (result["errors"], result["warnings"]) == (1, 1)
    assert (result["findings"][1]["object_id"], result["findings"][1]["line"]) == (None, None)
    assert json.loads(format_json([], tmp_path)) == {"findings": [], "errors": 0, "warnings": 0}


@pytest.mark.verifies("REQ_FINDING_FORMAT")
def test_missing_project_text_line(make_spec):
    spec, findings = load_spec(make_spec(MINIMAL, project=None))
    assert format_text(findings, spec.root).startswith(
        "spec/project.yaml: error [missing-project] "
    )
