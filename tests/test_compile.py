"""Tests for `origo compile`, without Sphinx."""

import runpy
from pathlib import Path

import pytest
from support.specs import MINIMAL, arch, req

from origo.cli import main
from origo.docs_project import PROJECT_FILES, index_rst
from origo.model import ObjectType
from origo.sphinx_config import needs_config


@pytest.mark.verifies("REQ_COMPILE_PROJECT", "REQ_SPHINX_CONFIG_FROM_MODEL")
def test_compile_writes_the_project(make_spec, monkeypatch, capsys):
    monkeypatch.chdir(make_spec(MINIMAL).parent)
    assert main(["compile"]) == 0
    assert capsys.readouterr().out == ""
    out = Path("build/docs")
    assert sorted(p.name for p in out.iterdir()) == sorted(PROJECT_FILES)
    conf = (out / "conf.py").read_text(encoding="utf-8")
    assert not any(line.startswith(("import", "from")) for line in conf.splitlines())
    namespace = runpy.run_path(str(out / "conf.py"))
    assert namespace["extensions"] == ["sphinx_needs"]
    assert namespace["project"] == "demo"
    for key, value in needs_config().items():
        assert namespace[key] == value
    index = (out / "index.rst").read_text(encoding="utf-8")
    lines = index.splitlines()
    assert index == index_rst()
    assert lines.count(".. needimport:: needs.json") == len(ObjectType)
    assert sum(line.startswith("   :filter:") for line in lines) == len(ObjectType)
    assert not any(line.startswith(".. role::") for line in lines)


@pytest.mark.verifies("REQ_COMPILE_PROJECT")
def test_compile_with_a_warning(make_spec, tmp_path, capsys):
    spec_dir = make_spec({**MINIMAL, "notes.yaml": "- note: x\n"})
    out = tmp_path / "out"
    assert main(["compile", str(spec_dir), "-o", str(out)]) == 0
    assert "warning [unexpected-file]" in capsys.readouterr().out
    assert all((out / name).is_file() for name in PROJECT_FILES)


@pytest.mark.verifies("REQ_COMPILE_PROJECT", "REQ_COMPILE_NEEDS_JSON", "STORY_BROWSE_SPEC")
@pytest.mark.parametrize("prior_good_compile", [False, True])
def test_compile_refuses_a_spec_with_an_error(make_spec, tmp_path, capsys, prior_good_compile):
    spec_dir = make_spec(MINIMAL)
    out = tmp_path / "out"
    if prior_good_compile:
        assert main(["compile", str(spec_dir), "-o", str(out)]) == 0
        (out / "keep.txt").write_text("keep", encoding="utf-8")
    story_file = spec_dir / "stories/STORY_A.yaml"
    story_file.write_text(
        story_file.read_text(encoding="utf-8") + req("REQ_B", "STORY_NOPE"), encoding="utf-8"
    )
    capsys.readouterr()
    assert main(["compile", str(spec_dir), "-o", str(out)]) == 1
    stdout = capsys.readouterr().out
    assert "spec/stories/STORY_A.yaml:" in stdout
    assert "error [link-target]" in stdout
    if prior_good_compile:
        assert sorted(p.name for p in out.iterdir()) == ["keep.txt"]
    else:
        assert not out.exists()


@pytest.mark.verifies("REQ_COMPILE_DESIGN_NEEDS", "REQ_COMPILE_PROJECT")
def test_compile_refuses_a_component_with_a_missing_requirement(make_spec, tmp_path, capsys):
    files = {**MINIMAL, "../docs/design/architecture.yaml": arch("ARCH_A", "[REQ_Z]")}
    spec_dir = make_spec(files)
    out = tmp_path / "out"
    assert main(["compile", str(spec_dir), "-o", str(out)]) == 1
    stdout = capsys.readouterr().out
    assert "docs/design/architecture.yaml:" in stdout
    assert "error [link-target]" in stdout
    assert not out.exists()


@pytest.mark.verifies("REQ_COMPILE_PROJECT")
def test_compile_usage_error(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["compile", "--nope"])
    assert exc.value.code == 2
    captured = capsys.readouterr()
    assert "usage:" in captured.err
    assert captured.out == ""
