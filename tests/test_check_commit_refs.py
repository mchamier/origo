"""Tests for tools/check_commit_refs.py."""

from __future__ import annotations

import subprocess

import check_commit_refs
import pytest
from check_commit_refs import (
    check_refs,
    needs_refs,
    refs_from_message,
    removed_ids,
    staged_paths,
)


@pytest.mark.verifies("STORY_SEE_CODE_AND_TESTS")
def test_refs_required_only_for_spec_src_tests():
    assert needs_refs(["src/origo/model.py"]) and not needs_refs(["README.md", ".claude/x"])
    assert check_refs("feat: x\n", ["src/a.py"], set(), set()) == ["missing Refs: trailer"]
    assert check_refs("feat: x\n", ["README.md"], set(), set()) == []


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
    def git(*args):
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=tmp_path, check=True
        )

    git("init", "-q", "-b", "main")
    (tmp_path / "spec").mkdir()
    (tmp_path / "docs").mkdir()
    (tmp_path / "spec/x.yaml").write_text("- id: ROLE_X\n  type: role\n")
    git("add", "spec")
    git("commit", "-q", "-m", "base")
    git("mv", "spec/x.yaml", "docs/x.yaml")
    monkeypatch.setattr(check_commit_refs, "REPO", tmp_path)
    assert "spec/x.yaml" in staged_paths() and needs_refs(staged_paths())
