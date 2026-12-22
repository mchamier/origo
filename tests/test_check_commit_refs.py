"""Tests for tools/check_commit_refs.py."""

from __future__ import annotations

import check_commit_refs
import pytest
from check_commit_refs import (
    ID,
    check_refs,
    needs_refs,
    refs_from_message,
    removed_ids,
    removed_in_index,
    staged_paths,
)
from support.specs import DEFAULT_PROJECT, git, git_init

from origo.model import ID_PATTERN


@pytest.mark.verifies("STORY_SEE_CODE_AND_TESTS")
def test_refs_required_only_for_guarded_paths():
    assert needs_refs(["src/origo/model.py"]) and not needs_refs(["README.md", ".claude/x"])
    assert check_refs("feat: x\n", ["src/a.py"], set(), set()) == ["missing Refs: trailer"]
    assert check_refs("feat: x\n", ["README.md"], set(), set()) == []
    assert needs_refs(["docs/design/architecture.yaml"])
    assert not needs_refs(["docs/design.md", "docs/plans/x.md"])


@pytest.mark.verifies("STORY_SEE_CODE_AND_TESTS")
def test_refs_must_name_known_or_removed_ids():
    msg = "feat: x\n\nRefs: REQ_A, REQ_GONE, req_bad\n"
    assert check_refs(msg, ["src/a.py"], {"REQ_A"}, {"REQ_GONE"}) == [
        "malformed ID in Refs: req_bad"
    ]
    assert check_refs("feat: x\n\nRefs: REQ_B\n", ["src/a.py"], {"REQ_A"}, set()) == [
        "unknown ID in Refs: REQ_B"
    ]
    diff = "--- a/spec/vision.md\n-- id: REQ_GONE\n-id: VISION_GONE\n+id: VISION_NEW\n"
    assert removed_ids(diff) == {"REQ_GONE", "VISION_GONE"}  # a section's block has no list dash


@pytest.mark.verifies("STORY_SEE_CODE_AND_TESTS")
def test_every_refs_line_is_read_and_none_continues():
    assert refs_from_message("x\n\nRefs: A_B, ,C_D\nRefs: E_F\n") == ["A_B", "C_D", "E_F"]
    assert check_refs("feat: x\n\nRefs: REQ_A\nRefs: REQ_B\n", ["src/a.py"], {"REQ_A"}, set()) == [
        "unknown ID in Refs: REQ_B"
    ]
    assert check_refs(
        "feat: x\n\nRefs: REQ_A,\n  REQ_B\n", ["src/a.py"], {"REQ_A", "REQ_B"}, set()
    ) == ["continued Refs: line; repeat the Refs: key"]


@pytest.mark.verifies("STORY_SEE_CODE_AND_TESTS")
def test_a_staged_move_out_of_spec_counts_as_a_spec_change(tmp_path, monkeypatch):
    git_init(tmp_path)
    (tmp_path / "spec").mkdir()
    (tmp_path / "docs").mkdir()
    (tmp_path / "spec/x.yaml").write_text("- id: ROLE_X\n  type: role\n")
    git(tmp_path, "add", "spec")
    git(tmp_path, "commit", "-q", "-m", "base")
    git(tmp_path, "mv", "spec/x.yaml", "docs/x.yaml")
    monkeypatch.setattr(check_commit_refs, "REPO", tmp_path)
    assert "spec/x.yaml" in staged_paths() and needs_refs(staged_paths())


@pytest.mark.verifies("STORY_SEE_CODE_AND_TESTS")
def test_design_ids_are_accepted():
    assert ID.pattern == ID_PATTERN
    staged = ["docs/design/ARCH_A.yaml"]
    msg = "x\n\nRefs: ARCH_A, DESIGN_A_B\n"
    assert check_refs(msg, staged, {"ARCH_A", "DESIGN_A_B"}, set()) == []
    assert check_refs("x\n\nRefs: DES_A\n", staged, {"DES_A"}, set()) == [
        "malformed ID in Refs: DES_A"
    ]


@pytest.mark.verifies("STORY_SEE_CODE_AND_TESTS")
def test_removed_design_ids_count(tmp_path, monkeypatch):
    git_init(tmp_path)
    (tmp_path / "spec").mkdir()
    (tmp_path / "docs/design").mkdir(parents=True)
    (tmp_path / "spec/project.yaml").write_text(DEFAULT_PROJECT)
    (tmp_path / "docs/design/architecture.yaml").write_text("- id: ARCH_GONE\n  type: arch\n")
    git(tmp_path, "add", "spec", "docs")
    git(tmp_path, "commit", "-q", "-m", "base")
    git(tmp_path, "rm", "-q", "docs/design/architecture.yaml")
    monkeypatch.setattr(check_commit_refs, "REPO", tmp_path)
    assert removed_in_index() == {"ARCH_GONE"}


@pytest.mark.verifies("STORY_SEE_CODE_AND_TESTS")
def test_removed_ids_count_without_a_design_directory(tmp_path, monkeypatch):
    git_init(tmp_path)
    (tmp_path / "spec").mkdir()
    (tmp_path / "spec/roles.yaml").write_text("- id: ROLE_GONE\n  type: role\n")
    git(tmp_path, "add", "spec")
    git(tmp_path, "commit", "-q", "-m", "base")
    git(tmp_path, "rm", "-q", "spec/roles.yaml")
    monkeypatch.setattr(check_commit_refs, "REPO", tmp_path)
    assert removed_in_index() == {"ROLE_GONE"}
