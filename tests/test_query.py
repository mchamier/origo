import pytest
from ruamel.yaml import YAML
from support.specs import (
    ARCH_FILE,
    MINIMAL,
    arch,
    design,
    git_init,
    marker,
    req,
    section,
    story,
)
from support.specs import DESIGNED as SPECS_DESIGNED

from origo.cli import main
from origo.findings import Severity
from origo.model import Design, Req
from origo.validate import run_validation


def _item(oid, type_, title, status="proposed_by_ai", **links):
    text = f"- id: {oid}\n  type: {type_}\n  title: {title}\n  status: {status}\n"
    return text + "".join(f"  {k}: {v}\n" for k, v in links.items())


def _story(**extra):
    return _item("STORY_A", "story", "Story A", vision="[VISION_X]", **extra)


STORY_FILE = (
    _story()
    + _item("REQ_A", "req", "Req A", parent="STORY_A", source="Marcin")
    + _item("REQ_B", "req", "Req B", parent="REQ_A")
    + _item("REQ_C", "req", "Req C", parent="STORY_A")
)
QUERY = {
    "vision.md": section("VISION_X").replace("## VISION_X", "## Outcome X"),
    "stories/STORY_A.yaml": STORY_FILE,
}
BROKEN_B = {"stories/STORY_B.yaml": "- id: [unclosed\n"}


def _load(text):
    return YAML(typ="safe").load(text)


def run(make_spec, capsys, files, *argv):
    status = main([*argv, str(make_spec(files))])
    out, err = capsys.readouterr()
    return status, out, err


def add(files, name, text):
    return {**files, name: files.get(name, "") + text}


@pytest.mark.verifies("REQ_QUERY_SHOW")
def test_show_object_with_source(make_spec, capsys):
    status, out, _ = run(make_spec, capsys, QUERY, "show", "REQ_A")
    data = _load(out)
    assert status == 0 and data["id"] == "REQ_A" and data["source"] == "Marcin"
    order = list(Req.model_fields)
    assert list(data) == sorted(data, key=order.index)


@pytest.mark.verifies("REQ_QUERY_SHOW")
def test_show_section(make_spec, capsys):
    block = "## X\n\n<!-- origo\nid: VISION_X\nkind: outcome\nstatus: proposed_by_ai\n-->\nText.\n"
    status, out, _ = run(make_spec, capsys, {"vision.md": block}, "show", "VISION_X")
    data = _load(out)
    assert status == 0
    assert list(data) == ["id", "type", "kind", "status", "title", "body"]
    assert (data["type"], data["title"], data["body"]) == ("vision", "X", "Text.")


@pytest.mark.verifies("REQ_QUERY_SHOW")
def test_show_scalar_link_as_list(make_spec, capsys):
    files = {
        **QUERY,
        "stories/STORY_A.yaml": STORY_FILE.replace(
            "  vision: [VISION_X]\n", "  vision: [VISION_X]\n  actor: ROLE_A\n", 1
        ),
        "roles.yaml": _item("ROLE_A", "role", "Role A"),
    }
    status, out, _ = run(make_spec, capsys, files, "show", "STORY_A")
    data = _load(out)
    assert status == 0 and data["actor"] == ["ROLE_A"] and "uses_screen" not in data


def _tree(make_spec, capsys, files, oid):
    status, out, _ = run(make_spec, capsys, files, "tree", oid)
    assert status == 0
    return out.splitlines()


def _line(oid, title, level=0, star=False, type_="req", status="proposed_by_ai"):
    return f"{'  ' * level}{oid} ({type_}, {status}) {title}" + (" *" if star else "")


_X = _line("VISION_X", "Outcome X", type_="vision")
_S = _line("STORY_A", "Story A", type_="story")


@pytest.mark.verifies("REQ_QUERY_TREE", "REQ_QUERY_LIST")
def test_tree_of_a_req(make_spec, capsys):
    assert _tree(make_spec, capsys, QUERY, "REQ_B") == [
        _X,
        _S,
        _line("REQ_A", "Req A", 1),
        _line("REQ_B", "Req B", 2, True),
        _line("REQ_C", "Req C", 1),
    ]


@pytest.mark.verifies("REQ_QUERY_TREE")
def test_tree_of_a_section(make_spec, capsys):
    assert _tree(make_spec, capsys, QUERY, "VISION_X") == [
        _line("VISION_X", "Outcome X", 0, True, "vision"),
        _line("STORY_A", "Story A", 1, type_="story"),
        _line("REQ_A", "Req A", 2),
        _line("REQ_B", "Req B", 3),
        _line("REQ_C", "Req C", 2),
    ]


@pytest.mark.verifies("REQ_QUERY_TREE")
def test_tree_test_under_each_target(make_spec, capsys):
    tests = _item("TEST_S", "test", "Test S", verifies="STORY_A") + _item(
        "TEST_M", "test", "Test M", verifies="[REQ_A, REQ_C]"
    )
    files = add(QUERY, "stories/STORY_A.yaml", tests)

    def test_line(oid, title, level, star=False):
        return _line(oid, title, level, star, "test")

    assert _tree(make_spec, capsys, files, "TEST_M") == [
        _X,
        _S,
        test_line("TEST_S", "Test S", 1),
        _line("REQ_A", "Req A", 1),
        test_line("TEST_M", "Test M", 2, True),
        _line("REQ_B", "Req B", 2),
        _line("REQ_C", "Req C", 1),
        test_line("TEST_M", "Test M", 2, True),
    ]


@pytest.mark.verifies("REQ_QUERY_TREE")
def test_tree_of_a_question(make_spec, capsys):
    question = _item("OQ_A", "open_question", "Question A", "open", affects="[REQ_A]")
    files = {**QUERY, "questions.yaml": question}
    assert _tree(make_spec, capsys, files, "OQ_A") == [
        _line("OQ_A", "Question A", 0, True, "open_question", "open"),
        _line("REQ_A", "Req A", 1),
    ]


def _ids(out):
    return [item["id"] for item in _load(out)]


@pytest.mark.verifies("REQ_QUERY_CONTEXT")
def test_context_is_stable(make_spec, capsys):
    extra = (
        _item("REQ_B", "req", "B", parent="REQ_A")
        + _item("TEST_A", "test", "A", verifies="REQ_A")
        + _item("TEST_S", "test", "S", verifies="STORY_A")
    )
    questions = (
        _item("OQ_A", "open_question", "A", "open", affects="REQ_A")
        + _item("OQ_B", "open_question", "B", "open", affects="ROLE_USER")
        + _item("OQ_C", "open_question", "C", "resolved", affects="REQ_B", resolution="done")
    )
    files = add(MINIMAL, "stories/STORY_A.yaml", extra) | {"questions.yaml": questions}
    first = run(make_spec, capsys, files, "context", "STORY_A")
    second = run(make_spec, capsys, files, "context", "STORY_A")
    assert first == second and first[0] == 0
    expected = ["VISION_X", "STORY_A", "REQ_A", "REQ_B", "TEST_A", "TEST_S", "OQ_A", "OQ_C"]
    assert _ids(first[1]) == expected


@pytest.mark.verifies("STORY_QUERY_SPEC")
def test_context_holds_the_slice(make_spec, capsys):
    files = add(MINIMAL, "stories/STORY_A.yaml", _item("REQ_B", "req", "B", parent="STORY_A"))
    status, out, _ = run(make_spec, capsys, files, "context", "STORY_A")
    assert status == 0 and _ids(out) == ["VISION_X", "STORY_A", "REQ_A", "REQ_B"]


@pytest.mark.verifies("REQ_QUERY_LIST")
def test_list_combines_filters(make_spec, capsys):
    questions = _item("OQ_A", "open_question", "A", "open", affects="REQ_A") + _item(
        "OQ_B", "open_question", "B", "resolved", affects="REQ_A", resolution="r"
    )
    files = {**MINIMAL, "questions.yaml": questions}
    argv = ["list", "--type", "open_question", "--status", "open", "--affects", "REQ_A"]
    status, out, _ = run(make_spec, capsys, files, *argv)
    assert status == 0 and out == "OQ_A (open_question, open) A\n"


@pytest.mark.verifies("REQ_QUERY_LIST")
def test_list_in_id_order(make_spec, capsys):
    story = _item("STORY_A", "story", "Story A", "done", vision="[VISION_X]")
    files = {
        "vision.md": QUERY["vision.md"],
        "stories/STORY_A.yaml": story + _item("REQ_A", "req", "Req A", parent="STORY_A"),
    }
    status, out, _ = run(make_spec, capsys, files, "list")
    assert status == 0
    assert out.splitlines() == [
        "REQ_A (req, proposed_by_ai) Req A",
        "VISION_X (vision, proposed_by_ai) Outcome X",
    ]


@pytest.mark.verifies("REQ_QUERY_LIST")
def test_list_no_match(make_spec, capsys):
    assert run(make_spec, capsys, MINIMAL, "list", "--type", "screen") == (0, "", "")


@pytest.mark.verifies("REQ_QUERY_ERRORS")
@pytest.mark.parametrize(
    ("argv", "extra"),
    [
        (["show", "REQ_Z"], {}),
        (["show", "REQ_Z"], BROKEN_B),
        (["list", "--affects", "REQ_Z"], {}),
    ],
)
def test_unknown_id(make_spec, capsys, argv, extra):
    assert run(make_spec, capsys, {**MINIMAL, **extra}, *argv) == (1, "", "unknown ID: REQ_Z\n")


_DUP = _item("REQ_A", "req", "Again", parent="STORY_A")


@pytest.mark.verifies("REQ_QUERY_ERRORS", "REQ_FINDING_FORMAT")
@pytest.mark.parametrize(
    ("files", "oid", "wanted"),
    [
        (add(MINIMAL, "stories/STORY_A.yaml", _DUP), "REQ_A", ["[duplicate-id]"]),
        (
            add(MINIMAL, "stories/STORY_A.yaml", "- id: [unclosed\n"),
            "STORY_A",
            ["spec/stories/STORY_A.yaml:", " error [yaml-syntax] "],
        ),
        ({**MINIMAL, "stories/STORY_B.yaml": ""}, "STORY_B", ["[encoding]"]),
    ],
)
def test_blocked_query(make_spec, capsys, files, oid, wanted):
    spec_dir = make_spec(files)
    if oid == "STORY_B":
        (spec_dir / "stories/STORY_B.yaml").write_bytes(b"\xff\n")
    status = main(["show", oid, str(spec_dir)])
    out, err = capsys.readouterr()
    assert (status, out) == (1, "") and "unknown ID" not in err
    assert all(part in err for part in wanted)


@pytest.mark.verifies("REQ_QUERY_ERRORS")
def test_error_elsewhere(make_spec, capsys):
    status, out, err = run(make_spec, capsys, {**QUERY, **BROKEN_B}, "show", "STORY_A")
    assert status == 0 and _load(out)["id"] == "STORY_A"
    assert err == "1 error(s) elsewhere; run origo validate\n"


@pytest.mark.verifies("REQ_QUERY_ERRORS")
def test_warning_is_silent(make_spec, capsys):
    files = {**QUERY, "notes.yaml": "notes: x\n"}
    status, out, err = run(make_spec, capsys, files, "show", "REQ_A")
    assert status == 0 and _load(out)["id"] == "REQ_A" and err == ""


@pytest.mark.verifies("REQ_QUERY_ERRORS", "REQ_QUERY_CONTEXT")
def test_context_of_a_req(make_spec, capsys):
    assert run(make_spec, capsys, QUERY, "context", "REQ_A") == (1, "", "not a story: REQ_A\n")


@pytest.mark.verifies("REQ_QUERY_ERRORS")
@pytest.mark.parametrize("option", ["--type", "--status"])
def test_list_usage_errors(make_spec, capsys, option):
    with pytest.raises(SystemExit) as exc:
        main(["list", option, "nonsense", str(make_spec(MINIMAL))])
    assert exc.value.code == 2 and "usage:" in capsys.readouterr().err


_D = _item("REQ_D", "req", "D", "done", parent="STORY_A")
_E = _item("REQ_E", "req", "E", parent="REQ_D")


@pytest.mark.verifies("REQ_QUERY_ERRORS")
@pytest.mark.parametrize(("extra", "oid"), [(_D, "STORY_A"), (_D + _E, "REQ_E")])
def test_tree_blocks_on_left_out_members(make_spec, capsys, extra, oid):
    status, out, err = run(
        make_spec, capsys, add(QUERY, "stories/STORY_A.yaml", extra), "tree", oid
    )
    assert (status, out) == (1, "") and "[schema] REQ_D" in err


@pytest.mark.verifies("REQ_QUERY_ERRORS")
@pytest.mark.parametrize(("command", "oid"), [("tree", "REQ_A"), ("context", "STORY_A")])
def test_query_blocks_on_a_left_out_test(make_spec, capsys, command, oid):
    test = "- id: TEST_T\n  type: test\n  title: T\n  status: bogus\n  verifies: [REQ_A]\n"
    files = add(QUERY, "stories/STORY_A.yaml", test)
    status, out, err = run(make_spec, capsys, files, command, oid)
    assert (status, out) == (1, "") and "TEST_T" in err


DESIGNED = {  # local: two satisfied requirements and the query fixture, unlike support.specs
    **QUERY,
    ARCH_FILE: _item("ARCH_A", "arch", "Comp A", satisfies="[REQ_A, REQ_C]"),
    "../docs/design/ARCH_A.yaml": _item("DESIGN_A", "design", "Unit A", part_of="ARCH_A"),
}


def _arch(level, star=False):
    return _line("ARCH_A", "Comp A", level, star, "arch")


def _unit(level, star=False):
    return _line("DESIGN_A", "Unit A", level, star, "design")


def _nine(arch_star, unit_star):
    return [
        _X,
        _S,
        _line("REQ_A", "Req A", 1),
        _arch(2, arch_star),
        _unit(3, unit_star),
        _line("REQ_B", "Req B", 2),
        _line("REQ_C", "Req C", 1),
        _arch(2, arch_star),
        _unit(3, unit_star),
    ]


@pytest.mark.verifies("REQ_QUERY_TREE")
def test_tree_of_a_design_unit(make_spec, capsys):
    assert _tree(make_spec, capsys, DESIGNED, "DESIGN_A") == _nine(False, True)


@pytest.mark.verifies("REQ_QUERY_TREE")
def test_tree_of_a_component(make_spec, capsys):
    assert _tree(make_spec, capsys, DESIGNED, "ARCH_A") == _nine(True, False)


@pytest.mark.verifies("REQ_QUERY_TREE", "STORY_RECORD_DESIGN")
def test_tree_order_under_a_req(make_spec, capsys):
    files = add(
        DESIGNED, "stories/STORY_A.yaml", _item("TEST_M", "test", "Test M", verifies="REQ_A")
    )
    assert _tree(make_spec, capsys, files, "REQ_B") == [
        _X,
        _S,
        _line("REQ_A", "Req A", 1),
        _line("TEST_M", "Test M", 2, type_="test"),
        _arch(2),
        _unit(3),
        _line("REQ_B", "Req B", 2, True),
        _line("REQ_C", "Req C", 1),
        _arch(2),
        _unit(3),
    ]


@pytest.mark.verifies("REQ_QUERY_TREE")
def test_tree_of_a_section_reaches_units(make_spec, capsys):
    assert _tree(make_spec, capsys, DESIGNED, "VISION_X") == [
        _line("VISION_X", "Outcome X", 0, True, "vision"),
        _line("STORY_A", "Story A", 1, type_="story"),
        _line("REQ_A", "Req A", 2),
        _arch(3),
        _unit(4),
        _line("REQ_B", "Req B", 3),
        _line("REQ_C", "Req C", 2),
        _arch(3),
        _unit(4),
    ]


@pytest.mark.verifies("REQ_QUERY_SHOW")
def test_show_part_of_as_one_id(make_spec, capsys):
    status, out, _ = run(make_spec, capsys, DESIGNED, "show", "DESIGN_A")
    data = _load(out)
    assert status == 0 and data["part_of"] == "ARCH_A"
    order = list(Design.model_fields)
    assert list(data) == sorted(data, key=order.index)


@pytest.mark.verifies("REQ_QUERY_LIST", "STORY_RECORD_DESIGN")
def test_list_by_design_types(make_spec, capsys):
    run_list = lambda kind: run(make_spec, capsys, DESIGNED, "list", "--type", kind)  # noqa: E731
    assert run_list("design") == (0, "DESIGN_A (design, proposed_by_ai) Unit A\n", "")
    assert run_list("arch") == (0, "ARCH_A (arch, proposed_by_ai) Comp A\n", "")


def _slice_files(arch_text, extra_questions=""):
    """STORY_A with REQ_A, REQ_B, two tests and OQ_A, OQ_C, OQ_D; STORY_B with REQ_X; the
    components of `arch_text`, DESIGN_A of ARCH_A and DESIGN_B of ARCH_B."""
    extra = (
        _item("REQ_B", "req", "B", parent="REQ_A")
        + _item("TEST_A", "test", "A", verifies="REQ_A")
        + _item("TEST_S", "test", "S", verifies="STORY_A")
    )
    story_b = _item("STORY_B", "story", "B", vision="[VISION_X]") + _item(
        "REQ_X", "req", "X", parent="STORY_B"
    )
    questions = (
        _item("OQ_A", "open_question", "A", "open", affects="REQ_A")
        + _item("OQ_C", "open_question", "C", "resolved", affects="REQ_B", resolution="done")
        + _item("OQ_D", "open_question", "D", "open", affects="DESIGN_A")
        + extra_questions
    )
    return add(MINIMAL, "stories/STORY_A.yaml", extra) | {
        "stories/STORY_B.yaml": story_b,
        ARCH_FILE: arch_text,
        "../docs/design/ARCH_A.yaml": _item("DESIGN_A", "design", "A", part_of="ARCH_A"),
        "../docs/design/ARCH_B.yaml": _item("DESIGN_B", "design", "B", part_of="ARCH_B"),
        "questions.yaml": questions,
    }


@pytest.mark.verifies("REQ_QUERY_CONTEXT", "STORY_RECORD_DESIGN")
def test_context_adds_components_and_units(make_spec, capsys):
    comps = _item("ARCH_A", "arch", "A", satisfies="[REQ_B]") + _item(
        "ARCH_B", "arch", "B", satisfies="[REQ_X]"
    )
    files = _slice_files(comps)
    status, out, err = run(make_spec, capsys, files, "context", "STORY_A")
    assert (status, err) == (0, "")
    assert not [f for f in run_validation(make_spec(files))[1] if f.severity is Severity.ERROR]
    expected = ["VISION_X", "STORY_A", "REQ_A", "REQ_B", "ARCH_A", "DESIGN_A"]
    assert _ids(out) == [*expected, "TEST_A", "TEST_S", "OQ_A", "OQ_C", "OQ_D"]


@pytest.mark.verifies("REQ_QUERY_CONTEXT")
def test_context_adds_used_components_one_level_deep(make_spec, capsys):
    comps = (
        _item("ARCH_A", "arch", "A", satisfies="[REQ_B]", uses="[ARCH_B]")
        + _item("ARCH_B", "arch", "B", satisfies="[REQ_X]", uses="[ARCH_D]")
        + _item("ARCH_C", "arch", "C", satisfies="[REQ_A]", uses="[ARCH_A, ARCH_B]")
        + _item("ARCH_D", "arch", "D", satisfies="[REQ_X]")
    )
    questions = _item("OQ_E", "open_question", "E", "open", affects="ARCH_B")
    files = _slice_files(comps, questions)
    status, out, err = run(make_spec, capsys, files, "context", "STORY_A")
    assert (status, err) == (0, "")
    assert not [f for f in run_validation(make_spec(files))[1] if f.severity is Severity.ERROR]
    first = ["VISION_X", "STORY_A", "REQ_A", "REQ_B", "ARCH_A", "ARCH_C", "ARCH_B", "DESIGN_A"]
    assert _ids(out) == [*first, "TEST_A", "TEST_S", "OQ_A", "OQ_C", "OQ_D", "OQ_E"]


@pytest.mark.verifies("REQ_QUERY_CONTEXT")
def test_context_lists_a_used_component_once_in_a_cycle(make_spec, capsys):
    comps = _item("ARCH_A", "arch", "A", satisfies="[REQ_A]", uses="[ARCH_B]") + _item(
        "ARCH_B", "arch", "B", satisfies="[REQ_X]", uses="[ARCH_A]"
    )
    status, out, _ = run(make_spec, capsys, _slice_files(comps), "context", "STORY_A")
    assert status == 0
    assert [i for i in _ids(out) if i.startswith("ARCH")] == ["ARCH_A", "ARCH_B"]


BROKEN = "- id: [unclosed\n"
_BOGUS_ARCH = _item("ARCH_A", "arch", "Comp A", "bogus", satisfies="[REQ_A, REQ_C]")
_BOGUS_UNIT = _item("DESIGN_A", "design", "Unit A", "bogus", part_of="ARCH_A")
_UNIT_FILE = "../docs/design/ARCH_A.yaml"
_OQ = _item("OQ_A", "open_question", "Q", "open", affects="[REQ_A]")


@pytest.mark.verifies("REQ_QUERY_ERRORS")
@pytest.mark.parametrize(
    ("files", "argv", "status", "wanted", "unwanted"),
    [
        (
            {**DESIGNED, ARCH_FILE: BROKEN},
            ["tree", "REQ_A"],
            1,
            ["docs/design/architecture.yaml:", "[yaml-syntax]"],
            [],
        ),
        (
            {**DESIGNED, ARCH_FILE: BROKEN},
            ["context", "STORY_A"],
            1,
            ["docs/design/architecture.yaml:", "[yaml-syntax]"],
            [],
        ),
        (
            {**DESIGNED, _UNIT_FILE: BROKEN},
            ["context", "STORY_A"],
            1,
            ["docs/design/ARCH_A.yaml"],
            [],
        ),
        ({**DESIGNED, _UNIT_FILE: BROKEN}, ["tree", "ARCH_A"], 1, ["docs/design/ARCH_A.yaml"], []),
        (
            {**DESIGNED, ARCH_FILE: _BOGUS_ARCH},
            ["context", "STORY_A"],
            1,
            ["[schema]", "ARCH_A"],
            [],
        ),
        (
            {**DESIGNED, ARCH_FILE: BROKEN},
            ["show", "ARCH_A"],
            1,
            ["[yaml-syntax]"],
            ["unknown ID"],
        ),
        (
            {**DESIGNED, _UNIT_FILE: _BOGUS_UNIT},
            ["tree", "ARCH_A"],
            1,
            ["[schema]", "DESIGN_A"],
            [],
        ),
    ],
)
def test_query_blocks_on_design_files(make_spec, capsys, files, argv, status, wanted, unwanted):
    code, out, err = run(make_spec, capsys, files, *argv)
    assert (code, out) == (status, "")
    assert all(part in err for part in wanted)
    assert not any(part in err for part in unwanted)


@pytest.mark.verifies("REQ_QUERY_ERRORS")
def test_unit_in_a_broken_file_is_unknown(make_spec, capsys):
    files = {**DESIGNED, _UNIT_FILE: BROKEN}
    assert run(make_spec, capsys, files, "show", "DESIGN_A") == (1, "", "unknown ID: DESIGN_A\n")


@pytest.mark.verifies("REQ_QUERY_ERRORS")
def test_broken_architecture_is_elsewhere_for_show(make_spec, capsys):
    files = {**QUERY, ARCH_FILE: BROKEN}
    status, out, err = run(make_spec, capsys, files, "show", "REQ_A")
    assert status == 0 and _load(out)["id"] == "REQ_A"
    assert err == "1 error(s) elsewhere; run origo validate\n"


@pytest.mark.verifies("REQ_QUERY_ERRORS")
def test_tree_of_a_question_ignores_design_files(make_spec, capsys):
    files = {**QUERY, ARCH_FILE: BROKEN, "questions.yaml": _OQ}
    status, out, _ = run(make_spec, capsys, files, "tree", "OQ_A")
    assert status == 0 and out.startswith("OQ_A (open_question, open) Q *")


_ARCH_S = _item("ARCH_S", "arch", "Comp S", satisfies="[STORY_A]")
_ARCH_RS = _item("ARCH_S", "arch", "Comp S", satisfies="[REQ_A, STORY_A]")
_UNIT_R = _item("DESIGN_R", "design", "Unit R", part_of="REQ_A")
_UNIT_S_FILE = "../docs/design/ARCH_S.yaml"


@pytest.mark.verifies("REQ_QUERY_TREE", "REQ_QUERY_ERRORS")
@pytest.mark.parametrize(
    ("files", "oid"),
    [
        ({**QUERY, ARCH_FILE: _ARCH_S}, "ARCH_S"),
        ({**QUERY, ARCH_FILE: _ARCH_S, _UNIT_S_FILE: _UNIT_R}, "DESIGN_R"),
        ({**QUERY, ARCH_FILE: _ARCH_RS}, "ARCH_S"),
    ],
)
def test_tree_keeps_the_requested_design_object(make_spec, capsys, files, oid):
    status, out, err = run(make_spec, capsys, files, "tree", oid)
    assert (status, out) == (1, "")
    assert oid in err and "[link-target]" in err


@pytest.mark.verifies("REQ_QUERY_ERRORS")
def test_unknown_id_beats_a_broken_architecture(make_spec, capsys):
    files = {**QUERY, ARCH_FILE: BROKEN}
    assert run(make_spec, capsys, files, "tree", "REQ_Z") == (1, "", "unknown ID: REQ_Z\n")


@pytest.mark.verifies("REQ_QUERY_ERRORS")
def test_unknown_component_still_blocks_on_a_broken_architecture(make_spec, capsys):
    files = {**QUERY, ARCH_FILE: BROKEN}
    status, out, err = run(make_spec, capsys, files, "tree", "ARCH_Z")
    assert (status, out) == (1, "") and "[yaml-syntax]" in err


_STORY_B = _item("STORY_B", "story", "Story B", vision="[VISION_X]") + _item(
    "REQ_X", "req", "Req X", parent="STORY_B"
)


@pytest.mark.verifies("REQ_QUERY_TREE")
def test_tree_of_a_component_reaching_two_stories(make_spec, capsys):
    files = {
        **QUERY,
        "stories/STORY_B.yaml": _STORY_B,
        ARCH_FILE: _item("ARCH_A", "arch", "Comp A", satisfies="[REQ_X, REQ_A]"),
    }
    lines = _tree(make_spec, capsys, files, "ARCH_A")
    stories = [line.split()[0] for line in lines if "(story," in line]
    assert stories == ["STORY_A", "STORY_B"]
    starred = [line.strip() for line in lines if line.endswith("*")]
    assert starred == [_arch(0, True), _arch(0, True)]


@pytest.mark.verifies("REQ_QUERY_TREE")
def test_tree_orders_components_and_units_by_id(make_spec, capsys):
    files = {
        **QUERY,
        ARCH_FILE: _item("ARCH_B", "arch", "B", satisfies="[REQ_A]")
        + _item("ARCH_A", "arch", "A", satisfies="[REQ_A]"),
        "../docs/design/ARCH_A.yaml": _item("DESIGN_A2", "design", "A2", part_of="ARCH_A")
        + _item("DESIGN_A1", "design", "A1", part_of="ARCH_A"),
    }
    lines = _tree(make_spec, capsys, files, "REQ_A")
    ids = [line.split()[0] for line in lines]
    assert ids[2:] == ["REQ_A", "ARCH_A", "DESIGN_A1", "DESIGN_A2", "ARCH_B", "REQ_B", "REQ_C"]


@pytest.mark.verifies("REQ_QUERY_CONTEXT")
def test_context_orders_components_then_units_by_id(make_spec, capsys):
    files = {
        **QUERY,
        ARCH_FILE: _item("ARCH_B", "arch", "B", satisfies="[REQ_A]")
        + _item("ARCH_A", "arch", "A", satisfies="[REQ_A]"),
        "../docs/design/ARCH_A.yaml": _item("DESIGN_A2", "design", "A2", part_of="ARCH_A")
        + _item("DESIGN_A1", "design", "A1", part_of="ARCH_A"),
        "../docs/design/ARCH_B.yaml": _item("DESIGN_B2", "design", "B2", part_of="ARCH_B")
        + _item("DESIGN_B1", "design", "B1", part_of="ARCH_B"),
    }
    status, out, err = run(make_spec, capsys, files, "context", "STORY_A")
    assert (status, err) == (0, "")
    ids = [i for i in _ids(out) if i.startswith(("ARCH", "DESIGN"))]
    assert ids == ["ARCH_A", "ARCH_B", "DESIGN_A1", "DESIGN_A2", "DESIGN_B1", "DESIGN_B2"]


@pytest.mark.verifies("REQ_QUERY_ERRORS")
def test_broken_file_of_a_component_outside_the_slice_is_elsewhere(make_spec, capsys):
    files = {
        **QUERY,
        "stories/STORY_B.yaml": _STORY_B,
        ARCH_FILE: _item("ARCH_B", "arch", "B", satisfies="[REQ_X]"),
        "../docs/design/ARCH_B.yaml": BROKEN,
    }
    status, out, err = run(make_spec, capsys, files, "context", "STORY_A")
    assert status == 0 and "STORY_A" in out
    assert err == "1 error(s) elsewhere; run origo validate\n"


@pytest.mark.verifies("REQ_QUERY_ERRORS")
def test_tree_of_a_role_ignores_a_broken_architecture(make_spec, capsys):
    role = _item("ROLE_USER", "role", "User", "approved")
    files = {**QUERY, ARCH_FILE: BROKEN, "roles.yaml": role}
    status, out, _ = run(make_spec, capsys, files, "tree", "ROLE_USER")
    assert status == 0 and out.startswith("ROLE_USER")


@pytest.mark.verifies("REQ_ARCH_LOCATION")
def test_location_as_written(make_spec, capsys, tmp_path):
    def files(**changes):
        return {**DESIGNED, ARCH_FILE: arch("ARCH_A", "[REQ_A]", **changes)}

    spec_dir = make_spec(files(location="[src/a, src/b.py]"))
    (spec_dir.parent / "src/a").mkdir(parents=True)
    assert run_validation(spec_dir)[1] == []
    shown = _load(run(make_spec, capsys, files(location="[src/a, src/b.py]"), "show", "ARCH_A")[1])
    assert shown["location"] == ["src/a", "src/b.py"]
    shown = _load(run(make_spec, capsys, files(location="src/a"), "show", "ARCH_A")[1])
    assert shown["location"] == ["src/a"]
    shown = _load(run(make_spec, capsys, files(location="[./src/]"), "show", "ARCH_A")[1])
    assert shown["location"] == ["./src/"]
    shown = _load(run(make_spec, capsys, files(), "show", "ARCH_A")[1])
    assert "location" not in shown


_ARCH_B = "../docs/design/ARCH_B.yaml"
_ELSEWHERE = "1 error(s) elsewhere; run origo validate\n"


def _components(**changes):
    """ARCH_A uses ARCH_B; ARCH_C uses ARCH_B; ARCH_B and ARCH_C satisfy REQ_B."""
    base = {
        "a": {"satisfies": "[REQ_A]", "uses": "[ARCH_B]", "location": "[src/a]"},
        "b": {"satisfies": "[REQ_B]"},
        "c": {"satisfies": "[REQ_B]", "uses": "[ARCH_B]"},
    }
    kinds = {k: base[k] | changes.get(k, {}) for k in base}
    return "".join(arch(f"ARCH_{k.upper()}", **fields) for k, fields in kinds.items())


def _questions():
    return (
        _item("OQ_A", "open_question", "A", "open", affects="ARCH_B")
        + _item("OQ_B", "open_question", "B", "resolved", affects="[REQ_A, ARCH_C]", resolution="r")
        + _item("OQ_C", "open_question", "C", "open", affects="REQ_B")
    )


def _architecture(make_spec, files=None, arch_file=None, design_b=None, **changes):
    """SPECS_DESIGNED plus STORY_B, three components (a, b, c: fields changed as named), a unit of
    ARCH_B and three questions; `files` adds or replaces files, `arch_file` and `design_b` the
    text of architecture.yaml and ARCH_B.yaml."""
    return make_spec(
        {
            **SPECS_DESIGNED,
            "stories/STORY_B.yaml": story("STORY_B") + req("REQ_B", "STORY_B"),
            ARCH_FILE: arch_file or _components(**changes),
            _ARCH_B: design_b or design("DESIGN_B", "ARCH_B"),
            "questions.yaml": _questions(),
            **(files or {}),
        }
    )


def _run_in(capsys, spec_dir, *argv):
    status = main([*argv, str(spec_dir)])
    out, err = capsys.readouterr()
    return status, out, err


@pytest.mark.verifies("REQ_QUERY_ARCHITECTURE", "REQ_DESIGN_DIRECTORY")
def test_architecture_lists_components_and_their_decisions(make_spec, capsys):
    spec_dir = _architecture(make_spec)
    status, out, err = _run_in(capsys, spec_dir, "architecture")
    assert (status, err) == (0, "")
    items = _load(out)
    assert _ids(out) == ["ARCH_A", "ARCH_B", "ARCH_C", "OQ_A", "OQ_B"]
    by_id = {item["id"]: item for item in items}
    assert list(by_id["ARCH_B"])[-1] == "used_by_components"
    assert by_id["ARCH_B"]["used_by_components"] == ["ARCH_A", "ARCH_C"]
    assert by_id["ARCH_A"]["location"] == ["src/a"] and by_id["ARCH_A"]["uses"] == ["ARCH_B"]
    assert "used_by_components" not in by_id["ARCH_A"] | by_id["ARCH_C"]
    for oid in ("ARCH_A", "ARCH_B", "ARCH_C"):
        shown = _load(_run_in(capsys, spec_dir, "show", oid)[1])
        extra = {"used_by_components": by_id[oid]["used_by_components"]} if oid == "ARCH_B" else {}
        assert by_id[oid] == shown | extra
    assert _run_in(capsys, spec_dir, "architecture")[1] == out


@pytest.mark.verifies("REQ_QUERY_ARCHITECTURE")
def test_architecture_of_a_spec_without_components(make_spec, capsys):
    assert _run_in(capsys, make_spec(MINIMAL), "architecture") == (0, "[]\n", "")


@pytest.mark.verifies("REQ_QUERY_ARCHITECTURE", "REQ_MARKER_SCAN_SCOPE")
def test_architecture_with_markers(make_spec, capsys):
    spec_dir = _architecture(make_spec)
    git_init(spec_dir.parent)
    (spec_dir.parent / "tests").mkdir()
    (spec_dir.parent / "tests" / "test_b.py").write_text(
        "# " + marker("verifies", "ARCH_B") + "\n", encoding="utf-8"
    )
    status, out, _ = _run_in(capsys, spec_dir, "architecture")
    comp_b = next(item for item in _load(out) if item["id"] == "ARCH_B")
    assert status == 0 and list(comp_b)[-2:] == ["verified_in", "used_by_components"]
    assert comp_b["verified_in"] == ["tests/test_b.py:1"]


@pytest.mark.verifies("REQ_QUERY_ARCHITECTURE")
def test_architecture_with_a_uses_cycle(make_spec, capsys):
    spec_dir = _architecture(
        make_spec, a={"uses": "[ARCH_B]"}, b={"uses": "[ARCH_A]"}, c={"uses": None}
    )
    status, out, _ = _run_in(capsys, spec_dir, "architecture")
    by_id = {item["id"]: item for item in _load(out)}
    assert status == 0 and _ids(out) == ["ARCH_A", "ARCH_B", "ARCH_C", "OQ_A", "OQ_B"]
    assert by_id["ARCH_A"]["used_by_components"] == ["ARCH_B"]
    assert by_id["ARCH_B"]["used_by_components"] == ["ARCH_A"]


@pytest.mark.verifies("REQ_QUERY_ARCHITECTURE")
def test_architecture_usage_error(make_spec, capsys):
    with pytest.raises(SystemExit) as raised:
        main(["architecture", "--nope"])
    assert raised.value.code == 2
    assert "usage:" in capsys.readouterr().err


@pytest.mark.verifies("REQ_QUERY_ARCHITECTURE", "REQ_QUERY_ERRORS")
@pytest.mark.parametrize(
    ("case", "rule"), [("syntax", "yaml-syntax"), ("bytes", "encoding"), ("schema", "schema")]
)
def test_architecture_blocked(make_spec, capsys, case, rule):
    broken = {
        "syntax": "- id: [\n",
        "schema": _components() + arch("ARCH_Z", "[REQ_B]", location=3),
    }
    spec_dir = _architecture(make_spec, arch_file=broken.get(case))
    if case == "bytes":
        (spec_dir.parent / "docs/design/architecture.yaml").write_bytes(b"\xff")
    status, out, err = _run_in(capsys, spec_dir, "architecture")
    assert (status, out) == (1, "") and rule in err


@pytest.mark.verifies("REQ_QUERY_ARCHITECTURE", "REQ_QUERY_ERRORS")
@pytest.mark.parametrize(
    "kwargs",
    [
        {"design_b": design("DESIGN_B", "ARCH_B", colour="red")},
        {"design_b": "- id: [\n"},
        {"files": {"stories/STORY_Z.yaml": "- id: [\n"}},
    ],
)
def test_architecture_not_blocked(make_spec, capsys, kwargs):
    spec_dir = _architecture(make_spec, **kwargs)
    status, out, err = _run_in(capsys, spec_dir, "architecture")
    assert (status, err) == (0, _ELSEWHERE)
    assert _ids(out) == ["ARCH_A", "ARCH_B", "ARCH_C", "OQ_A", "OQ_B"]


@pytest.mark.verifies("REQ_QUERY_ARCHITECTURE", "REQ_QUERY_ERRORS")
def test_architecture_of_a_missing_spec_directory(make_spec, capsys):
    root = make_spec(MINIMAL).parent
    assert _run_in(capsys, root / "spce", "architecture") == (0, "[]\n", _ELSEWHERE)


def _context_ids(make_spec, capsys, story_id, **changes):
    return _ids(_run_in(capsys, _architecture(make_spec, **changes), "context", story_id)[1])


@pytest.mark.verifies("REQ_QUERY_CONTEXT")
def test_context_lists_used_components(make_spec, capsys):
    def listed(story_id, **changes):
        return _context_ids(make_spec, capsys, story_id, **changes)

    story_a = ["VISION_X", "STORY_A", "REQ_A", "ARCH_A", "ARCH_B", "DESIGN_A", "OQ_A", "OQ_B"]
    story_b = ["VISION_X", "STORY_B", "REQ_B", "ARCH_B", "ARCH_C", "DESIGN_B", "OQ_A", "OQ_B"]
    assert listed("STORY_A") == story_a
    assert listed("STORY_B") == [*story_b, "OQ_C"]
    assert listed("STORY_A", b={"uses": "[ARCH_A]"}) == story_a
    assert listed("STORY_A", b={"uses": "[ARCH_C]"}) == story_a


def _context_status(make_spec, capsys, argv, **changes):
    status, out, err = _run_in(capsys, _architecture(make_spec, **changes), *argv)
    return status, err


_BAD = design("DESIGN_B", "ARCH_B", colour="red")


@pytest.mark.verifies("REQ_QUERY_ERRORS")
@pytest.mark.parametrize(
    ("changes", "status", "wanted"),
    [
        ({"a": {"uses": "[ARCH_B, ARCH_NOPE]"}}, 1, "link-target"),
        ({"b": {"colour": "red"}}, 1, "schema"),
        ({"design_b": "- id: [\n"}, 0, _ELSEWHERE),
        ({"files": {"../docs/design/ARCH_A.yaml": "- id: [\n"}}, 1, "yaml-syntax"),
        ({"design_b": _BAD}, 0, _ELSEWHERE),
    ],
    ids=["unknown-use", "left-out-used", "used-design-file", "own-design-file", "used-unit"],
)
def test_context_blocking_with_used_components(make_spec, capsys, changes, status, wanted):
    got, err = _context_status(make_spec, capsys, ["context", "STORY_A"], **changes)
    assert got == status and wanted in err
    assert (err == wanted) if status == 0 else ("ARCH_" in err or "docs/design" in err)


@pytest.mark.verifies("REQ_QUERY_ERRORS")
def test_context_with_a_left_out_component_reached_through_a_used_one(make_spec, capsys):
    zed = arch("ARCH_Z", "[REQ_B]", location=3)
    only_b = _components(b={"uses": "[ARCH_Z]"}) + zed
    got = _context_status(make_spec, capsys, ["context", "STORY_A"], arch_file=only_b)
    assert got == (0, _ELSEWHERE)
    used_by_a = _components(a={"uses": "[ARCH_B, ARCH_Z]"}) + zed
    got = _context_status(make_spec, capsys, ["context", "STORY_A"], arch_file=used_by_a)
    assert got[0] == 1 and "ARCH_Z" in got[1]


@pytest.mark.verifies("REQ_QUERY_ERRORS")
def test_tree_does_not_follow_uses_to_a_left_out_component(make_spec, capsys):
    text = _components(a={"uses": "[ARCH_Z]"}) + arch("ARCH_Z", "[REQ_B]", location=3)
    got = _context_status(make_spec, capsys, ["tree", "REQ_A"], arch_file=text)
    assert got == (0, _ELSEWHERE)
