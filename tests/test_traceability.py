"""Meta-tests: spec and tests stay linked in both directions (no markers, see tests/CLAUDE.md)."""

from pathlib import Path

from support.specs import REPO, object_files, own_spec_ids, own_spec_items, own_verified_ids

from origo.rules import RULES
from origo.store import load_spec


def test_own_verified_ids_come_from_the_scanner():
    assert "REQ_MARKER_SYNTAX" in own_verified_ids()


def test_own_markers_stand_in_code_and_tests():
    spec, _ = load_spec(REPO / "spec")
    tops = {Path(REPO, m.location.path).relative_to(REPO).parts[0] for m in spec.markers}
    assert tops <= {"src", "tests"}


def test_implemented_reqs_have_verifying_tests():
    marked = own_verified_ids()
    missing = [
        item["id"]
        for item in own_spec_items()
        if item.get("type") == "req" and item.get("implemented_by") and item["id"] not in marked
    ]
    assert missing == []


def test_rules_trace_to_existing_reqs():
    known = own_spec_ids()
    assert [r.id for r in RULES if r.req not in known] == []


def test_object_files_read_the_design_directory(tmp_path):
    (tmp_path / "spec/stories").mkdir(parents=True)
    (tmp_path / "docs/design/old").mkdir(parents=True)
    (tmp_path / "spec/project.yaml").write_text("name: demo\n")
    for name in (
        "spec/roles.yaml",
        "spec/stories/STORY_A.yaml",
        "docs/design/architecture.yaml",
        "docs/design/ARCH_A.yaml",
        "docs/design/notes.yaml",
        "docs/design/old/ARCH_B.yaml",
    ):
        (tmp_path / name).write_text("- id: X\n")
    expected = [
        tmp_path / p
        for p in (
            "spec/roles.yaml",
            "spec/stories/STORY_A.yaml",
            "docs/design/architecture.yaml",
            "docs/design/ARCH_A.yaml",
        )
    ]
    assert object_files(tmp_path) == expected
    assert len(own_spec_items(tmp_path)) == 4
