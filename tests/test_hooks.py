"""Tests for .claude/hooks/validate_spec.py."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any
from uuid import uuid4

import pytest
from support.specs import MINIMAL, REPO, arch, design, req, story

HOOK = REPO / ".claude/hooks/validate_spec.py"
BAD_ROLES = {**MINIMAL, "roles.yaml": "id: X\n"}


def run_hook(payload: dict[str, Any], project: Path) -> subprocess.CompletedProcess[str]:
    full = {
        "session_id": "s",
        "tool_use_id": "t",
        "cwd": str(project),
        "hook_event_name": "PostToolUse",
        **payload,
    }
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(project)}
    return subprocess.run(
        [sys.executable, str(HOOK)],
        input=json.dumps(full),
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )


def edit(path: Path | str, **extra: Any) -> dict[str, Any]:
    return {"tool_name": "Edit", "tool_input": {"file_path": str(path)}, **extra}


def bash(event: str, use_id: str, **extra: Any) -> dict[str, Any]:
    return {
        "tool_name": "Bash",
        "tool_input": {"command": "x"},
        "hook_event_name": event,
        "tool_use_id": use_id,
        **extra,
    }


def load_hook() -> ModuleType:
    spec = importlib.util.spec_from_file_location("validate_spec", HOOK)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.verifies("REQ_VALIDATE_ON_EDIT")
def test_file_tool_outside_spec_runs_nothing(make_spec):
    spec_dir = make_spec(BAD_ROLES)
    result = run_hook(edit(spec_dir.parent / "src/x.py"), spec_dir.parent)
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")


@pytest.mark.verifies("REQ_VALIDATE_ON_EDIT", "REQ_FINDING_FORMAT")
def test_validate_hook_reports_errors_with_exit_2(make_spec):
    spec_dir = make_spec(BAD_ROLES)
    result = run_hook(edit(spec_dir / "roles.yaml"), spec_dir.parent)
    assert result.returncode == 2 and "error [file-shape]" in result.stderr
    assert result.stderr.endswith("1 error(s), 0 warning(s)\n")


@pytest.mark.verifies("REQ_VALIDATE_ON_EDIT")
def test_validate_hook_passes_valid_spec(make_spec):
    spec_dir = make_spec(MINIMAL)
    result = run_hook(edit(spec_dir / "stories/STORY_A.yaml"), spec_dir.parent)
    assert (result.returncode, result.stderr) == (0, "")


@pytest.mark.verifies("REQ_VALIDATE_ON_EDIT")
def test_any_file_under_spec_triggers(make_spec):
    spec_dir = make_spec({**MINIMAL, "vision.md": MINIMAL["vision.md"] + "<!-- Origo\n"})
    project = spec_dir.parent
    for payload in (
        edit(spec_dir / "vision.md"),
        edit(spec_dir / "CLAUDE.md"),
        edit("STORY_A.yaml", cwd=str(spec_dir / "stories")),
    ):
        result = run_hook(payload, project)
        assert result.returncode == 2 and "error [vision-block]" in result.stderr


@pytest.mark.verifies("REQ_VALIDATE_ON_EDIT")
def test_warnings_only_give_nothing(make_spec):
    spec_dir = make_spec({**MINIMAL, "notes.yaml": "- note: x\n"})
    result = run_hook(edit(spec_dir / "notes.yaml"), spec_dir.parent)
    assert (result.returncode, result.stderr) == (0, "")


@pytest.mark.verifies("REQ_VALIDATE_ON_EDIT", "REQ_FINDING_FORMAT")
@pytest.mark.parametrize("post", ["PostToolUse", "PostToolUseFailure"])
def test_shell_change_is_validated(make_spec, tmp_path, post):
    spec_dir = make_spec(MINIMAL)
    use_id = str(uuid4())
    pre = run_hook(bash("PreToolUse", use_id), spec_dir.parent)
    assert (pre.returncode, pre.stdout, pre.stderr) == (0, "", "")
    (spec_dir / "project.yaml").unlink()
    result = run_hook(bash(post, use_id, cwd=str(tmp_path)), spec_dir.parent)
    assert result.returncode == 2
    assert "[missing-project]" in result.stderr and "1 error(s), 0 warning(s)" in result.stderr


@pytest.mark.verifies("REQ_VALIDATE_ON_EDIT")
def test_unchanged_shell_command_runs_nothing(make_spec):
    spec_dir = make_spec(BAD_ROLES)
    use_id = str(uuid4())
    run_hook(bash("PreToolUse", use_id), spec_dir.parent)
    result = run_hook(bash("PostToolUse", use_id), spec_dir.parent)
    assert (result.returncode, result.stderr) == (0, "")


@pytest.mark.verifies("REQ_VALIDATE_ON_EDIT")
def test_did_not_complete(tmp_path):
    hook = load_hook()
    crashed = hook.judge(1, "Traceback (most recent call last):\n")
    assert "did not complete" in crashed and "no summary line" in crashed
    assert "exit status 3" in hook.judge(3, "0 error(s), 0 warning(s)\n")
    assert "disagrees" in hook.judge(0, "1 error(s), 0 warning(s)\n")
    assert hook.judge(0, "0 error(s), 1 warning(s)\n") is None
    text = "error [x] a\n1 error(s), 0 warning(s)\n"
    assert hook.judge(1, text) == text
    assert "not found" in hook.run_origo([str(tmp_path / "missing")])
    slow = hook.run_origo([sys.executable, "-c", "import time; time.sleep(5)"], timeout=0.2)
    assert "did not complete" in slow and "0.2" in slow


@pytest.mark.verifies("REQ_VALIDATE_ON_EDIT")
def test_handle_reports_a_run_that_did_not_complete(make_spec, monkeypatch):
    hook = load_hook()
    spec_dir = make_spec(MINIMAL)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(spec_dir.parent))
    monkeypatch.setattr(hook, "command", lambda _d: [sys.executable, "-c", "raise SystemExit(3)"])
    base = {"session_id": "s", "tool_use_id": str(uuid4()), "cwd": str(spec_dir.parent)}
    status, text = hook.handle(
        {**base, "hook_event_name": "PostToolUse", **edit(spec_dir / "roles.yaml")}
    )
    assert status == 2 and "did not complete" in text

    def boom(_d: Path) -> dict[str, str]:
        raise OSError("unreadable")

    monkeypatch.setattr(hook, "fingerprint", boom)
    post = hook.handle({**base, **bash("PostToolUse", base["tool_use_id"])})
    assert post[0] == 2 and "hook error" in post[1]
    assert hook.handle({**base, **bash("PreToolUse", base["tool_use_id"])}) == (0, "")


@pytest.mark.verifies("REQ_VALIDATE_ON_EDIT", "STORY_VALIDATE_CHANGE", "REQ_FINDING_FORMAT")
def test_edit_reaches_the_agent(make_spec):
    text = MINIMAL["stories/STORY_A.yaml"] + req("REQ_B", "STORY_NOPE")
    spec_dir = make_spec({**MINIMAL, "stories/STORY_A.yaml": text})
    line = text.splitlines().index("- id: REQ_B") + 1
    result = run_hook(edit(spec_dir / "stories/STORY_A.yaml"), spec_dir.parent)
    assert result.returncode == 2
    expected = f"spec/stories/STORY_A.yaml:{line}: error [link-target] REQ_B: parent 'STORY_NOPE'"
    assert f"{expected} does not exist" in result.stderr


@pytest.mark.verifies("REQ_VALIDATE_ON_EDIT")
def test_shell_deletion_reaches_the_agent(make_spec):
    text = MINIMAL["stories/STORY_A.yaml"] + req("REQ_B", "STORY_B")
    files = {**MINIMAL, "stories/STORY_A.yaml": text, "stories/STORY_B.yaml": story("STORY_B")}
    spec_dir = make_spec(files)
    use_id = str(uuid4())
    run_hook(bash("PreToolUse", use_id), spec_dir.parent)
    (spec_dir / "stories/STORY_B.yaml").unlink()
    result = run_hook(bash("PostToolUse", use_id), spec_dir.parent)
    assert result.returncode == 2
    assert "error [link-target] REQ_B: parent 'STORY_B' does not exist" in result.stderr


DESIGN_FILES = {
    **MINIMAL,
    "../docs/design/architecture.yaml": arch("ARCH_A", "[REQ_A]"),
    "../docs/design/ARCH_A.yaml": design("DESIGN_A", "ARCH_A"),
}


@pytest.mark.verifies("REQ_VALIDATE_ON_EDIT")
def test_edit_of_a_design_file_reaches_the_agent(make_spec):
    spec_dir = make_spec(
        {**DESIGN_FILES, "../docs/design/ARCH_A.yaml": design("DESIGN_A", "ARCH_Z")}
    )
    result = run_hook(edit(spec_dir.parent / "docs/design/ARCH_A.yaml"), spec_dir.parent)
    assert result.returncode == 2
    assert "docs/design/ARCH_A.yaml:1: error [link-target] DESIGN_A" in result.stderr


@pytest.mark.verifies("REQ_VALIDATE_ON_EDIT")
def test_shell_change_in_the_design_directory_is_validated(make_spec):
    spec_dir = make_spec(DESIGN_FILES)
    use_id = str(uuid4())
    run_hook(bash("PreToolUse", use_id), spec_dir.parent)
    (spec_dir.parent / "docs/design/architecture.yaml").write_text("- id: [x\n", encoding="utf-8")
    result = run_hook(bash("PostToolUse", use_id), spec_dir.parent)
    assert result.returncode == 2 and "error [yaml-syntax]" in result.stderr
    assert "docs/design/architecture.yaml" in result.stderr


@pytest.mark.verifies("REQ_VALIDATE_ON_EDIT")
def test_file_tool_beside_the_design_directory_runs_nothing(make_spec):
    spec_dir = make_spec({**DESIGN_FILES, "../docs/notes.md": "x\n"})
    (spec_dir / "roles.yaml").write_text("id: X\n", encoding="utf-8")  # an error to find
    result = run_hook(edit(spec_dir.parent / "docs/notes.md"), spec_dir.parent)
    assert (result.returncode, result.stderr) == (0, "")


@pytest.mark.verifies("REQ_VALIDATE_ON_EDIT")
@pytest.mark.parametrize("changed", ["spec/docs/design/x.yaml", "docs/design/x.yaml"])
def test_spec_and_design_files_never_share_a_key(make_spec, changed):
    files = {
        **DESIGN_FILES,
        "docs/design/x.yaml": "- note: a\n",
        "../docs/design/x.yaml": "- note: b\n",
    }
    spec_dir = make_spec(files)
    hook = load_hook()
    before = hook.fingerprint(spec_dir)
    (spec_dir.parent / changed).write_text("- note: changed\n", encoding="utf-8")
    assert hook.fingerprint(spec_dir) != before
    assert (
        len(before)
        == len(set(before))
        == len(list(spec_dir.rglob("*.*")))
        + len(list((spec_dir.parent / "docs/design").glob("*.*")))
    )


@pytest.mark.verifies("REQ_VALIDATE_ON_EDIT")
def test_shell_deletion_in_the_design_directory_runs_the_validation(make_spec):
    spec_dir = make_spec(DESIGN_FILES)
    use_id = str(uuid4())
    run_hook(bash("PreToolUse", use_id), spec_dir.parent)
    (spec_dir.parent / "docs/design/architecture.yaml").unlink()
    result = run_hook(bash("PostToolUse", use_id), spec_dir.parent)
    assert result.returncode == 2
    assert "error [link-target] DESIGN_A: part_of 'ARCH_A' does not exist" in result.stderr


@pytest.mark.verifies("REQ_VALIDATE_ON_EDIT")
def test_shell_command_changing_nothing_with_a_design_directory_runs_nothing(make_spec):
    spec_dir = make_spec({**DESIGN_FILES, "roles.yaml": "id: X\n"})
    use_id = str(uuid4())
    run_hook(bash("PreToolUse", use_id), spec_dir.parent)
    result = run_hook(bash("PostToolUse", use_id), spec_dir.parent)
    assert (result.returncode, result.stderr) == (0, "")
