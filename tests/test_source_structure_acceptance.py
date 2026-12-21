"""The acceptance of STORY_SOURCE_STRUCTURE, item by item, through `cli.main`.

Marker text comes from `support.specs.marker`, never from a literal: origo scans its own repository.
"""

import json
from pathlib import Path

import pytest
from ruamel.yaml import YAML
from support.browse import sphinx_build, table_rows
from support.specs import ARCH_FILE, DESIGNED, MINIMAL, arch, git_init, marker, req, story

from origo.cli import main

FILES = {
    **DESIGNED,
    "stories/STORY_B.yaml": story("STORY_B") + req("REQ_B", "STORY_B"),
    ARCH_FILE: arch("ARCH_A", "[REQ_A]", location="[src/a]", uses="[ARCH_B]")
    + arch("ARCH_B", "[REQ_B]", location="[src/b.py]"),
}


def _project(make_spec, files) -> tuple[Path, Path]:
    spec_dir = make_spec(files)
    root = spec_dir.parent
    git_init(root)
    (root / "src/a").mkdir(parents=True)
    (root / "src/a/x.py").write_text("# " + marker("implements", "DESIGN_A") + "\n")
    (root / "src/b.py").write_text("\n")
    return spec_dir, root


def _run(capsys, *argv) -> tuple[int, str]:
    capsys.readouterr()
    status = main([*map(str, argv)])
    return status, capsys.readouterr().out


def _ids(text: str) -> list[str]:
    return [item["id"] for item in YAML(typ="safe").load(text)]


@pytest.mark.verifies("STORY_SOURCE_STRUCTURE")
def test_story_source_structure_acceptance(make_spec, tmp_path, capsys):
    spec_dir, root = _project(make_spec, FILES)
    # (1) a design implemented inside its component: no finding
    assert _run(capsys, "validate", spec_dir) == (0, "0 error(s), 0 warning(s)\n")
    # (3) the overview and the story's slice
    status, out = _run(capsys, "architecture", spec_dir)
    assert status == 0 and _ids(out) == ["ARCH_A", "ARCH_B"]
    assert YAML(typ="safe").load(out)[1]["used_by_components"] == ["ARCH_A"]
    status, out = _run(capsys, "context", "STORY_A", spec_dir)
    assert status == 0 and _ids(out)[-3:] == ["ARCH_A", "ARCH_B", "DESIGN_A"]
    # (4) the site
    docs, html = tmp_path / "docs", tmp_path / "html"
    assert main(["compile", str(spec_dir), "-o", str(docs)]) == 0
    assert sphinx_build(docs, html).returncode == 0
    rows = table_rows(html, "architecture.html", "Components")
    assert [r[0] for r in rows[1:]] == ["ARCH_A", "ARCH_B"]
    assert rows[1][4:6] == ["src/a", "ARCH_B"]
    # (2) the same design implemented outside it: one warning
    (root / "src/b.py").write_text("\n# " + marker("implements", "DESIGN_A") + "\n")
    status, out = _run(capsys, "validate", spec_dir)
    assert status == 0
    assert out.count("warning [code-outside-component]") == 1 and "src/b.py:2" in out
    # failure case: a location outside the project
    broken = {**FILES, ARCH_FILE: arch("ARCH_A", "[REQ_A]", location="[/etc]")}
    spec_dir, _ = _project(make_spec, broken)
    status, out = _run(capsys, "validate", spec_dir)
    assert status == 1 and "error [location-path]" in out
    assert main(["compile", str(spec_dir), "-o", str(tmp_path / "again")]) == 1


CLEAN = "0 error(s), 0 warning(s)\n"
REQ_A = "[REQ_A]"
_A_B = arch("ARCH_B", "[REQ_B]", location="[src/b.py]")


@pytest.mark.verifies("STORY_SOURCE_STRUCTURE")
@pytest.mark.parametrize(
    "arch_text, status, rule",
    [
        (
            arch("ARCH_A", REQ_A, location="[src/a, src/missing]", uses="[ARCH_B]") + _A_B,
            0,
            None,
        ),
        (
            arch("ARCH_A", REQ_A, location="[src/../src/a]", uses="[ARCH_B]") + _A_B,
            1,
            "location-path",
        ),
        (
            arch("ARCH_A", REQ_A, location="[src/a]", uses="[ARCH_B]")
            + arch("ARCH_B", "[REQ_B]", location="[src/a]"),
            1,
            "location-overlap",
        ),
        (arch("ARCH_A", REQ_A, location="[src/a]", uses="[ARCH_A]") + _A_B, 1, "uses-self"),
        (
            arch("ARCH_A", REQ_A, location="[src/a]", uses="[ARCH_B]")
            + arch("ARCH_B", "[REQ_B]", location="[src/b.py]", uses="[ARCH_A]"),
            0,
            None,
        ),
    ],
)
def test_story_failure_cases_of_validate(make_spec, tmp_path, capsys, arch_text, status, rule):
    spec_dir, _ = _project(make_spec, {**FILES, ARCH_FILE: arch_text})
    code, out = _run(capsys, "validate", spec_dir)
    assert code == status
    if rule is None:
        assert out == CLEAN
        return
    assert f"error [{rule}]" in out
    if rule == "location-overlap":
        assert "error [location-path]" not in out and out.count("error [location-overlap]") == 1
    if rule == "location-path":
        assert main(["compile", str(spec_dir), "-o", str(tmp_path / "out")]) == 1


@pytest.mark.verifies("STORY_SOURCE_STRUCTURE")
def test_story_without_components(make_spec, tmp_path, capsys):
    spec_dir = make_spec(MINIMAL)
    assert _run(capsys, "validate", spec_dir) == (0, CLEAN)
    assert _run(capsys, "architecture", spec_dir) == (0, "[]\n")
    status, out = _run(capsys, "context", "STORY_A", spec_dir)
    assert status == 0 and not [i for i in _ids(out) if i.startswith("ARCH_")]
    out_dir = tmp_path / "out"
    assert main(["compile", str(spec_dir), "-o", str(out_dir)]) == 0
    assert not (out_dir / "architecture.rst").exists()
    assert "toctree" not in (out_dir / "index.rst").read_text(encoding="utf-8")
    versions = json.loads((out_dir / "needs.json").read_text(encoding="utf-8"))["versions"]
    keys = {"location", "uses", "used_by_components"}
    assert not [n for v in versions.values() for n in v["needs"].values() if keys & set(n)]


@pytest.mark.verifies("STORY_SOURCE_STRUCTURE")
def test_story_outside_git(make_spec, capsys):
    spec_dir = make_spec(FILES)
    root = spec_dir.parent
    (root / "src/a").mkdir(parents=True)
    (root / "src/a/x.py").write_text("# " + marker("implements", "DESIGN_A") + "\n")
    (root / "src/b.py").write_text("\n# " + marker("implements", "DESIGN_A") + "\n")
    assert _run(capsys, "validate", spec_dir) == (0, CLEAN)
