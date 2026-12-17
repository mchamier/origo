"""Tests for the marker rules: marker-target and code-ahead-of-design (REQ_RULE_*)."""

import pytest
from support.specs import DESIGNED, REPO, design, git_init, marker, req, section, story

from origo import cli
from origo.findings import Finding, Location, Severity, format_text
from origo.model import IMPLEMENTS, MARKER_FIELDS, MARKER_TARGETS, VERIFIES, ObjectType
from origo.validate import run_validation

RULE_IDS = {"marker-target", "code-ahead-of-design"}
DESIGN_FILE = "../docs/design/ARCH_A.yaml"


def setup(make_spec, files=None, code=None, extra=None):
    code = "# " + marker("verifies", "REQ_A") if code is None else code
    spec_dir = make_spec(files or DESIGNED)
    root = spec_dir.parent
    git_init(root)
    for name, text in {"src/x.py": code, **(extra or {})}.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return spec_dir, root


def found(spec_dir, rules=RULE_IDS):
    return [f for f in run_validation(spec_dir)[1] if f.rule in rules]


def messages(spec_dir):
    return [(f.rule, f.location.line, f.message) for f in found(spec_dir)]


@pytest.mark.verifies("REQ_RULE_MARKER_TARGETS", "REQ_DESIGN_LINKS")
def test_marker_table(make_spec):
    assert {
        IMPLEMENTS: frozenset({ObjectType.DESIGN}),
        VERIFIES: frozenset({ObjectType.STORY, ObjectType.REQ, ObjectType.ARCH, ObjectType.DESIGN}),
    } == MARKER_TARGETS
    assert MARKER_FIELDS == {IMPLEMENTS: "implemented_in", VERIFIES: "verified_in"}
    spec_dir, _ = setup(
        make_spec, code="# " + marker("verifies", "STORY_A, REQ_A, ARCH_A, DESIGN_A")
    )
    assert found(spec_dir) == []


@pytest.mark.verifies("REQ_RULE_MARKER_TARGETS", "REQ_FINDING_FORMAT")
def test_marker_naming_an_unknown_id(make_spec):
    spec_dir, root = setup(make_spec, code="# " + marker("implements", "DESIGN_NOPE"))
    [f] = found(spec_dir)
    assert f == Finding(
        "marker-target",
        Severity.ERROR,
        "implements 'DESIGN_NOPE' does not exist",
        Location(root / "src/x.py", 1),
    )
    assert format_text([f], root) == (
        "src/x.py:1: error [marker-target] implements 'DESIGN_NOPE' does not exist"
    )
    assert cli.main(["validate", str(spec_dir)]) == 1
    spec_dir, _ = setup(make_spec, code="# " + marker("verifies", "DESIGN_Z", "REQ_Z"))
    assert [f.location.line for f in found(spec_dir)] == [1, 1]
    twice = marker("verifies", "REQ_Z") + " " + marker("verifies", "REQ_Z")
    spec_dir, _ = setup(make_spec, code="# " + twice)
    assert len(found(spec_dir)) == 1


@pytest.mark.verifies("REQ_RULE_MARKER_TARGETS")
@pytest.mark.parametrize(
    "verb, target, message",
    [
        ("implements", "REQ_A", "implements must target design, not req 'REQ_A'"),
        ("implements", "ARCH_A", "implements must target design, not arch 'ARCH_A'"),
        (
            "verifies",
            "VISION_X",
            "verifies must target story, req, arch or design, not vision 'VISION_X'",
        ),
        (
            "verifies",
            "ROLE_USER",
            "verifies must target story, req, arch or design, not role 'ROLE_USER'",
        ),
    ],
)
def test_marker_naming_a_wrong_type(make_spec, verb, target, message):
    spec_dir, root = setup(make_spec, code=f"\n\n\n# {marker(verb, target)}")
    [f] = found(spec_dir)
    assert (f.rule, f.message, f.location) == (
        "marker-target",
        message,
        Location(root / "src/x.py", 4),
    )
    assert format_text([f], root).startswith("src/x.py:4: error [marker-target] ")


@pytest.mark.verifies("REQ_RULE_MARKER_TARGETS", "REQ_MARKER_PYTEST")
@pytest.mark.parametrize("arg", ["req_a", "REQ_Z"])
def test_pytest_argument_that_breaks_the_id_format(make_spec, arg):
    code = f'import pytest\n\n@pytest.mark.verifies("{arg}")\ndef test_x():\n    pass\n'
    spec_dir, root = setup(make_spec, code="", extra={"tests/test_x.py": code})
    [f] = found(spec_dir)
    assert f.message == f"verifies '{arg}' does not exist"
    assert f.location == Location(root / "tests/test_x.py", 3)


@pytest.mark.verifies(
    "REQ_RULE_MARKER_TARGETS", "REQ_RULE_CODE_AHEAD_OF_DESIGN", "REQ_LOAD_ERRORS_AS_FINDINGS"
)
def test_marker_naming_a_left_out_object(make_spec):
    files = {
        **DESIGNED,
        DESIGN_FILE: design("DESIGN_A", "ARCH_A", status="proposed_by_ai", colour="red"),
    }
    spec_dir, _ = setup(make_spec, files, code="# " + marker("implements", "DESIGN_A"))
    assert [f.rule for f in found(spec_dir, {"schema"})] == ["schema"]
    assert found(spec_dir) == []
    files = {
        **DESIGNED,
        "stories/STORY_B.yaml": story("STORY_B") + req("REQ_B", "STORY_B", colour="red"),
    }
    spec_dir, _ = setup(make_spec, files, code="# " + marker("implements", "REQ_B"))
    assert [f.object_id for f in found(spec_dir, {"schema"})] == ["REQ_B"]
    assert found(spec_dir) == []


@pytest.mark.verifies("REQ_RULE_MARKER_TARGETS")
@pytest.mark.parametrize(
    "name, data",
    [
        ("stories/STORY_B.yaml", "- id: [\n"),
        ("stories/STORY_B.yaml", b"\xff"),
        ("vision.md", None),
    ],
)
def test_missing_ids_while_a_spec_file_does_not_parse(make_spec, name, data):
    code = "# " + marker("verifies", "REQ_Z") + "\n# " + marker("implements", "STORY_A")
    wrong = "implements must target design, not story 'STORY_A'"
    files = dict(DESIGNED)
    if name == "vision.md":
        files[name] = DESIGNED[name] + "\n" + section("VISION_Y").replace("id: VISION_Y", "id: [")
    elif isinstance(data, str):
        files[name] = data
    spec_dir, _ = setup(make_spec, files, code=code)
    if isinstance(data, bytes):
        (spec_dir / name).write_bytes(data)
    assert [m for _, _, m in messages(spec_dir)] == [wrong]
    assert len(found(spec_dir, {"yaml-syntax", "encoding"})) == 1
    spec_dir, _ = setup(make_spec, code=code)
    assert [m for _, _, m in messages(spec_dir)] == ["verifies 'REQ_Z' does not exist", wrong]


@pytest.mark.verifies("REQ_RULE_MARKER_TARGETS")
def test_marker_error_blocks_no_query(make_spec, capsys):
    spec_dir, _ = setup(make_spec, code="# " + marker("implements", "REQ_A"))
    assert cli.main(["show", "REQ_A", str(spec_dir)]) == 0
    captured = capsys.readouterr()
    assert "id: REQ_A" in captured.out
    assert captured.err == "1 error(s) elsewhere; run origo validate\n"


@pytest.mark.verifies("REQ_RULE_MARKER_TARGETS")
def test_compile_refuses_on_a_marker_error(make_spec, tmp_path, capsys):
    spec_dir, _ = setup(make_spec, code="# " + marker("implements", "DESIGN_NOPE"))
    out = tmp_path / "out"
    assert cli.main(["compile", str(spec_dir), "-o", str(out)]) == 1
    assert "src/x.py:1: error [marker-target] " in capsys.readouterr().out
    assert not out.exists()


@pytest.mark.verifies("REQ_RULE_CODE_AHEAD_OF_DESIGN", "REQ_FINDING_FORMAT")
def test_code_ahead_of_its_design(make_spec, capsys):
    def files(**fields):
        return {**DESIGNED, DESIGN_FILE: design("DESIGN_A", "ARCH_A", **fields)}

    implements = marker("implements", "DESIGN_A")
    spec_dir, root = setup(make_spec, files(status="proposed_by_ai"), code="\n# " + implements)
    [f] = found(spec_dir)
    assert (f.rule, f.severity, f.location) == (
        "code-ahead-of-design",
        Severity.WARNING,
        Location(root / "src/x.py", 2),
    )
    assert f.message == "implements 'DESIGN_A', which is proposed_by_ai, not approved"
    assert cli.main(["validate", str(spec_dir)]) == 0
    assert "0 error(s), 1 warning(s)" in capsys.readouterr().out
    for fields in ({"status": "draft", "source": "x"}, {"status": "suspect"}):
        spec_dir, _ = setup(make_spec, files(**fields), code="# " + implements)
        assert len(found(spec_dir)) == 1
    spec_dir, _ = setup(make_spec, files(), code="# " + implements)
    assert found(spec_dir) == []
    spec_dir, _ = setup(
        make_spec, files(status="proposed_by_ai"), code="# " + marker("verifies", "DESIGN_A")
    )
    assert found(spec_dir) == []
    spec_dir, _ = setup(
        make_spec,
        files(status="proposed_by_ai"),
        code="# " + implements,
        extra={"src/y.py": "# " + implements},
    )
    assert len(found(spec_dir)) == 2
    twice = "# " + implements + " " + implements
    spec_dir, _ = setup(make_spec, files(status="proposed_by_ai"), code=twice)
    assert len(found(spec_dir)) == 1


def test_own_repository_has_no_marker_finding():
    _, findings = run_validation(REPO / "spec")
    assert [f for f in findings if f.rule in RULE_IDS | {"marker-scan"}] == []
