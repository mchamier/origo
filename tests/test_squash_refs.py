"""Tests for tools/squash_refs.py."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from squash_refs import accepted, collect_refs, format_refs, main


def test_union_keeps_order_and_drops_duplicates() -> None:
    messages = ["x\n\nRefs: REQ_B, STORY_A", "y\n\nRefs: REQ_A, REQ_B"]
    assert collect_refs(messages) == ["REQ_B", "REQ_A", "STORY_A"]


def test_reads_every_refs_line() -> None:
    assert collect_refs(["Refs: REQ_A\nRefs: OQ_X"]) == ["REQ_A", "OQ_X"]


def test_collect_keeps_ids_of_later_commits_once() -> None:
    assert collect_refs(["Refs: REQ_NEW, REQ_OLD", "Refs: REQ_NEW"]) == ["REQ_NEW", "REQ_OLD"]


def test_accepted_keeps_known_and_removed_ids_in_order() -> None:
    kept, left = accepted(["REQ_B", "REQ_GONE", "REQ_A"], {"REQ_A", "REQ_B"}, {"REQ_GONE"})
    assert (kept, left) == (["REQ_B", "REQ_GONE", "REQ_A"], [])


def test_accepted_drops_unknown_and_malformed_ids() -> None:
    kept, left = accepted(["REQ_A", "FEAT_X", "req_b", "REQ_NEVER"], {"REQ_A", "REQ_B"}, set())
    assert (kept, left) == (["REQ_A"], ["FEAT_X", "req_b", "REQ_NEVER"])


def test_ignores_non_refs_lines() -> None:
    assert collect_refs(["Merge branch 'main' into story/x", "see REQ_Z"]) == []


def test_format_wraps_at_width() -> None:
    ids = [f"REQ_ID_{n:02d}" for n in range(1, 13)]
    lines = format_refs(ids)
    assert len(lines) > 1
    assert all(line.startswith("Refs: ") and len(line) <= 72 for line in lines)
    assert not any(line.endswith(",") for line in lines)
    parts = [i.strip() for line in lines for i in line[len("Refs: ") :].split(",")]
    assert parts == ids


def test_format_empty() -> None:
    assert format_refs([]) == []


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
        cwd=repo,
        check=True,
        capture_output=True,
    )


ROLE = "- id: {0}\n  type: role\n  title: {0}\n  status: approved\n"


def _write_roles(repo: Path, *ids: str) -> None:
    (repo / "spec/roles.yaml").write_text("".join(ROLE.format(i) for i in ids))


def _repo(tmp_path: Path, design: str | None = None) -> Path:
    _git(tmp_path, "init", "-b", "main")
    (tmp_path / "spec").mkdir()
    (tmp_path / "spec/project.yaml").write_text("name: demo\nschema_version: 0\nlanguage: en\n")
    _write_roles(tmp_path, "ROLE_A", "ROLE_OLD")
    if design is not None:
        (tmp_path / "docs/design").mkdir(parents=True)
        (tmp_path / "docs/design/architecture.yaml").write_text(design)
    _git(tmp_path, "add", *(["spec", "docs"] if design is not None else ["spec"]))
    _git(tmp_path, "commit", "-m", "base")
    _git(tmp_path, "checkout", "-b", "story/x")
    return tmp_path


def _run(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> tuple[int, str, str]:
    monkeypatch.chdir(repo)
    status = main(["main", "story/x"])
    out, err = capsys.readouterr()
    return status, out, err


def test_main_reads_branch_range(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _repo(tmp_path)
    _git(repo, "commit", "--allow-empty", "-m", "one\n\nRefs: ROLE_A")
    _git(repo, "commit", "--allow-empty", "-m", "two\n\nRefs: ROLE_OLD, ROLE_A")
    assert _run(repo, monkeypatch, capsys) == (0, "Refs: ROLE_A, ROLE_OLD\n", "")


def test_main_keeps_an_id_the_branch_removes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _repo(tmp_path)
    _write_roles(repo, "ROLE_A")  # ROLE_OLD exists on main and goes
    _git(repo, "commit", "-a", "-m", "drop\n\nRefs: ROLE_A, ROLE_OLD")
    assert _run(repo, monkeypatch, capsys) == (0, "Refs: ROLE_A, ROLE_OLD\n", "")


def test_main_keeps_a_design_id_the_branch_removes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _repo(tmp_path, design="- id: ARCH_GONE\n  type: arch\n")
    _git(repo, "rm", "-q", "docs/design/architecture.yaml")
    _git(repo, "commit", "-m", "drop\n\nRefs: ROLE_A, ARCH_GONE")
    assert _run(repo, monkeypatch, capsys) == (0, "Refs: ARCH_GONE, ROLE_A\n", "")


def test_kinds_put_design_first() -> None:
    message = "x\n\nRefs: OQ_A, REQ_B, ROLE_C, ARCH_D, STORY_E, DESIGN_F"
    assert collect_refs([message]) == ["DESIGN_F", "ARCH_D", "REQ_B", "STORY_E", "OQ_A", "ROLE_C"]


def test_main_leaves_out_an_id_created_and_removed_on_the_branch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _repo(tmp_path)
    _write_roles(repo, "ROLE_A", "ROLE_OLD", "ROLE_TMP")
    _git(repo, "commit", "-a", "-m", "add\n\nRefs: ROLE_TMP")
    _write_roles(repo, "ROLE_A", "ROLE_OLD")
    _git(repo, "commit", "-a", "-m", "drop\n\nRefs: ROLE_A, ROLE_TMP, FEAT_OLD")
    status, out, err = _run(repo, monkeypatch, capsys)
    assert (status, out) == (0, "Refs: ROLE_A\n")
    assert err == (
        "squash_refs: left out, the commit-msg check would refuse them: ROLE_TMP, FEAT_OLD\n"
    )


def test_main_refuses_when_head_is_not_the_branch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _repo(tmp_path)
    _git(repo, "commit", "--allow-empty", "-m", "one\n\nRefs: ROLE_A")
    _git(repo, "checkout", "main")
    status, out, err = _run(repo, monkeypatch, capsys)
    assert (status, out, err) == (1, "", "squash_refs: run on story/x\n")


def test_main_bad_range_returns_1(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(_repo(tmp_path))
    assert main(["main", "story/nope"]) == 1
