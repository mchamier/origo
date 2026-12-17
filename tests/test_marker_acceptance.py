"""The acceptance items of REQ_MARKER_SYNTAX, REQ_MARKER_PYTEST and REQ_MARKER_SCAN_SCOPE, run as
written: through `origo show` and `origo validate` on a project in a git repository.

Marker text comes from `support.specs.marker`, never from a literal: origo scans its own repository,
and a literal marker in a test is a finding.
"""

import shutil
from pathlib import Path

import pytest
from ruamel.yaml import YAML
from support.specs import DESIGNED, git, git_init, marker, req, story

from origo.cli import main
from origo.validate import run_validation


def _put(root: Path, name: str, text: str | bytes) -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
    return path


def _numbered(at: dict[int, str]) -> str:
    """A text whose given line numbers hold the given lines, and whose other lines are blank."""
    return "".join(f"{at.get(number, '')}\n" for number in range(1, max(at) + 1))


def _project(make_spec, files=DESIGNED) -> tuple[Path, Path]:
    """The spec directory and project root of a spec in a fresh git repository."""
    spec_dir = make_spec(files)
    git_init(spec_dir.parent)
    return spec_dir, spec_dir.parent


def _show(capsys, spec_dir, oid):
    assert main(["show", oid, str(spec_dir)]) == 0
    return YAML(typ="safe").load(capsys.readouterr().out)


def _where(capsys, spec_dir, oid, key):
    return _show(capsys, spec_dir, oid).get(key)


def _verifies(*ids):
    return "# " + marker("verifies", *ids)


def _decorator(*ids):
    return "@pytest.mark.verifies(" + ", ".join(f'"{oid}"' for oid in ids) + ")"


@pytest.mark.verifies("REQ_MARKER_SYNTAX")
def test_c_comment_styles(make_spec, capsys):
    spec_dir, root = _project(make_spec)
    lines = {
        2: "// " + marker("implements", "DESIGN_A"),
        4: "/* " + marker("verifies", "REQ_A", "DESIGN_A") + " */",
    }
    _put(root, "src/a.c", _numbered(lines))
    assert _where(capsys, spec_dir, "DESIGN_A", "implemented_in") == ["src/a.c:2"]
    assert _where(capsys, spec_dir, "DESIGN_A", "verified_in") == ["src/a.c:4"]


@pytest.mark.verifies("REQ_MARKER_SYNTAX")
def test_markdown_and_prose_markers(make_spec, capsys):
    spec_dir, root = _project(make_spec)
    lines = {
        1: "<!-- " + marker("verifies", "REQ_A") + " -->",
        2: marker("verifies", "REQ_A") + " and more prose",
        3: _verifies("REQ_X_EXAMPLE", "REQ_A"),
    }
    _put(root, "README.md", _numbered(lines))
    assert [f for f in run_validation(spec_dir)[1] if f.rule == "marker-target"] == []
    expected = ["README.md:1", "README.md:2", "README.md:3"]
    assert _where(capsys, spec_dir, "REQ_A", "verified_in") == expected


@pytest.mark.verifies("REQ_MARKER_SYNTAX")
def test_two_markers_on_one_line(make_spec, capsys):
    spec_dir, root = _project(make_spec)
    line = "# " + marker("implements", "DESIGN_A") + " " + marker("verifies", "REQ_A")
    _put(root, "src/b.py", line + "\n")
    assert _where(capsys, spec_dir, "DESIGN_A", "implemented_in") == ["src/b.py:1"]
    assert _where(capsys, spec_dir, "REQ_A", "verified_in") == ["src/b.py:1"]


@pytest.mark.verifies("REQ_MARKER_SYNTAX")
def test_lone_cr_and_byte_order_mark(make_spec, capsys):
    spec_dir, root = _project(make_spec)
    _put(root, "src/c.py", b"x = 1\r" + _verifies("REQ_A").encode() + b"\n")
    _put(root, "src/d.py", b"\xef\xbb\xbf" + _verifies("REQ_A").encode() + b"\n")
    assert _where(capsys, spec_dir, "REQ_A", "verified_in") == ["src/c.py:2", "src/d.py:1"]


@pytest.mark.verifies("REQ_MARKER_PYTEST")
def test_decorator_names_requirement_and_story(make_spec, capsys):
    spec_dir, root = _project(make_spec)
    lines = {1: "import pytest", 5: _decorator("REQ_A", "STORY_A"), 6: "def test_a(): pass"}
    _put(root, "tests/test_a.py", _numbered(lines))
    assert _where(capsys, spec_dir, "REQ_A", "verified_in") == ["tests/test_a.py:5"]
    assert _where(capsys, spec_dir, "STORY_A", "verified_in") == ["tests/test_a.py:5"]


@pytest.mark.verifies("REQ_MARKER_PYTEST")
def test_decorators_of_a_class_and_a_method(make_spec, capsys):
    spec_dir, root = _project(make_spec)
    lines = {
        1: "import pytest",
        3: _decorator("REQ_A"),
        4: "class TestB:",
        6: "    " + _decorator("REQ_A"),
        7: "    def test_b(self): pass",
    }
    _put(root, "tests/test_b.py", _numbered(lines))
    expected = ["tests/test_b.py:3", "tests/test_b.py:6"]
    assert _where(capsys, spec_dir, "REQ_A", "verified_in") == expected


@pytest.mark.verifies("REQ_MARKER_PYTEST")
def test_pytestmark_and_pytest_param(make_spec, capsys):
    spec_dir, root = _project(make_spec)
    param = (
        '@pytest.mark.parametrize("n", [pytest.param(1, marks=pytest.mark.verifies("STORY_A"))])'
    )
    lines = {
        1: "import pytest",
        3: 'pytestmark = [pytest.mark.verifies("REQ_A")]',
        8: param,
        9: "def test_d(n): pass",
    }
    _put(root, "tests/test_d.py", _numbered(lines))
    assert _where(capsys, spec_dir, "REQ_A", "verified_in") == ["tests/test_d.py:3"]
    assert _where(capsys, spec_dir, "STORY_A", "verified_in") == ["tests/test_d.py:8"]


@pytest.mark.verifies("REQ_MARKER_PYTEST")
def test_unparsable_file_keeps_its_comment_markers(make_spec, capsys):
    spec_dir, root = _project(make_spec)
    _put(root, "tests/test_c.py", "def broken(:\n" + _verifies("REQ_A") + "\n")
    findings = run_validation(spec_dir)[1]
    assert [f for f in findings if f.location.path.name == "test_c.py"] == []
    assert _where(capsys, spec_dir, "REQ_A", "verified_in") == ["tests/test_c.py:2"]


@pytest.mark.verifies("REQ_MARKER_SCAN_SCOPE")
def test_tracked_untracked_and_ignored_files(make_spec, capsys):
    spec_dir, root = _project(make_spec)
    line = "# " + marker("implements", "DESIGN_A") + "\n"
    for name in ("src/a.py", "src/b.py", "build/c.py"):
        _put(root, name, line)
    _put(root, ".gitignore", "build/\n")
    git(root, "add", "src/a.py")
    expected = ["src/a.py:1", "src/b.py:1"]
    assert _where(capsys, spec_dir, "DESIGN_A", "implemented_in") == expected


@pytest.mark.verifies("REQ_MARKER_SCAN_SCOPE")
def test_project_root_below_the_repository_top(make_spec, tmp_path, monkeypatch, capsys):
    make_spec(DESIGNED)
    repo = tmp_path / "repo"
    repo.mkdir()
    shutil.move(str(tmp_path / "project"), str(repo / "app"))
    git_init(repo)
    line = "# " + marker("implements", "DESIGN_A") + "\n"
    _put(repo, "app/src/a.py", line)
    _put(repo, "lib/b.py", line)
    monkeypatch.chdir(repo)
    assert main(["show", "DESIGN_A", "app/spec"]) == 0
    data = YAML(typ="safe").load(capsys.readouterr().out)
    assert data["implemented_in"] == ["src/a.py:1"]


@pytest.mark.verifies("REQ_MARKER_SCAN_SCOPE")
def test_spec_and_design_texts_are_not_scanned(make_spec):
    quoted = marker("verifies", "REQ_Z")
    files = {
        **DESIGNED,
        "stories/STORY_A.yaml": story("STORY_A", title="A")
        + req("REQ_A", "STORY_A", description=f"|\n    text\n    {quoted}\n"),
    }
    spec_dir, root = _project(make_spec, files)
    _put(root, "docs/design/notes.md", quoted + "\n")
    git(root, "add", "docs/design/notes.md")
    assert [f for f in run_validation(spec_dir)[1] if f.rule == "marker-target"] == []


@pytest.mark.verifies("REQ_MARKER_SCAN_SCOPE")
def test_git_failure_gives_one_warning(make_spec, capsys):
    spec_dir, root = _project(make_spec)
    _put(root, "src/a.py", "# " + marker("implements", "DESIGN_A") + "\n")
    (root / ".git/index").write_bytes(b"garbage")
    [finding] = run_validation(spec_dir)[1]
    assert (finding.rule, finding.location.path, finding.location.line) == (
        "marker-scan",
        spec_dir.parent,
        None,
    )
    assert main(["validate", str(spec_dir)]) == 0
    capsys.readouterr()
    assert "implemented_in" not in _show(capsys, spec_dir, "DESIGN_A")
