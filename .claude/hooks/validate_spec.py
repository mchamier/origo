"""Validate the spec after every agent change under spec/ or docs/design/ (stdlib only).

One script for three events: PreToolUse (Bash) saves a fingerprint of the spec directory,
PostToolUse and PostToolUseFailure (Bash) compare against it, and PostToolUse of a file tool
checks the file's path. Exit status 2 sends stderr to Claude (REQ_VALIDATE_ON_EDIT).
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

SUMMARY = re.compile(r"^(\d+) error\(s\), (\d+) warning\(s\)$")
FILE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
FAILED = "origo validate did not complete: "
MAX_AGE = 24 * 3600


def _design_dir(spec_dir: Path) -> Path:
    """docs/design/ under the project root, which the validator reads with the spec."""
    return spec_dir.parent / "docs" / "design"


def _digests(directory: Path, prefix: str) -> dict[str, str]:
    if not directory.is_dir():
        return {}
    return {
        prefix + path.relative_to(directory).as_posix(): hashlib.sha256(
            path.read_bytes()
        ).hexdigest()
        for path in sorted(directory.rglob("*"))
        if path.is_file()
    }


def fingerprint(spec_dir: Path) -> dict[str, str]:
    """Map the POSIX path of every file under spec_dir, and of every file under docs/design/
    (keyed ../docs/design/<rel>, which no file under spec_dir can have), to its SHA-256 digest."""
    return {**_digests(spec_dir, ""), **_digests(_design_dir(spec_dir), "../docs/design/")}


def command(spec_dir: Path) -> list[str]:
    """The command that validates spec_dir with the origo of this repository."""
    repo = Path(__file__).resolve().parents[2]
    return ["uv", "run", "--project", str(repo), "origo", "validate", str(spec_dir)]


def judge(returncode: int, stdout: str) -> str | None:
    """None when the run is clean, the findings when it has errors, else a failure message."""
    lines = [line for line in stdout.splitlines() if line.strip()]
    match = SUMMARY.match(lines[-1]) if lines else None
    if returncode not in (0, 1):
        return f"{FAILED}exit status {returncode}"
    if match is None:
        return f"{FAILED}no summary line"
    if (returncode == 1) != (int(match.group(1)) > 0):
        return f'{FAILED}exit status {returncode} disagrees with "{lines[-1]}"'
    return stdout if returncode == 1 else None


def run_origo(cmd: Sequence[str], timeout: float = 45) -> str | None:
    """Run the validation command and judge its result."""
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    except FileNotFoundError:
        return f"{FAILED}not found"
    except subprocess.TimeoutExpired:
        return f"{FAILED}no result within {timeout} s"
    return judge(done.returncode, done.stdout)


def _state_file(payload: dict[str, Any]) -> Path:
    name = f"{payload.get('session_id', '')}-{payload.get('tool_use_id', '')}"
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", name)
    return Path(tempfile.gettempdir()) / "origo-validate-hook" / f"{safe}.json"


def _drop_stale(directory: Path) -> None:
    for old in directory.glob("*.json"):
        if time.time() - old.stat().st_mtime > MAX_AGE:
            old.unlink(missing_ok=True)


def _save(payload: dict[str, Any], spec_dir: Path) -> None:
    saved = _state_file(payload)
    saved.parent.mkdir(parents=True, exist_ok=True)
    _drop_stale(saved.parent)
    saved.write_text(json.dumps(fingerprint(spec_dir)), encoding="utf-8")


def _shell_changed(payload: dict[str, Any], spec_dir: Path) -> bool:
    saved = _state_file(payload)
    try:
        before = json.loads(saved.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        before = None
    saved.unlink(missing_ok=True)
    return before != fingerprint(spec_dir)


def _file_in_spec(payload: dict[str, Any], spec_dir: Path) -> bool:
    given = payload.get("tool_input", {})
    raw = given.get("notebook_path" if payload["tool_name"] == "NotebookEdit" else "file_path")
    if not raw:
        return False
    path = (Path(payload.get("cwd") or ".") / raw).resolve()
    return any(d == path or d in path.parents for d in (spec_dir, _design_dir(spec_dir).resolve()))


def _should_validate(payload: dict[str, Any], spec_dir: Path) -> bool:
    if payload["tool_name"] == "Bash":
        return _shell_changed(payload, spec_dir)
    if payload["tool_name"] in FILE_TOOLS and payload["hook_event_name"] == "PostToolUse":
        return _file_in_spec(payload, spec_dir)
    return False


def _save_before_bash(payload: dict[str, Any], spec_dir: Path) -> None:
    if payload.get("tool_name") == "Bash":
        with contextlib.suppress(Exception):  # exit status 2 here would block the command
            _save(payload, spec_dir)


def handle(payload: dict[str, Any]) -> tuple[int, str]:
    """Return the exit status and the text for stderr."""
    event = payload.get("hook_event_name")
    project = os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or "."
    spec_dir = (Path(project) / "spec").resolve()
    if event == "PreToolUse":
        _save_before_bash(payload, spec_dir)
        return 0, ""
    try:
        message = run_origo(command(spec_dir)) if _should_validate(payload, spec_dir) else None
    except Exception as error:
        message = f"{FAILED}hook error: {error}"
    return (2, message) if message else (0, "")


def main() -> int:
    status, text = handle(json.load(sys.stdin))
    if text:
        sys.stderr.write(text if text.endswith("\n") else text + "\n")
    return status


if __name__ == "__main__":
    sys.exit(main())
