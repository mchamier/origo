import pytest
from ruamel.yaml import YAML
from support.specs import MINIMAL, section

from origo.cli import main
from origo.model import Req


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
