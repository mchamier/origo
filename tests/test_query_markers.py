"""Tests for the computed keys of show and context and the location lines of tree (Task 6).

Marker text comes from `support.specs.marker`, never from a literal: origo scans its own repository.
"""

import shutil

import pytest
from ruamel.yaml import YAML
from support.specs import (
    ARCH_FILE,
    DESIGNED,
    arch,
    design,
    git_init,
    marker,
    req,
    story,
    write_marked,
)

from origo.cli import main
from origo.validate import run_validation

DESIGN_FILE = "../docs/design/ARCH_A.yaml"


def _run(capsys, spec_dir, *argv):
    status = main([*argv, str(spec_dir)])
    out, err = capsys.readouterr()
    return status, out, err


def _show(capsys, spec_dir, oid):
    status, out, _ = _run(capsys, spec_dir, "show", oid)
    assert status == 0
    return YAML(typ="safe").load(out), out


def _tree(capsys, spec_dir, oid):
    status, out, _ = _run(capsys, spec_dir, "tree", oid)
    assert status == 0
    return out.splitlines()


def _write(spec_dir, name, lines):
    path = spec_dir.parent / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")


def _comment(verb, *ids):
    return "# " + marker(verb, *ids)


@pytest.mark.verifies("REQ_QUERY_SHOW", "REQ_QUERY_CONTEXT")
def test_story_mark_code_acceptance(make_spec, capsys):
    spec_dir = write_marked(make_spec, more=False)
    assert run_validation(spec_dir)[1] == []
    design_a, _ = _show(capsys, spec_dir, "DESIGN_A")
    req_a, _ = _show(capsys, spec_dir, "REQ_A")
    assert list(design_a)[-1] == "implemented_in" and design_a["implemented_in"] == ["src/a.py:3"]
    assert list(req_a)[-1] == "verified_in" and req_a["verified_in"] == ["tests/test_a.py:5"]
    _, out, _ = _run(capsys, spec_dir, "context", "STORY_A")
    items = {item["id"]: item for item in YAML(typ="safe").load(out)}
    assert items["DESIGN_A"] == design_a and items["REQ_A"] == req_a
    assert _tree(capsys, spec_dir, "REQ_A") == [
        "VISION_X (vision, proposed_by_ai) VISION_X",
        "STORY_A (story, approved) A",
        "  REQ_A (req, proposed_by_ai) A *",
        "    tests/test_a.py:5 (verifies)",
        "    ARCH_A (arch, approved) T",
        "      DESIGN_A (design, approved) T",
        "        src/a.py:3 (implements)",
    ]
    shutil.rmtree(spec_dir.parent / ".git")
    assert run_validation(spec_dir)[1] == []
    assert "implemented_in" not in _show(capsys, spec_dir, "DESIGN_A")[0]


@pytest.mark.verifies("REQ_QUERY_CODE_LOCATIONS", "REQ_QUERY_SHOW")
def test_show_prints_marker_keys(make_spec, capsys):
    spec_dir = write_marked(make_spec)
    design_a, text = _show(capsys, spec_dir, "DESIGN_A")
    assert list(design_a)[-2:] == ["implemented_in", "verified_in"]
    assert design_a["implemented_in"] == ["src/a.py:3"]
    assert design_a["verified_in"] == ["tests/test_a.py:9"]
    for oid, where in (("REQ_A", "tests/test_a.py:5"), ("ARCH_A", "tests/test_b.py:2")):
        data, _ = _show(capsys, spec_dir, oid)
        assert list(data)[-1] == "verified_in" and data["verified_in"] == [where]
        assert "implemented_in" not in data
    for oid in ("STORY_A", "VISION_X"):
        data, _ = _show(capsys, spec_dir, oid)
        assert not {"implemented_in", "verified_in"} & data.keys()
    assert _show(capsys, spec_dir, "DESIGN_A")[1] == text


@pytest.mark.verifies("REQ_QUERY_CODE_LOCATIONS")
def test_locations_sort_lines_as_numbers(make_spec, capsys):
    spec_dir = write_marked(make_spec)
    implements = _comment("implements", "DESIGN_A")
    _write(spec_dir, "src/z.py", ["", implements] + [""] * 7 + [implements])
    _write(spec_dir, "src/a b.py", [implements])
    data, _ = _show(capsys, spec_dir, "DESIGN_A")
    assert data["implemented_in"] == ["src/a b.py:1", "src/a.py:3", "src/z.py:2", "src/z.py:10"]


@pytest.mark.verifies("REQ_QUERY_CODE_LOCATIONS")
def test_marker_keys_only_on_accepted_types(make_spec, capsys):
    spec_dir = write_marked(make_spec)
    _write(
        spec_dir,
        "src/w.py",
        [_comment("implements", "REQ_A"), _comment("verifies", "VISION_X")],
    )
    status, out, err = _run(capsys, spec_dir, "show", "REQ_A")
    assert status == 0 and "2 error(s) elsewhere; run origo validate" in err
    assert "implemented_in" not in YAML(typ="safe").load(out)
    assert "verified_in" not in _show(capsys, spec_dir, "VISION_X")[0]
    assert not any("src/w.py" in line for line in _tree(capsys, spec_dir, "REQ_A"))


@pytest.mark.verifies("REQ_QUERY_TREE_MARKERS", "REQ_QUERY_TREE")
def test_tree_prints_marker_lines(make_spec, capsys):
    files = {
        "vision.md": "## Outcome X\n\n<!-- origo\nid: VISION_X\nkind: outcome\n"
        "status: proposed_by_ai\n-->\n",
        "stories/STORY_A.yaml": story("STORY_A", title="Story A", status="proposed_by_ai")
        + req("REQ_A", "STORY_A", title="Req A", status="proposed_by_ai")
        + "- id: TEST_A\n  type: test\n  title: Test A\n  verifies: [REQ_A]\n"
        "  status: proposed_by_ai\n",
        ARCH_FILE: arch("ARCH_A", "[REQ_A]", title="Comp A", status="proposed_by_ai"),
        DESIGN_FILE: design("DESIGN_A", "ARCH_A", title="Unit A"),
    }
    spec_dir = make_spec(files)
    git_init(spec_dir.parent)
    _write(spec_dir, "src/a.py", ["", "", _comment("implements", "DESIGN_A")])
    test_lines = [""] * 8 + [_comment("verifies", "DESIGN_A")]
    test_lines[4] = _comment("verifies", "REQ_A")
    _write(spec_dir, "tests/test_a.py", test_lines)
    assert _tree(capsys, spec_dir, "DESIGN_A") == [
        "VISION_X (vision, proposed_by_ai) Outcome X",
        "STORY_A (story, proposed_by_ai) Story A",
        "  REQ_A (req, proposed_by_ai) Req A",
        "    TEST_A (test, proposed_by_ai) Test A",
        "    tests/test_a.py:5 (verifies)",
        "    ARCH_A (arch, proposed_by_ai) Comp A",
        "      DESIGN_A (design, approved) Unit A *",
        "        src/a.py:3 (implements)",
        "        tests/test_a.py:9 (verifies)",
    ]


@pytest.mark.verifies("REQ_QUERY_TREE_MARKERS")
def test_tree_places_locations(make_spec, capsys):
    spec_dir = write_marked(make_spec)
    story_file = spec_dir / "stories/STORY_A.yaml"
    story_file.write_text(story_file.read_text() + req("REQ_B", "STORY_A"), encoding="utf-8")
    arch_file = spec_dir.parent / "docs/design/architecture.yaml"
    arch_file.write_text(arch("ARCH_A", "[REQ_A, REQ_B]"), encoding="utf-8")
    _write(spec_dir, "src/s.py", [_comment("verifies", "STORY_A")])
    lines = _tree(capsys, spec_dir, "STORY_A")
    sample = ("tests/test_a.py:5 (verifies)", "tests/test_b.py:2 (verifies)")
    design_lines = ("src/a.py:3 (implements)", "tests/test_a.py:9 (verifies)")
    assert len(lines) == 16
    assert lines[1] == "STORY_A (story, approved) A *"
    assert lines[2] == "  src/s.py:1 (verifies)"
    for number, line in enumerate(lines):
        if line.lstrip().startswith("REQ_A "):
            assert lines[number + 1] == "    " + sample[0]
        if line.lstrip().startswith("ARCH_A "):
            assert lines[number + 1] == "      " + sample[1]
        if line.lstrip().startswith("DESIGN_A "):
            assert lines[number + 1 : number + 3] == ["        " + t for t in design_lines]


@pytest.mark.verifies("REQ_QUERY_TREE_MARKERS")
def test_lone_object_keeps_its_locations(make_spec, capsys):
    spec_dir = write_marked(make_spec)
    story_file = spec_dir / "stories/STORY_A.yaml"
    story_file.write_text(story_file.read_text() + req("REQ_Z", "STORY_NOPE"), encoding="utf-8")
    arch_file = spec_dir.parent / "docs/design/architecture.yaml"
    arch_file.write_text(arch_file.read_text() + arch("ARCH_Z", "[REQ_Z]"), encoding="utf-8")
    _write(spec_dir, "src/z.py", [_comment("verifies", "ARCH_Z")])
    assert _tree(capsys, spec_dir, "ARCH_Z") == [
        "ARCH_Z (arch, approved) T *",
        "  src/z.py:1 (verifies)",
    ]


@pytest.mark.verifies("REQ_QUERY_TREE_MARKERS")
def test_no_location_lines_outside_story_trees(make_spec, capsys):
    spec_dir = write_marked(make_spec)
    question = "- id: OQ_A\n  type: open_question\n  title: Q\n  status: open\n  affects: [REQ_A]\n"
    (spec_dir / "questions.yaml").write_text(question, encoding="utf-8")
    for oid in ("VISION_X", "OQ_A"):
        lines = _tree(capsys, spec_dir, oid)
        assert not any(line.endswith(("(implements)", "(verifies)")) for line in lines)


@pytest.mark.verifies("REQ_QUERY_CONTEXT")
def test_context_items_carry_marker_keys(make_spec, capsys):
    spec_dir = write_marked(make_spec)
    _, out, _ = _run(capsys, spec_dir, "context", "STORY_A")
    items = {item["id"]: item for item in YAML(typ="safe").load(out)}
    assert list(items["DESIGN_A"])[-2:] == ["implemented_in", "verified_in"]
    assert list(items["REQ_A"])[-1] == "verified_in"
    assert list(items["ARCH_A"])[-1] == "verified_in"
    for oid in ("VISION_X", "STORY_A"):
        assert not {"implemented_in", "verified_in"} & items[oid].keys()
    assert _run(capsys, spec_dir, "context", "STORY_A")[1] == out


@pytest.mark.verifies("REQ_QUERY_CONTEXT")
def test_context_marker_keys_only_where_code_points(make_spec, capsys):
    spec_dir = make_spec(DESIGNED)
    git_init(spec_dir.parent)
    _write(spec_dir, "src/a.py", ["", "", _comment("implements", "DESIGN_A")])
    _write(spec_dir, "tests/test_a.py", ["", _comment("verifies", "REQ_A")])
    _, out, _ = _run(capsys, spec_dir, "context", "STORY_A")
    items = {item["id"]: item for item in YAML(typ="safe").load(out)}
    assert list(items["DESIGN_A"])[-1] == "implemented_in"
    assert items["DESIGN_A"]["implemented_in"] == ["src/a.py:3"]
    assert list(items["REQ_A"])[-1] == "verified_in"
    assert items["REQ_A"]["verified_in"] == ["tests/test_a.py:2"]
    keys = {oid: set(item) & {"implemented_in", "verified_in"} for oid, item in items.items()}
    assert {oid: found for oid, found in keys.items() if found} == {
        "DESIGN_A": {"implemented_in"},
        "REQ_A": {"verified_in"},
    }
