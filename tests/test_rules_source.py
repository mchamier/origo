"""Tests for the source-structure rules: location-path, location-overlap, uses-self and
code-outside-component (REQ_RULE_LOCATION_PATHS and its three siblings)."""

import json

import pytest
from support.browse import write_browse
from support.specs import ARCH_FILE, DESIGNED, arch, design, git_init, marker

from origo import cli
from origo.findings import Severity
from origo.rules.source import (
    component_of,
    contains,
    location_paths,
    normalised,
    path_problem,
)
from origo.store import load_spec
from origo.validate import run_validation

RULE_IDS = {"location-path", "location-overlap", "uses-self", "code-outside-component"}
DESIGN_B_FILE = "../docs/design/ARCH_B.yaml"


def locs(*values):
    """A flow list of texts, every item quoted."""
    return json.dumps(list(values))


def comp(cid, *values, **changes):
    if values:
        changes["location"] = locs(*values)
    return arch(cid, "[REQ_A]", **changes)


def project(make_spec, *items, **more):
    return make_spec({**DESIGNED, ARCH_FILE: "".join(items), **more})


def found(spec_dir, rules=RULE_IDS):
    return [f for f in run_validation(spec_dir)[1] if f.rule in rules]


def implements(*lines):
    """A code file: the given lines, a marker where the line is `DESIGN_…`."""
    return "".join(
        ("# " + marker("implements", *line.split(", ")) if line.startswith("DESIGN_") else line)
        + "\n"
        for line in lines
    )


def code_in(root, files):
    git_init(root)
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")


def outside(make_spec, items, files, **more):
    spec_dir = project(make_spec, *items, **more)
    code_in(spec_dir.parent, files)
    return spec_dir, found(spec_dir, {"code-outside-component"})


A_AND_B = (comp("ARCH_A", "src/a"), comp("ARCH_B", "src/b.py"))


@pytest.mark.verifies("REQ_RULE_LOCATION_PATHS", "REQ_RULE_LOCATION_OVERLAP")
def test_normalised_and_contains():
    for value, expected in {
        "./src/": "src",
        "src//": "src",
        "src//.": "src",
        "src": "src",
        "src//x": "src/x",
        ".": ".",
        "./": ".",
    }.items():
        assert normalised(value) == expected
    assert contains("src/origo", "src/origo/x.py")
    assert not contains("src/origo", "src/origo_x.py")
    assert contains(".", "a/b.py")
    assert contains("src/b.py", "src/b.py")
    assert not contains("src/b.py", "src/b.pyc")


@pytest.mark.verifies("REQ_RULE_LOCATION_PATHS", "REQ_FINDING_FORMAT")
def test_location_paths(make_spec, capsys):
    spec_dir = project(make_spec, comp("ARCH_A", "src/a", "/etc", "../x", "src/*.py"))
    errors = found(spec_dir)
    assert [(f.rule, f.object_id) for f in errors] == [("location-path", "ARCH_A")] * 3
    assert all(f.severity is Severity.ERROR for f in errors)
    for text in ["/etc", "../x", "src/*.py"]:  # findings are sorted by message
        assert sum(f"'{text}'" in f.message for f in errors) == 1
    assert cli.main(["validate", str(spec_dir)]) == 1
    first = capsys.readouterr().out.splitlines()[0]
    assert first.startswith("docs/design/architecture.yaml:1: error [location-path] ARCH_A: ")


@pytest.mark.verifies("REQ_RULE_LOCATION_PATHS")
@pytest.mark.parametrize(
    "value, fragment",
    [
        ("src/../src/a", "has a '..' segment"),
        (" ", "is empty"),
        ("", "is empty"),
        ("src\\a", "backslash"),
        ("src/a.py::run", "holds '::'; location names no symbol"),
        ("src/a?.py", "holds the glob character '?'"),
        ("src/*.py", "holds the glob character '*'"),
        ("/etc", "is absolute; write it relative to the project root"),
        ("src\0x", "holds a NUL byte"),
    ],
)
def test_one_error_per_bad_value(make_spec, value, fragment):
    spec_dir = project(make_spec, comp("ARCH_A", value))
    [f] = found(spec_dir)
    assert f.rule == "location-path" and f.object_id == "ARCH_A"
    assert fragment in f.message
    assert f.message.startswith("location value '")
    assert "\0" not in f.message


@pytest.mark.verifies("REQ_RULE_LOCATION_PATHS")
def test_symbolic_links_that_leave_the_root_or_loop(make_spec, tmp_path):
    spec_dir = project(make_spec, comp("ARCH_A", "src/out", "src/out/x.py", "src/l1"))
    src = spec_dir.parent / "src"
    src.mkdir()
    (src / "out").symlink_to(tmp_path, target_is_directory=True)
    (src / "l1").symlink_to(src / "l2")
    (src / "l2").symlink_to(src / "l1")
    errors = found(spec_dir)
    assert sorted(f.message for f in errors) == [
        "location value 'src/l1' runs into a loop of symbolic links",
        "location value 'src/out' leads outside the project root",
        "location value 'src/out/x.py' leads outside the project root",
    ]


@pytest.mark.verifies("REQ_ARCH_OBJECTS")
def test_a_component_with_location_and_uses_validates(make_spec):
    spec_dir = project(make_spec, comp("ARCH_A", "src/a", uses="[ARCH_B]"), comp("ARCH_B"))
    assert run_validation(spec_dir)[1] == []


@pytest.mark.verifies("REQ_RULE_LOCATION_PATHS")
def test_a_value_the_file_system_cannot_encode_gives_no_finding(make_spec, tmp_path):
    assert path_problem(tmp_path, "src/\ud800x") is None
    spec_dir = project(make_spec, comp("ARCH_A", location='["src/\\uD800x"]'))
    assert found(spec_dir) == []


@pytest.mark.verifies("REQ_RULE_LOCATION_PATHS", "REQ_ARCH_LOCATION")
@pytest.mark.parametrize(
    "values",
    [
        [".", "./src", "src/", "src//x", "src/a.py", "src/a.py"],
        ["app/[id]/page.tsx"],
        ["src/later"],
        ["spec/stories", "docs/design/ARCH_A.yaml"],
    ],
)
def test_location_without_finding(make_spec, values):
    assert found(project(make_spec, comp("ARCH_A", *values))) == []


@pytest.mark.verifies("REQ_RULE_LOCATION_PATHS")
def test_a_link_inside_the_root_gives_no_finding(make_spec):
    spec_dir = project(make_spec, comp("ARCH_A", "src/link"))
    src = spec_dir.parent / "src"
    (src / "a").mkdir(parents=True)
    (src / "link").symlink_to(src / "a", target_is_directory=True)
    assert found(spec_dir) == []


@pytest.mark.verifies("REQ_RULE_LOCATION_OVERLAP", "REQ_RULE_LOCATION_PATHS")
def test_location_overlap(make_spec):
    def errors(*items):
        return [
            (f.object_id, f.message)
            for f in found(project(make_spec, *items), {"location-overlap"})
        ]

    a, b, c = "ARCH_A", "ARCH_B", "ARCH_C"
    assert errors(comp(a, "src/a"), comp(b, "./src/a/"), comp(c, "src/a")) == [
        (b, "location path 'src/a' is also in the location of ARCH_A"),
        (c, "location path 'src/a' is also in the location of ARCH_A"),
    ]
    assert errors(comp(a, "src/origo"), comp(b, "src/origo/rules/")) == []
    assert errors(comp(a, "./src/", "src//x"), comp(b, "src", "src/x")) == [
        (b, "location path 'src' is also in the location of ARCH_A"),
        (b, "location path 'src/x' is also in the location of ARCH_A"),
    ]
    assert errors(comp(a, "."), comp(b, "a")) == []
    assert errors(comp(a, "src/a", "src/a/"), comp(b, "src/a")) == [
        (b, "location path 'src/a' is also in the location of ARCH_A")
    ]
    assert [m for _, m in errors(comp(a, "src/a", "src/b"), comp(b, "src/b", "src/a"))] == [
        "location path 'src/a' is also in the location of ARCH_A",
        "location path 'src/b' is also in the location of ARCH_A",
    ]  # findings are sorted by message


@pytest.mark.verifies("REQ_RULE_LOCATION_OVERLAP")
def test_a_link_and_its_target_do_not_overlap(make_spec):
    spec_dir = project(make_spec, comp("ARCH_A", "src/link"), comp("ARCH_B", "src/a"))
    src = spec_dir.parent / "src"
    (src / "a").mkdir(parents=True)
    (src / "link").symlink_to(src / "a", target_is_directory=True)
    assert found(spec_dir) == []


@pytest.mark.verifies("REQ_RULE_LOCATION_OVERLAP")
def test_a_left_out_component_is_not_compared(make_spec):
    spec_dir = project(make_spec, comp("ARCH_A", "src/a", colour="red"), comp("ARCH_B", "src/a"))
    rules = [f.rule for f in run_validation(spec_dir)[1]]
    assert rules == ["schema"]


@pytest.mark.verifies("REQ_RULE_USES_SELF")
def test_uses_itself(make_spec):
    def names(**uses):
        found_ = found(project(make_spec, comp("ARCH_A", **uses), comp("ARCH_B")))
        return [(f.rule, f.object_id, f.message) for f in found_]

    message = ("uses-self", "ARCH_A", "ARCH_A names itself in uses")
    assert names(uses="[ARCH_B, ARCH_A]") == [message]
    assert names(uses="ARCH_A") == [message]
    assert names(uses="[ARCH_A, ARCH_A]") == [message]
    spec_dir = project(make_spec, comp("ARCH_A", uses="[ARCH_B, ARCH_A]"), comp("ARCH_B"))
    assert cli.main(["validate", str(spec_dir)]) == 1
    both = (comp("ARCH_A", uses="[ARCH_B]"), comp("ARCH_B", uses="[ARCH_A]"))
    assert found(project(make_spec, *both)) == []
    spec_dir = project(make_spec, comp("ARCH_A", uses="[REQ_A]"))
    [f] = [f for f in run_validation(spec_dir)[1] if f.rule == "link-target"]
    assert f.message == "uses must target arch"
    assert found(spec_dir) == []


@pytest.mark.verifies("REQ_RULE_CODE_OUTSIDE_COMPONENT")
def test_component_of(make_spec):
    def owner(items, path):
        spec_dir = project(make_spec, *items)
        spec, _ = load_spec(spec_dir)
        return component_of(spec, path)

    a, b, zero = comp("ARCH_A", "src"), comp("ARCH_B", "src/rules"), comp("ARCH_0", ".")
    assert owner([a, b], "src/rules/x.py") == "ARCH_B"
    assert owner([a, b], "src/x.py") == "ARCH_A"
    assert owner([a, b], "tests/t.py") is None
    assert owner([a, b, zero], "tests/t.py") == "ARCH_0"
    assert owner([a, b, zero], "src/x.py") == "ARCH_A"
    assert owner([zero, comp("ARCH_B", "a")], "a/x.py") == "ARCH_B"
    assert owner([comp("ARCH_B", "src/a"), comp("ARCH_A", "src/a")], "src/a/x.py") == "ARCH_A"
    assert owner([comp("ARCH_A", "src/origo")], "src/origo_x.py") is None


@pytest.mark.verifies("REQ_RULE_CODE_OUTSIDE_COMPONENT", "REQ_FINDING_FORMAT")
def test_code_outside_its_component(make_spec, capsys):
    files = {"src/a/x.py": implements("DESIGN_A")}
    spec_dir, warned = outside(make_spec, A_AND_B, files)
    assert run_validation(spec_dir)[1] == [] and warned == []
    files["src/b.py"] = implements("", "DESIGN_A")
    code_in(spec_dir.parent, files)
    [f] = found(spec_dir)
    assert (f.rule, f.severity, f.object_id) == ("code-outside-component", Severity.WARNING, None)
    assert f.location.path == spec_dir.parent / "src/b.py" and f.location.line == 2
    for word in ("DESIGN_A", "ARCH_A", "src/a", "ARCH_B"):
        assert word in f.message
    assert f.message == (
        "implements 'DESIGN_A', a unit of ARCH_A, in a file outside ARCH_A's location: src/a; "
        "the file belongs to ARCH_B"
    )
    assert cli.main(["validate", str(spec_dir)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("src/b.py:2: warning [code-outside-component] ")
    assert lines[-1] == "0 error(s), 1 warning(s)"


@pytest.mark.verifies("REQ_RULE_CODE_OUTSIDE_COMPONENT")
def test_the_most_specific_component_judges_a_nested_file(make_spec):
    items = (comp("ARCH_A", "src/origo"), comp("ARCH_B", "src/origo/rules"))
    files = {"src/origo/rules/x.py": implements("DESIGN_A", "DESIGN_B")}
    _, warned = outside(make_spec, items, files, **{DESIGN_B_FILE: design("DESIGN_B", "ARCH_B")})
    assert [(f.location.path.name, f.location.line) for f in warned] == [("x.py", 1)]


@pytest.mark.verifies("REQ_RULE_CODE_OUTSIDE_COMPONENT")
@pytest.mark.parametrize(
    "items, name, unit, owner",
    [
        ((comp("ARCH_A", "src/a"),), "src/c.py", "DESIGN_A", None),
        ((comp("ARCH_A", "src/origo"),), "src/origo_x.py", "DESIGN_A", None),
        ((comp("ARCH_A", "."), comp("ARCH_B", "a")), "a/x.py", "DESIGN_A", "ARCH_B"),
        ((comp("ARCH_A", "src/a"), comp("ARCH_B", "src/a")), "src/a/x.py", "DESIGN_B", "ARCH_A"),
    ],
)
def test_a_marker_in_a_file_the_component_does_not_own(make_spec, items, name, unit, owner):
    more = {DESIGN_B_FILE: design("DESIGN_B", "ARCH_B")}
    _, warned = outside(make_spec, items, {name: implements(unit)}, **more)
    [f] = warned
    assert f"implements '{unit}'" in f.message
    assert (f"belongs to {owner}" in f.message) if owner else ("belongs" not in f.message)


@pytest.mark.verifies("REQ_RULE_CODE_OUTSIDE_COMPONENT")
def test_a_unit_of_the_nested_component_is_at_home(make_spec):
    items = (comp("ARCH_A", "."), comp("ARCH_B", "a"))
    unit_b = {DESIGN_B_FILE: design("DESIGN_B", "ARCH_B")}
    _, warned = outside(make_spec, items, {"a/x.py": implements("DESIGN_B")}, **unit_b)
    assert warned == []


@pytest.mark.verifies("REQ_RULE_CODE_OUTSIDE_COMPONENT")
def test_a_symbolic_link_location_contains_no_marked_file(make_spec):
    spec_dir = project(make_spec, comp("ARCH_A", "src/link"))
    root = spec_dir.parent
    (root / "src/a").mkdir(parents=True)
    (root / "src/link").symlink_to(root / "src/a", target_is_directory=True)
    code_in(root, {"src/a/x.py": implements("DESIGN_A")})
    assert len(found(spec_dir)) == 1


@pytest.mark.verifies("REQ_RULE_CODE_OUTSIDE_COMPONENT")
def test_a_left_out_component_owns_no_file(make_spec):
    items = (comp("ARCH_A", "src/a"), comp("ARCH_B", "src/b.py", colour="red"))
    spec_dir, warned = outside(make_spec, items, {"src/b.py": implements("DESIGN_A")})
    [f] = warned
    assert "belongs" not in f.message
    assert [g.rule for g in run_validation(spec_dir)[1]] == ["schema", "code-outside-component"]


@pytest.mark.verifies("REQ_RULE_CODE_OUTSIDE_COMPONENT")
def test_the_same_marker_counts_once_per_line_and_per_file(make_spec):
    text = implements("DESIGN_A, DESIGN_A")
    _, warned = outside(make_spec, A_AND_B, {"src/b.py": text})
    assert len(warned) == 1
    _, warned = outside(make_spec, A_AND_B, {"src/b.py": text, "src/c.py": text})
    assert len(warned) == 2


@pytest.mark.verifies("REQ_RULE_CODE_OUTSIDE_COMPONENT", "REQ_RULE_CODE_AHEAD_OF_DESIGN")
def test_a_unit_not_approved_gives_both_warnings(make_spec):
    unit = {"../docs/design/ARCH_A.yaml": design("DESIGN_A", "ARCH_A", status="proposed_by_ai")}
    spec_dir, _ = outside(make_spec, A_AND_B, {"src/b.py": implements("DESIGN_A")}, **unit)
    both = found(spec_dir, {"code-ahead-of-design", "code-outside-component"})
    assert sorted(f.rule for f in both) == ["code-ahead-of-design", "code-outside-component"]
    assert {f.location.line for f in both} == {1}


@pytest.mark.verifies("REQ_RULE_CODE_OUTSIDE_COMPONENT")
@pytest.mark.parametrize(
    "items, more, text, others",
    [
        ((comp("ARCH_A"),), {}, "DESIGN_A", []),
        ((comp("ARCH_A", "/etc"),), {}, "DESIGN_A", [("location-path", "ARCH_A")]),
        (
            A_AND_B,
            {"../docs/design/ARCH_A.yaml": design("DESIGN_A", "ARCH_A", colour="red")},
            "DESIGN_A",
            [("schema", "DESIGN_A")],
        ),
        (
            A_AND_B,
            {"../docs/design/ARCH_A.yaml": design("DESIGN_A", "ARCH_NOPE")},
            "DESIGN_A",
            [("link-target", "DESIGN_A")],
        ),
        (
            A_AND_B,
            {"../docs/design/ARCH_A.yaml": design("DESIGN_A", "REQ_A")},
            "DESIGN_A",
            [("link-target", "DESIGN_A")],
        ),
        (
            (comp("ARCH_A", "src/a"), comp("ARCH_B", "src/b.py", colour="red")),
            {"../docs/design/ARCH_A.yaml": design("DESIGN_A", "ARCH_B")},
            "DESIGN_A",
            [("file-placement", "DESIGN_A"), ("schema", "ARCH_B")],
        ),
    ],
)
def test_code_outside_is_not_judged(make_spec, items, more, text, others):
    spec_dir, warned = outside(make_spec, items, {"src/b.py": implements(text)}, **more)
    assert warned == []
    assert sorted((f.rule, f.object_id) for f in run_validation(spec_dir)[1]) == others


@pytest.mark.verifies("REQ_RULE_CODE_OUTSIDE_COMPONENT")
def test_verifies_markers_and_a_missing_git_repository_are_not_judged(make_spec):
    text = "# " + marker("verifies", "DESIGN_A") + "\n"
    _, warned = outside(make_spec, A_AND_B, {"src/b.py": text})
    assert warned == []
    spec_dir = project(make_spec, *A_AND_B)
    (spec_dir.parent / "src").mkdir()
    (spec_dir.parent / "src/b.py").write_text(implements("DESIGN_A"), encoding="utf-8")
    assert found(spec_dir) == []


@pytest.mark.verifies(
    "REQ_RULE_CODE_OUTSIDE_COMPONENT",
    "REQ_RULE_LOCATION_PATHS",
    "REQ_RULE_LOCATION_OVERLAP",
    "REQ_RULE_USES_SELF",
)
def test_browse_fixture_is_clean(tmp_path):
    spec_dir = write_browse(tmp_path)
    assert found(spec_dir) == []


@pytest.mark.verifies("REQ_RULE_LOCATION_PATHS")
def test_location_paths_of_a_component(make_spec):
    spec_dir = project(make_spec, comp("ARCH_A", "./src/", "src//", "/etc", "src/x", " "))
    spec, _ = load_spec(spec_dir)
    [loaded] = [o for o in spec.objects if o.obj.id == "ARCH_A"]
    assert location_paths(spec.root, loaded.obj) == ["src", "src/x"]
