"""Tests for the scanner: which files git lists, and the markers the files hold (Task 4).

Marker text is built with `support.specs.marker`, never written as a literal: origo scans its own
repository, and a literal here would be read as a marker.
"""

import contextlib
import os
import stat
import sys
from pathlib import Path

import pytest
from markers import collect_verified_ids
from support.specs import MINIMAL, REPO, git, git_init, marker

from origo import cli, code_markers
from origo.code_markers import (
    Marker,
    comment_markers,
    listed_files,
    pytest_markers,
    scan_markers,
)
from origo.findings import Location, format_text
from origo.model import IMPLEMENTS, VERIFIES
from origo.store import load_spec

m = marker
a = m(VERIFIES, "REQ_A")


def v(*ids):
    return m(VERIFIES, *ids)


def i(*ids):
    return m(IMPLEMENTS, *ids)


def write(root: Path, name: str, text: str | bytes) -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
    return path


@pytest.mark.verifies("REQ_MARKER_SYNTAX")
def test_comment_markers_in_any_comment_syntax():
    text = "\n".join(
        [
            f"# {i('DESIGN_A')}",
            f"x = 1  // {v('REQ_A', 'ARCH_A')}",
            f"/* {v('REQ_A', 'DESIGN_A')} */",
            f"<!-- {v('STORY_A')} -->",
        ]
    )
    assert comment_markers(text) == [
        (1, IMPLEMENTS, "DESIGN_A"),
        (2, VERIFIES, "REQ_A"),
        (2, VERIFIES, "ARCH_A"),
        (3, VERIFIES, "REQ_A"),
        (3, VERIFIES, "DESIGN_A"),
        (4, VERIFIES, "STORY_A"),
    ]


REQ_A = (VERIFIES, "REQ_A")
REQ_B = (VERIFIES, "REQ_B")
DESIGN_A = (IMPLEMENTS, "DESIGN_A")
GRAMMAR = [
    (a + " and more prose", [REQ_A]),
    (a + ".", []),
    ("<!-- " + a + "-->", []),
    (a + ",", []),
    (v("REQ_A", "req_b"), []),
    (i("DESIGN_…"), []),
    (v("req_a"), []),
    (v("REQ_X_EXAMPLE"), []),
    (a + " , REQ_B", [REQ_A, REQ_B]),
    (a + ",  REQ_B", [REQ_A, REQ_B]),
    (v("REQ_X_EXAMPLE", "REQ_A"), [REQ_A]),
    (v("REQ_A", "REQ_A"), [REQ_A]),
    (i("DESIGN_A") + " " + v("req_a"), [DESIGN_A]),
    (i("DESIGN_A") + " " + a, [DESIGN_A, REQ_A]),
    (a.replace("origo", "Origo"), []),
    (a.replace("verifies", "Verifies"), []),
    (a.replace(": ", ":"), []),
    ("x" + a, []),
    ("_" + a, []),
    (m("implement", "DESIGN_A"), []),
    (a.replace(" ", "\t"), [REQ_A]),
    (a + "\t,\tREQ_B", [REQ_A, REQ_B]),
]


@pytest.mark.verifies("REQ_MARKER_SYNTAX")
@pytest.mark.parametrize(("line", "named"), GRAMMAR)
def test_marker_grammar(line, named):
    assert [(verb, target) for _, verb, target in comment_markers(line)] == named


@pytest.mark.verifies("REQ_MARKER_SYNTAX", "REQ_MARKER_PYTEST")
def test_line_numbers_as_an_editor_counts():
    text = "a\r\nb\x0c # " + a + "\re\n# " + i("DESIGN_A") + "\r\n"
    assert comment_markers(text) == [(2, VERIFIES, "REQ_A"), (4, IMPLEMENTS, "DESIGN_A")]
    assert comment_markers("a\u2028# " + a) == [(1, VERIFIES, "REQ_A")]
    assert comment_markers("a\n\u2028b # " + i("DESIGN_A")) == [(2, IMPLEMENTS, "DESIGN_A")]
    source = 'import pytest\r\r\n@pytest.mark.verifies("REQ_A")\ndef test_a(): pass\n'
    assert pytest_markers(source) == [(3, "REQ_A")]


PYTEST_SOURCE = """\
import pytest
from pytest import mark
pytestmark = [pytest.mark.verifies("REQ_A")]
@pytest.mark.verifies("REQ_A", "ARCH_A")
def test_a(): pass
@pytest.mark.verifies("STORY_A")
class TestB:
    pytestmark = pytest.mark.verifies("REQ_B")
    @mark.verifies(NAME, "REQ_X_EXAMPLE", "req_c", "REQ_C", "REQ_C", key="REQ_K")
    async def test_b(self): pass
@pytest.mark.parametrize("x", [pytest.param(1, marks=pytest.mark.verifies("DESIGN_A"))])
@auth.verifies("admin")
@pytest.mark.verifies(
    "REQ_D",
)
def test_c(x): pass
"""


@pytest.mark.verifies("REQ_MARKER_PYTEST")
def test_pytest_markers():
    assert pytest_markers(PYTEST_SOURCE) == [
        (3, "REQ_A"),
        (4, "REQ_A"),
        (4, "ARCH_A"),
        (6, "STORY_A"),
        (8, "REQ_B"),
        (9, "req_c"),
        (9, "REQ_C"),
        (11, "DESIGN_A"),
        (13, "REQ_D"),
    ]
    for source in (
        "def broken(:  # verifies\n",
        "a\0b  # verifies\n",
        "x = " + "-" * 200_000 + "1  # verifies\n",
        "x = a" + " + a" * 10_000 + "  # verifies\n",
    ):
        assert pytest_markers(source) == []


@pytest.mark.verifies("REQ_MARKER_PYTEST", "REQ_MARKER_SYNTAX")
def test_files_without_the_word_are_not_parsed(monkeypatch):
    parsed = []
    monkeypatch.setattr(code_markers, "_parse", lambda text: parsed.append(text))
    assert pytest_markers("x = 1\n") == []
    assert parsed == []
    assert pytest_markers("x = 1  # verifies\n") == []
    assert parsed == ["x = 1  # verifies\n"]


NEWER_SYNTAX = "try:\n    pass\nexcept ValueError, TypeError:\n    pass\n"


@pytest.mark.verifies("REQ_MARKER_PYTEST")
@pytest.mark.skipif(sys.version_info >= (3, 14), reason="this Python reads the syntax")
def test_pytest_markers_in_a_syntax_newer_than_this_python():
    source = NEWER_SYNTAX + '@pytest.mark.verifies("REQ_A")\ndef test_a(): pass\n'
    assert pytest_markers(source) == []


@pytest.mark.verifies("REQ_MARKER_SCAN_SCOPE")
def test_git_helper_ignores_the_developers_git_config(tmp_path, monkeypatch):
    home = tmp_path / "home"
    write(home, ".gitconfig", "[alias]\n\tzz = status\n")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home))
    git_init(tmp_path / "r")
    assert git(tmp_path / "r", "config", "--get", "alias.zz", check=False) == ""


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "r"
    git_init(root)
    return root


@pytest.mark.verifies("REQ_MARKER_SCAN_SCOPE")
def test_listed_files_under_the_root_only(repo):
    write(repo, "a.py", "")
    write(repo, "sub/t.py", "")
    git(repo, "add", "sub/t.py")
    write(repo, "sub/u.py", "")
    write(repo, "sub/ignored.py", "")
    write(repo, ".gitignore", "ignored.py\n")
    assert listed_files(repo / "sub") == ([repo / "sub/t.py", repo / "sub/u.py"], None)


@pytest.mark.verifies("REQ_MARKER_SCAN_SCOPE")
def test_listed_files_ignore_hook_environment(tmp_path, monkeypatch):
    other, root = tmp_path / "other", tmp_path / "root"
    for repo_dir, names in ((other, ["o.py"]), (root, ["r.py", "r2.py"])):
        git_init(repo_dir)
        for name in names:
            write(repo_dir, name, "")
    ignore = write(tmp_path, "ignore", "r2.py\n")
    config = write(tmp_path, "gitconfig", f"[core]\n\texcludesFile = {ignore}\n")
    monkeypatch.setenv("GIT_DIR", str(other / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(other))
    monkeypatch.setenv("GIT_INDEX_FILE", str(other / ".git/index"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    assert listed_files(root) == ([root / "r.py"], None)


@pytest.mark.verifies("REQ_MARKER_SCAN_SCOPE")
def test_listed_files_without_a_working_git(tmp_path, repo, monkeypatch):
    plain = tmp_path / "plain"
    write(plain, "p.py", "")
    assert listed_files(plain) == ([], None)
    write(repo, "a.py", "")
    fake = tmp_path / "bin"
    write(fake, "git", "#!/bin/sh\nexec sleep 5\n").chmod(0o755)
    monkeypatch.setattr(code_markers, "GIT_TIMEOUT", 0.5)
    with monkeypatch.context() as slow:
        slow.setenv("PATH", f"{fake}{os.pathsep}{os.environ['PATH']}")
        assert listed_files(repo) == (
            [],
            "no marker was read: git did not finish within 0.5 seconds",
        )
    with monkeypatch.context() as missing:
        missing.setenv("PATH", "")
        files, message = listed_files(repo)
    assert files == [] and message.startswith("no marker was read: git cannot be run: ")
    (repo / ".git/index").write_bytes(b"garbage")
    files, message = listed_files(repo)
    assert files == [] and message.startswith("no marker was read: git exited with status ")


@pytest.mark.verifies("REQ_MARKER_SCAN_SCOPE")
def test_listed_files_odd_names(repo):
    write(repo, "a b.py", "")
    write(repo, "café.py", "")
    with contextlib.suppress(OSError):  # a file system may refuse such a name
        write(repo, os.fsdecode(b"\xff.py"), "")
    write(repo, "c.py", "base\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    git(repo, "checkout", "-q", "-b", "other")
    write(repo, "c.py", "other\n")
    git(repo, "commit", "-q", "-am", "other")
    git(repo, "checkout", "-q", "main")
    write(repo, "c.py", "main\n")
    git(repo, "commit", "-q", "-am", "main")
    git(repo, "merge", "other", check=False)
    files, message = listed_files(repo)
    names = sorted(path.name for path in files)
    assert message is None
    assert names == ["a b.py", "c.py", "café.py"]
    assert git(repo, "ls-files", "-u").count("c.py") == 3  # git lists the conflicted file thrice


@pytest.mark.verifies("REQ_MARKER_SCAN_SCOPE")
def test_scan_skips_what_it_cannot_read(repo):
    write(repo, "src/ok.py", f"# {a}\n")
    write(repo, "src/bad.txt", b"\xff\n" + f"# {a}\n".encode())
    write(repo, "src/bin.dat", b"\0\n" + f"# {a}\n".encode())
    (repo / "link.py").symlink_to("src/ok.py")
    write(repo, "gone.py", f"# {a}\n")
    git(repo, "add", "gone.py")
    (repo / "gone.py").unlink()
    git_init(repo / "nested")
    write(repo, "nested/n.py", f"# {a}\n")
    write(repo, "spec/x.md", f"{a}\n")
    write(repo, "docs/design/y.md", f"{a}\n")
    if os.geteuid() != 0:
        write(repo, "locked.py", f"# {a}\n").chmod(0)
    git(repo, "update-index", "--add", "--cacheinfo", f"160000,{'1' * 40},sub")
    found = scan_markers(repo, (repo / "spec", repo / "docs/design"))
    assert found == ((Marker(VERIFIES, "REQ_A", Location(repo / "src/ok.py", 1)),), None)
    if os.geteuid() != 0:
        (repo / "locked.py").chmod(stat.S_IRUSR | stat.S_IWUSR)


@pytest.mark.verifies("REQ_MARKER_SCAN_SCOPE")
def test_scan_skips_links_that_leave_or_loop(repo, tmp_path):
    write(tmp_path, "outside.py", f"# {a}\n")
    (repo / "out.py").symlink_to("../outside.py")
    (repo / "a").symlink_to("b")
    (repo / "b").symlink_to("a")
    git(repo, "add", "out.py", "a", "b")
    assert scan_markers(repo, ()) == ((), None)


@pytest.mark.verifies("REQ_MARKER_SCAN_SCOPE")
@pytest.mark.parametrize(("nul_at", "read"), [(7999, False), (8000, True)])
def test_scan_probes_the_first_8000_bytes_for_nul(repo, nul_at, read):
    first = f"# {a}\n".encode()
    write(repo, "f.dat", first + b"x" * (nul_at - len(first)) + b"\0\n")
    found, message = scan_markers(repo, ())
    assert message is None
    assert [(mk.location.path.name, mk.location.line) for mk in found] == (
        [("f.dat", 1)] if read else []
    )


@pytest.mark.verifies("REQ_MARKER_SYNTAX", "REQ_MARKER_PYTEST")
def test_scan_reads_a_bom_file(repo):
    bom = b"\xef\xbb\xbf"
    decorator = '@pytest.mark.verifies("REQ_B")'
    write(repo, "t.py", bom + f"# {a}\nimport pytest\n{decorator}\ndef t(): pass\n".encode())
    write(repo, "u.py", f'@pytest.mark.verifies("REQ_A")  # {a}\ndef t(): pass\n')
    write(repo, "w.py", f"def broken(:\n# {a}\n")
    found, message = scan_markers(repo, ())
    assert message is None
    assert [(mk.location.path.name, mk.location.line, mk.target) for mk in found] == [
        ("t.py", 1, "REQ_A"),
        ("t.py", 3, "REQ_B"),
        ("u.py", 1, "REQ_A"),
        ("w.py", 2, "REQ_A"),
    ]


@pytest.mark.verifies("REQ_MARKER_SCAN_SCOPE")
def test_load_spec_fills_markers(make_spec):
    spec_dir = make_spec(MINIMAL)
    root = spec_dir.parent
    write(root, "src/x.py", f"# {i('DESIGN_A')}\n")
    spec, findings = load_spec(spec_dir)
    assert (spec.markers, findings) == ((), [])
    git_init(root)
    spec, findings = load_spec(spec_dir)
    marked = Marker(IMPLEMENTS, "DESIGN_A", Location(spec.root / "src/x.py", 1))
    assert (spec.markers, findings) == ((marked,), [])


@pytest.mark.verifies("REQ_MARKER_SCAN_SCOPE", "REQ_FINDING_FORMAT", "STORY_MARK_CODE")
def test_marker_scan_warning(make_spec, capsys):
    spec_dir = make_spec(MINIMAL)
    root = spec_dir.parent
    git_init(root)
    write(root, "src/x.py", f"# {i('DESIGN_A')}\n")
    (root / ".git/index").write_bytes(b"garbage")
    spec, findings = load_spec(spec_dir)
    [finding] = findings
    assert spec.markers == ()
    assert (finding.rule, finding.location, finding.object_id) == (
        "marker-scan",
        Location(spec.root),
        None,
    )
    assert format_text(findings, spec.root).startswith(
        ".: warning [marker-scan] no marker was read: "
    )
    assert cli.main(["validate", str(spec_dir)]) == 0
    assert "[marker-scan]" in capsys.readouterr().out


@pytest.mark.verifies("REQ_MARKER_SCAN_SCOPE")
def test_no_scan_without_a_project(tmp_path, make_spec):
    root = tmp_path / "r"
    git_init(root)
    write(root, "src/x.py", f"# {v('REQ_Z')}\n")
    spec, findings = load_spec(root / "spec")
    assert ([f.rule for f in findings], spec.markers) == (["missing-spec-dir"], ())
    spec_dir = make_spec(MINIMAL, project=None)
    git_init(spec_dir.parent)
    write(spec_dir.parent, "src/x.py", f"# {v('REQ_Z')}\n")
    spec, findings = load_spec(spec_dir)
    assert spec.markers == ()
    assert "marker-scan" not in {f.rule for f in findings}


def test_own_repository_markers_match_tools_markers():
    spec, _ = load_spec(REPO / "spec")
    verified = {mk.target for mk in spec.markers if mk.verb == VERIFIES}
    assert verified == set(collect_verified_ids(REPO / "tests", REPO))
    assert [mk for mk in spec.markers if mk.verb == IMPLEMENTS] == []
