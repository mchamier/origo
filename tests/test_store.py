"""Tests for the loader: files in, objects with locations and findings out (Task 5)."""

import os
from pathlib import Path

import pytest
from support.specs import (
    ARCH_FILE,
    DEFAULT_PROJECT,
    DESIGNED,
    MINIMAL,
    arch,
    design,
    req,
    section,
    story,
)

from origo.cli import main
from origo.findings import Location, Severity, format_text
from origo.model import MODEL_BY_TYPE, ObjectType
from origo.store import LeftOut, MisplacedFile, load_spec
from origo.validate import run_validation

STORY_A = MINIMAL["stories/STORY_A.yaml"]
ROLE_B = "- id: ROLE_B\n  type: role\n  title: B\n  status: approved\n"


def line_of(text, first_line):
    return text.splitlines().index(first_line) + 1


@pytest.mark.verifies("REQ_SPEC_LAYOUT", "REQ_FINDING_FORMAT")
def test_loads_minimal_spec(make_spec):
    guide = section("VISION_THING_EXAMPLE")  # like the example blocks in spec/CLAUDE.md
    spec, findings = load_spec(make_spec({**MINIMAL, "CLAUDE.md": guide}))
    assert findings == []
    assert [o.obj.id for o in spec.objects] == ["VISION_X", "ROLE_USER", "STORY_A", "REQ_A"]
    assert spec.index()["REQ_A"].location.line == line_of(STORY_A, "- id: REQ_A")


@pytest.mark.verifies("REQ_SPEC_LAYOUT")
def test_spec_with_only_project_loads(make_spec):
    spec, findings = load_spec(make_spec({}))
    assert findings == [] and spec.objects == ()


@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS", "REQ_FINDING_FORMAT")
@pytest.mark.parametrize(
    "roles, rule, line",
    [
        ("- id: [unclosed\n", "yaml-syntax", 2),
        (
            "- id: ROLE_A\n  id: ROLE_B\n  type: role\n  title: t\n  status: approved\n",
            "yaml-syntax",
            2,
        ),
        ("id: ROLE_A\n", "file-shape", None),
        ("TODO\n", "file-shape", None),
        ("- just text\n", "file-shape", 1),
    ],
)
def test_load_errors_become_findings(make_spec, roles, rule, line):
    spec, findings = load_spec(make_spec({**MINIMAL, "roles.yaml": roles}))  # R-T5a
    assert [(f.rule, f.location.line) for f in findings] == [(rule, line)]
    assert "REQ_A" in spec.index()


@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS")
def test_errors_in_two_story_files_are_both_reported(make_spec):
    broken = {
        "stories/STORY_B.yaml": "- id: [unclosed\n",
        "stories/STORY_X.yaml": story("STORY_X", status="done"),
    }
    spec, findings = load_spec(make_spec({**MINIMAL, **broken}))
    assert sorted(f.rule for f in findings) == ["schema", "yaml-syntax"]
    assert "REQ_A" in spec.index()


@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS")
def test_empty_file_means_no_objects(make_spec):
    assert load_spec(make_spec({**MINIMAL, "roles.yaml": ""}))[1] == []


@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS", "REQ_FINDING_FORMAT")
def test_missing_spec_dir_and_project(tmp_path, make_spec):
    [f] = load_spec(tmp_path / "nope")[1]
    assert (f.rule, f.object_id, f.location) == (
        "missing-spec-dir",
        None,
        Location(tmp_path / "nope"),
    )
    spec_dir = make_spec(MINIMAL, project=None)
    [f] = load_spec(spec_dir)[1]
    assert (f.rule, f.location) == ("missing-project", Location(spec_dir / "project.yaml"))


@pytest.mark.verifies("REQ_FINDING_FORMAT")
def test_schema_error_names_object_and_line(make_spec):
    text = STORY_A + req("REQ_B", "STORY_A", status="done")
    [f] = load_spec(make_spec({**MINIMAL, "stories/STORY_A.yaml": text}))[1]
    assert (f.rule, f.object_id) == ("schema", "REQ_B") and "status" in f.message
    assert f.location.line == line_of(text, "- id: REQ_B")


@pytest.mark.verifies("REQ_SPEC_LAYOUT", "REQ_FINDING_FORMAT")
def test_untyped_unlisted_file_warns(make_spec):
    spec_dir = make_spec({**MINIMAL, "notes.yaml": "- note: x\n"})  # items have no type key
    (spec_dir / "CLAUDE.md").write_text("# guide\n", encoding="utf-8")
    spec, findings = load_spec(spec_dir)
    [f] = findings
    assert (f.rule, f.severity) == ("unexpected-file", Severity.WARNING)
    assert f.location == Location(spec_dir / "notes.yaml")  # the whole file: no line
    assert "REQ_A" in spec.index()


@pytest.mark.verifies("REQ_DESIGN_DIRECTORY", "REQ_ARCH_OBJECTS", "STORY_RECORD_DESIGN")
def test_design_directory_loads(make_spec, tmp_path, monkeypatch, capsys):
    spec_dir = make_spec(DESIGNED)
    spec, findings = load_spec(spec_dir)
    assert findings == [] and {"ARCH_A", "DESIGN_A"} <= set(spec.index())
    monkeypatch.chdir(spec_dir.parent)
    assert main(["validate", "spec"]) == 0
    monkeypatch.chdir(tmp_path)
    assert main(["validate", str(spec_dir)]) == 0
    capsys.readouterr()
    assert main(["list", "--type", "design", str(spec_dir)]) == 0
    assert capsys.readouterr().out.splitlines() == ["DESIGN_A (design, approved) T"]


@pytest.mark.verifies("REQ_OBJECT_TYPES")
def test_one_object_of_each_type_loads(make_spec):
    more = {
        "screens.yaml": "- id: SCREEN_A\n  type: screen\n  title: A\n  status: approved\n",
        "questions.yaml": "- id: OQ_A\n  type: open_question\n  title: A?\n  status: open\n",
        "stories/STORY_A.yaml": STORY_A
        + "- id: TEST_A\n  type: test\n  title: A\n  verifies: REQ_A\n  status: approved\n",
    }
    spec, findings = load_spec(make_spec({**DESIGNED, **more}))  # R-T5b: added and appended
    assert findings == [] and len(spec.objects) == 9
    assert {type(o.obj) for o in spec.objects} == set(MODEL_BY_TYPE.values())
    assert all(type(o.obj) is MODEL_BY_TYPE[ObjectType(o.obj.type)] for o in spec.objects)


@pytest.mark.verifies("REQ_DESIGN_OBJECTS")
@pytest.mark.parametrize("part_of", ["[ARCH_A]", "[ARCH_A, ARCH_B]", "ARCH_A, ARCH_B"])
def test_design_part_of_list_is_one_schema_finding(make_spec, part_of):
    files = {**MINIMAL, "stories/STORY_A.yaml": STORY_A + design("DESIGN_A", part_of)}
    spec, findings = load_spec(make_spec(files))
    assert [f.rule for f in findings] == ["schema"] and "part_of" in findings[0].message
    assert {o.obj.id for o in spec.objects} >= {"STORY_A", "REQ_A"}


@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS", "REQ_FINDING_FORMAT")
@pytest.mark.parametrize("name", ["vision.md", "roles.yaml", "stories/STORY_B.yaml", "notes.yaml"])
@pytest.mark.parametrize("data", [b"\xff\n", b"\xff\xfe"])  # not UTF-8; a UTF-16 BOM
def test_non_utf8_file_is_a_finding(make_spec, name, data):
    spec_dir = make_spec({} if name == "vision.md" else MINIMAL)  # R-T5b keeps MINIMAL's vision.md
    (spec_dir / name).write_bytes(data)  # roles.yaml may be replaced (R-T5a)
    spec, findings = load_spec(spec_dir)
    assert [(f.rule, f.severity, f.location) for f in findings] == [
        ("encoding", Severity.ERROR, Location(spec_dir / name))
    ]
    assert spec.left_out == () and spec.misplaced_files == ()
    assert spec.unread_files == (spec_dir / name,)
    assert name == "vision.md" or "REQ_A" in spec.index()
    assert name != "roles.yaml" or "ROLE_USER" not in spec.index()


@pytest.mark.verifies("REQ_SPEC_LAYOUT", "REQ_FINDING_FORMAT")
@pytest.mark.parametrize(
    "project, named",
    [
        ("name: demo\nschema_version: 1\nlanguage: en\n", ["schema_version", "0"]),
        ("name: demo\nschema_version: false\nlanguage: en\n", ["schema_version", "0"]),
        ("name: demo\nschema_version: 0\n", ["language"]),
        ("name: demo\nschema_version: 0\nlanguage: en\ncolour: red\n", ["colour"]),
    ],
)
def test_project_yaml_problems_are_schema_findings(make_spec, project, named):
    spec_dir = make_spec(MINIMAL, project=project)
    spec, findings = load_spec(spec_dir)
    [f] = findings
    assert (f.rule, f.location) == ("schema", Location(spec_dir / "project.yaml"))
    assert all(name in f.message for name in named)
    assert spec.project is None and "REQ_A" in spec.index()


@pytest.mark.verifies("REQ_SPEC_LAYOUT", "REQ_FINDING_FORMAT")
def test_unparsable_unlisted_file_is_yaml_syntax(make_spec):
    spec_dir = make_spec({**MINIMAL, "notes.yaml": "- [unclosed\n"})
    [f] = load_spec(spec_dir)[1]
    assert (f.rule, f.location) == ("yaml-syntax", Location(spec_dir / "notes.yaml", 2))


@pytest.mark.verifies("REQ_SPEC_LAYOUT", "REQ_FINDING_FORMAT")
@pytest.mark.parametrize(
    "files, warned",
    [
        ({"stories/old/notes.yaml": "- note: x\n"}, ["stories/old"]),
        ({"drafts/notes.yaml": "- note: x\n", "drafts/deeper/more.yml": "- note: y\n"}, ["drafts"]),
        ({"a/b/notes.yaml": "- note: x\n", "a/c/STORY_X.yaml": story("STORY_X")}, []),
    ],
)
def test_foreign_directory_warns_once(make_spec, files, warned):
    spec_dir = make_spec({**MINIMAL, **files})
    findings = load_spec(spec_dir)[1]
    assert {f.rule for f in findings} <= {"unexpected-file"}
    assert [f.location for f in findings] == [Location(spec_dir / w) for w in warned]


@pytest.mark.verifies("REQ_SPEC_LAYOUT", "REQ_LOAD_ERRORS_AS_FINDINGS")
def test_typed_unlisted_files_are_recorded_not_loaded(make_spec):
    files = {
        **MINIMAL,
        "drafts/STORY_X.yaml": story("STORY_X"),
        "stories/STORY_B.yml": story("STORY_B"),
        "stories/.STORY_C.yaml": story("STORY_C"),
        ".drafts/STORY_C.yaml": story("STORY_C"),
    }
    spec_dir = make_spec(files)
    spec, findings = load_spec(spec_dir)
    assert findings == []
    assert spec.misplaced_files == (
        MisplacedFile(spec_dir / "drafts/STORY_X.yaml", ObjectType.STORY, "STORY_X"),
        MisplacedFile(spec_dir / "stories/STORY_B.yml", ObjectType.STORY, "STORY_B"),
    )
    assert [lo.id for lo in spec.left_out] == ["STORY_X", "STORY_B"]
    assert [o.obj.id for o in spec.objects] == ["VISION_X", "ROLE_USER", "STORY_A", "REQ_A"]


@pytest.mark.verifies("REQ_FINDING_FORMAT", "REQ_LOAD_ERRORS_AS_FINDINGS")
def test_duplicate_key_points_at_its_second_occurrence(make_spec):
    roles = "- id: ROLE_A\n  type: role\n  title: A\n  title: B\n  status: approved\n"
    [f] = load_spec(make_spec({**MINIMAL, "roles.yaml": roles}))[1]
    assert (f.rule, f.location.line) == ("yaml-syntax", 4)


ANCHORED = "- &base\n  id: ROLE_A\n  type: role\n  title: A\n  status: approved\n"
ROLE_A = "- id: ROLE_A\n  type: role\n  title: A\n  status: approved\n"


@pytest.mark.verifies("REQ_STRICT_FIELDS", "REQ_FINDING_FORMAT")
@pytest.mark.parametrize(
    "name, text, line, ids",
    [
        ("roles.yaml", ANCHORED + "- <<: *base\n  id: ROLE_B\n", 1, ["ROLE_A", "ROLE_B"]),
        ("roles.yaml", ROLE_A.replace("title: A", "title: !!str A"), 3, ["ROLE_A"]),
        ("roles.yaml", "%YAML 1.2\n---\n" + ROLE_A, 1, ["ROLE_A"]),
        ("roles.yaml", ROLE_A + "---\n" + ROLE_B, 5, ["ROLE_A", "ROLE_B"]),
        (
            "vision.md",
            MINIMAL["vision.md"]
            + section("VISION_Y").replace("id: VISION_Y", "id: !!str VISION_Y"),
            11,
            ["VISION_Y"],
        ),
    ],
)
def test_yaml_subset_is_enforced(make_spec, name, text, line, ids):
    spec, findings = load_spec(make_spec({**MINIMAL, name: text}))
    assert [(f.rule, f.location.line) for f in findings] == [("yaml-syntax", line)]
    assert not set(ids) & set(spec.index()) and "REQ_A" in spec.index()


@pytest.mark.verifies("REQ_STRICT_FIELDS", "REQ_FINDING_FORMAT")
def test_forbidden_feature_at_its_first_line(make_spec):
    roles = "- id: ROLE_A\n  type: role\n  title: &t A\n- id: ROLE_B\n  title: *t\n"
    [f] = load_spec(make_spec({**MINIMAL, "roles.yaml": roles}))[1]
    assert (f.rule, f.location.line) == ("yaml-syntax", 3)


@pytest.mark.verifies("REQ_STRICT_FIELDS")
def test_unquoted_date_title_is_a_schema_error(make_spec):
    files = {**MINIMAL, "stories/STORY_A.yaml": STORY_A + story("STORY_B", title="2026-11-13")}
    [f] = load_spec(make_spec(files))[1]
    assert (f.rule, f.object_id) == ("schema", "STORY_B") and "title" in f.message


@pytest.mark.verifies("REQ_STRICT_FIELDS")
@pytest.mark.parametrize("title, text", [('"2026-11-13"', "2026-11-13"), ("no", "no")])
def test_yaml_1_2_text_loads_as_text(make_spec, title, text):
    files = {**MINIMAL, "stories/STORY_A.yaml": STORY_A + story("STORY_B", title=title)}
    spec, findings = load_spec(make_spec(files))
    assert findings == [] and spec.index()["STORY_B"].obj.title == text


@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS", "REQ_FINDING_FORMAT")
def test_non_mapping_item_keeps_the_others(make_spec):
    spec, [f] = load_spec(make_spec({**MINIMAL, "roles.yaml": "- just text\n" + ROLE_B}))
    assert (f.rule, f.location.line, f.object_id) == ("file-shape", 1, None)
    assert "ROLE_B" in spec.index()


@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS", "REQ_FINDING_FORMAT")
def test_left_out_items_keep_their_ids(make_spec):
    stories = STORY_A + req("REQ_B", "STORY_A", status="done") + req("REQ_C", "REQ_B")
    vision = MINIMAL["vision.md"] + section("VISION_Y").replace("proposed_by_ai", "done")
    spec_dir = make_spec({**MINIMAL, "stories/STORY_A.yaml": stories, "vision.md": vision})
    spec, findings = load_spec(spec_dir)
    assert sorted((f.rule, f.object_id) for f in findings) == [
        ("schema", "REQ_B"),
        ("schema", "VISION_Y"),
    ]
    assert {"STORY_A", "REQ_C"} <= set(spec.index())
    assert spec.left_out == (
        LeftOut("VISION_Y", ObjectType.VISION, Location(spec_dir / "vision.md", 8)),
        LeftOut(
            "REQ_B",
            ObjectType.REQ,
            Location(spec_dir / "stories/STORY_A.yaml", line_of(stories, "- id: REQ_B")),
            "STORY_A",
        ),
    )
    assert [(i, t) for i, t, _ in spec.occurrences()] == [
        ("VISION_X", ObjectType.VISION),
        ("VISION_Y", ObjectType.VISION),
        ("ROLE_USER", ObjectType.ROLE),
        ("STORY_A", ObjectType.STORY),
        ("REQ_A", ObjectType.REQ),
        ("REQ_B", ObjectType.REQ),
        ("REQ_C", ObjectType.REQ),
    ]


@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS")
@pytest.mark.parametrize(
    "roles",
    [
        "id: role_x\n",
        "- just text\n",
        "- id: role_x\n  type: role\n  title: t\n  status: approved\n",
    ],
)
def test_what_counts_for_nothing(make_spec, roles):
    files = {
        **MINIMAL,
        "roles.yaml": roles,
        "vision.md": MINIMAL["vision.md"] + section("VISION_Y").removesuffix("-->\n"),
        "stories/STORY_B.yaml": "- id: [unclosed\n",
    }
    spec, findings = load_spec(make_spec(files))
    assert findings and spec.left_out == ()


MISSING_ID = "- type: req\n  title: B\n  parent: STORY_A\n  status: approved\n"
BAD_ID = "- id: req_b\n  type: req\n  title: B\n  parent: STORY_A\n  status: approved\n"


@pytest.mark.verifies("REQ_FINDING_FORMAT")
@pytest.mark.parametrize(
    "item, oid",
    [
        (
            "- type: req\n  id: REQ_B\n  title: B\n  parent: STORY_A\n  status: done\n",
            "REQ_B",
        ),
        (MISSING_ID, None),
        (BAD_ID, None),
    ],
    ids=["id-on-the-next-line", "no-id", "bad-id"],
)
def test_item_line_is_where_the_item_starts(make_spec, item, oid):
    text = STORY_A + item
    spec_dir = make_spec({**MINIMAL, "stories/STORY_A.yaml": text})
    spec, findings = load_spec(spec_dir)
    line = len(STORY_A.splitlines()) + 1
    assert [(f.rule, f.object_id, f.location.line) for f in findings] == [("schema", oid, line)]
    assert [(lo.id, lo.location.line) for lo in spec.left_out] == ([(oid, line)] if oid else [])


@pytest.mark.verifies("REQ_SPEC_LAYOUT", "REQ_LOAD_ERRORS_AS_FINDINGS", "REQ_FINDING_FORMAT")
def test_top_level_typed_mapping_is_a_typed_file(make_spec):
    one = "id: STORY_X\ntype: story\ntitle: X\nvision: [VISION_X]\nstatus: approved\n"
    files = {
        **MINIMAL,
        "drafts/STORY_X.yaml": one,
        "notes.yaml": "notes: x\n",
        "todo.yaml": "TODO\n",
    }
    spec_dir = make_spec(files)
    spec, findings = load_spec(spec_dir)
    assert sorted((f.rule, f.location.path.name) for f in findings) == [
        ("unexpected-file", "notes.yaml"),
        ("unexpected-file", "todo.yaml"),
    ]
    path = spec_dir / "drafts/STORY_X.yaml"
    assert spec.misplaced_files == (MisplacedFile(path, ObjectType.STORY, "STORY_X"),)
    assert spec.left_out == (LeftOut("STORY_X", ObjectType.STORY, Location(path, 1)),)


@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS")
def test_type_typo_counts_under_its_id_prefix(make_spec):
    files = {**MINIMAL, "stories/STORY_S.yaml": story("STORY_S", type="stroy")}
    spec, findings = load_spec(make_spec(files))
    assert [(f.rule, f.object_id) for f in findings] == [("schema", "STORY_S")]
    assert [(lo.id, lo.type) for lo in spec.left_out] == [("STORY_S", ObjectType.STORY)]


@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS")
@pytest.mark.parametrize(
    "extra, first_type, first_id",
    [
        ("- type: stroy\n  id: STORY_X\n  title: X\n", ObjectType.STORY, "STORY_X"),
        ("- type: banana\n  title: T\n", None, None),
    ],
)
def test_type_typo_in_an_unlisted_file(make_spec, extra, first_type, first_id):
    spec_dir = make_spec({**MINIMAL, "extra.yaml": extra})
    spec, findings = load_spec(spec_dir)
    assert findings == []
    assert spec.misplaced_files == (MisplacedFile(spec_dir / "extra.yaml", first_type, first_id),)


@pytest.mark.verifies("REQ_SPEC_LAYOUT", "REQ_FINDING_FORMAT")
def test_unlisted_files_load_by_code_point(make_spec):
    files = {**MINIMAL, "drafts.yaml": story("STORY_X"), "drafts/STORY_X.yaml": story("STORY_X")}
    spec_dir = make_spec(files)
    spec, _ = load_spec(spec_dir)
    assert [m.path for m in spec.misplaced_files] == [
        spec_dir / "drafts.yaml",
        spec_dir / "drafts/STORY_X.yaml",
    ]
    assert spec.first("STORY_X").location.path == spec_dir / "drafts.yaml"


@pytest.mark.verifies("REQ_RULE_UNIQUE_IDS", "REQ_FINDING_FORMAT")
def test_first_occurrence_includes_left_out(make_spec):
    text = story("STORY_B", status="done") + story("STORY_B")
    spec, _ = load_spec(make_spec({**MINIMAL, "stories/STORY_B.yaml": text}))
    first = spec.first("STORY_B")
    assert isinstance(first, LeftOut) and first.location.line == 1
    assert spec.index()["STORY_B"].location.line == 6
    assert spec.first("STORY_NOPE") is None


@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS")
def test_unreadable_files_are_listed(make_spec):
    files = {**MINIMAL, "stories/STORY_B.yaml": "- id: [unclosed\n"}
    spec_dir = make_spec(files)
    spec, _ = load_spec(spec_dir)
    assert spec.unread_files == (spec_dir / "stories/STORY_B.yaml",)


@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS")
def test_unhashable_key_is_yaml_syntax_not_a_traceback(make_spec):
    spec, findings = load_spec(make_spec({**MINIMAL, "roles.yaml": "? - id: REQ_A\n"}))
    assert [f.rule for f in findings] == ["yaml-syntax"] and "REQ_A" in spec.index()


@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS", "REQ_FINDING_FORMAT")
@pytest.mark.parametrize("name", ["roles.yaml", "notes.yaml"])
def test_unreadable_file_is_an_encoding_finding(make_spec, name):
    spec_dir = make_spec(MINIMAL)
    (spec_dir / name).unlink(missing_ok=True)
    (spec_dir / name).symlink_to(spec_dir / "nowhere.yaml")  # dangling
    spec, findings = load_spec(spec_dir)
    assert [(f.rule, f.location) for f in findings] == [("encoding", Location(spec_dir / name))]
    assert findings[0].message.startswith("cannot be read: ")
    assert spec.unread_files == (spec_dir / name,)
    assert spec.left_out == () and spec.misplaced_files == ()


@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS", "REQ_FINDING_FORMAT")
@pytest.mark.parametrize("name", ["project.yaml", "vision.md"])
def test_dangling_symlink_to_a_fixed_file_is_one_encoding_finding(make_spec, name):
    spec_dir = make_spec(MINIMAL)
    (spec_dir / name).unlink()
    (spec_dir / name).symlink_to(spec_dir / "nowhere")
    _, findings = load_spec(spec_dir)
    assert [(f.rule, f.location) for f in findings] == [("encoding", Location(spec_dir / name))]


@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS", "REQ_FINDING_FORMAT")
def test_dangling_spec_dir_is_only_missing_spec_dir(tmp_path):
    link = tmp_path / "spec"
    link.symlink_to(tmp_path / "nowhere")
    _, findings = load_spec(link)
    assert [(f.rule, f.location) for f in findings] == [
        ("missing-spec-dir", Location(link.resolve()))
    ]


@pytest.fixture
def locked(tmp_path):
    """Run a test with a path's mode changed; the mode is restored so that tmp_path can go."""
    saved = []

    def lock(path, mode):
        saved.append((path, path.stat().st_mode))
        path.chmod(mode)

    yield lock
    for path, mode in reversed(saved):
        path.chmod(mode)


needs_user = pytest.mark.skipif(os.geteuid() == 0, reason="root ignores file modes")


@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS", "REQ_FINDING_FORMAT")
def test_looping_spec_dir_is_only_missing_spec_dir(tmp_path):
    link = tmp_path / "loop"
    link.symlink_to(link)
    _, findings = load_spec(link)
    assert [(f.rule, f.location) for f in findings] == [("missing-spec-dir", Location(link))]


@needs_user
@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS", "REQ_FINDING_FORMAT")
def test_unlistable_stories_dir_is_one_encoding_finding(make_spec, locked):
    spec_dir = make_spec(MINIMAL)
    locked(spec_dir / "stories", 0)
    spec, findings = load_spec(spec_dir)
    assert [(f.rule, f.location) for f in findings] == [
        ("encoding", Location(spec_dir / "stories"))
    ]
    assert findings[0].message.startswith("cannot be read: ")
    assert "STORY_A" not in spec.index()


@needs_user
@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS", "REQ_FINDING_FORMAT")
def test_spec_dir_without_search_permission_gives_findings(make_spec, locked):
    spec_dir = make_spec(MINIMAL)
    locked(spec_dir, 0o644)
    _, findings = load_spec(spec_dir)
    assert {f.rule for f in findings} == {"encoding"}
    assert Location(spec_dir / "project.yaml") in {f.location for f in findings}
    assert run_validation(spec_dir)[1]  # the rules do not raise either


@needs_user
@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS", "REQ_RULE_FILE_PLACEMENT")
def test_validation_skips_a_stories_dir_it_cannot_list(make_spec, locked):
    spec_dir = make_spec(MINIMAL)
    locked(spec_dir / "stories", 0)
    findings = run_validation(spec_dir)[1]
    on_stories = [f for f in findings if f.location.path == spec_dir / "stories"]
    assert [f.rule for f in on_stories] == ["encoding"]


@needs_user
@pytest.mark.verifies(
    "REQ_LOAD_ERRORS_AS_FINDINGS", "REQ_RULE_FILE_PLACEMENT", "REQ_RULE_DESIGN_PLACEMENT"
)
@pytest.mark.parametrize("where", ["spec/stories", "docs/design"])
def test_validation_survives_a_dir_listable_but_not_searchable(make_spec, locked, where):
    files = {**MINIMAL, "../docs/design/ARCH_A.yaml": design("DESIGN_A", "ARCH_A")}
    spec_dir = make_spec(files)
    target = spec_dir.parent / where
    locked(target, 0o644)
    findings = run_validation(spec_dir)[1]
    assert findings and any(str(target) in str(f.location.path) for f in findings)


def _only(findings, rule, severity, where):
    [f] = findings
    assert (f.rule, f.severity, f.location) == (rule, severity, where)


@pytest.mark.verifies("REQ_DESIGN_DIRECTORY", "STORY_RECORD_DESIGN")
def test_design_directory_edge_cases(make_spec):
    root = make_spec(MINIMAL).parent
    spec, findings = load_spec(root / "spec")
    assert findings == [] and not [o for o in spec.objects if o.obj.type == "arch"]

    design_dir = root / "docs/design"
    for broken in ("file", "link"):
        make_spec(MINIMAL)
        (root / "docs").mkdir()
        if broken == "file":
            design_dir.write_text("x", encoding="utf-8")
        else:
            design_dir.symlink_to("nowhere")
        spec, findings = load_spec(root / "spec")
        _only(findings, "unexpected-file", Severity.WARNING, Location(design_dir))
        assert "not a directory" in findings[0].message and "ARCH_A" not in spec.index()

    spec, findings = load_spec(make_spec({**MINIMAL, ARCH_FILE: "- id: [unclosed\n"}))
    _only(findings, "yaml-syntax", Severity.ERROR, Location(design_dir / "architecture.yaml", 2))
    assert "ARCH_A" not in spec.index()

    shaped = {**MINIMAL, ARCH_FILE: arch("ARCH_A", "[REQ_A]").replace("\n  ", "\n")[2:]}
    spec, findings = load_spec(make_spec(shaped))
    assert [f.rule for f in findings] == ["file-shape"] and "ARCH_A" not in spec.index()


@pytest.mark.verifies("REQ_DESIGN_DIRECTORY")
def test_spec_dir_dot(make_spec, monkeypatch):
    spec_dir = make_spec({**DESIGNED, "docs/design/architecture.yaml": arch("ARCH_C", "[REQ_A]")})
    monkeypatch.chdir(spec_dir)
    spec, findings = run_validation(Path("."))
    assert {"ARCH_A", "DESIGN_A"} <= set(spec.index())
    [f] = findings
    assert f.rule == "file-placement" and f.location == Location(
        spec_dir / "docs/design/architecture.yaml"
    )
    assert "spec/docs/design/architecture.yaml" in format_text(findings, spec.root)
    assert f.message.endswith("belongs in docs/design/architecture.yaml")


@pytest.mark.verifies("REQ_DESIGN_DIRECTORY")
def test_spec_dir_docs(tmp_path):
    docs = tmp_path / "p" / "docs"
    files = {**MINIMAL, "project.yaml": DEFAULT_PROJECT}
    files["design/architecture.yaml"] = arch("ARCH_A", "[REQ_A]")
    for name, text in files.items():
        (docs / name).parent.mkdir(parents=True, exist_ok=True)
        (docs / name).write_text(text, encoding="utf-8")
    spec, findings = run_validation(docs)
    assert findings == []
    assert [o.obj.id for o in spec.objects].count("ARCH_A") == 1


@pytest.mark.verifies("REQ_DESIGN_LOAD_ORDER", "REQ_RULE_UNIQUE_IDS")
def test_design_load_order(make_spec):
    root = make_spec(MINIMAL).parent
    arch_a = arch("ARCH_A", "[REQ_A]")

    def dups(files):
        spec_dir = make_spec({**MINIMAL, **files})
        return [f for f in run_validation(spec_dir)[1] if f.rule == "duplicate-id"]

    text = STORY_A + arch_a
    [dup] = dups({ARCH_FILE: arch_a, "stories/STORY_A.yaml": text})
    first = line_of(text, "- id: ARCH_A")
    assert dup.location == Location(root / "docs/design/architecture.yaml", 1)
    assert dup.message == f"duplicate ID; first at spec/stories/STORY_A.yaml:{first}"

    [dup] = dups(
        {
            "../docs/design/ARCH_A.yaml": design("DESIGN_X", "ARCH_A"),
            "../docs/design/ARCH_B.yaml": design("DESIGN_X", "ARCH_B"),
            ARCH_FILE: arch_a + arch("ARCH_B", "[REQ_A]"),
        }
    )
    assert dup.location == Location(root / "docs/design/ARCH_B.yaml", 1)
    assert "first at docs/design/ARCH_A.yaml:1" in dup.message

    [dup] = dups({ARCH_FILE: arch_a, "drafts/x.yaml": arch_a})
    assert dup.location == Location(root / "spec/drafts/x.yaml", 1)


@pytest.mark.verifies("REQ_DESIGN_UNLISTED_FILES")
def test_design_unlisted_files(make_spec):
    design_dir = make_spec(DESIGNED).parent / "docs/design"

    def judged(name, text):
        spec_dir = make_spec({**DESIGNED, f"../docs/design/{name}": text})
        return load_spec(spec_dir)

    _, findings = judged("old/notes.yaml", "- note: x\n")
    _only(findings, "unexpected-file", Severity.WARNING, Location(design_dir / "old"))

    _, findings = judged("notes.yaml", "- note: x\n")
    _only(findings, "unexpected-file", Severity.WARNING, Location(design_dir / "notes.yaml"))

    for name in ("ARCH_A.yml", "arch_a.yaml", "old/architecture.yaml"):
        text = arch("ARCH_C", "[REQ_A]") if "old" in name else design("DESIGN_B", "ARCH_A")
        spec, findings = judged(name, text)
        [m] = spec.misplaced_files
        assert findings == [] and m.path == design_dir / name
        assert m.first_type is (ObjectType.ARCH if "old" in name else ObjectType.DESIGN)

    for name in ("README.md", ".draft.yaml"):
        spec, findings = judged(name, design("DESIGN_B", "ARCH_A"))
        assert findings == [] and spec.misplaced_files == ()

    _, findings = judged("old/notes.yaml", "- id: [unclosed\n")
    assert [(f.rule, f.location.path) for f in findings if f.rule == "yaml-syntax"] == [
        ("yaml-syntax", design_dir / "old/notes.yaml")
    ]


@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS")
def test_left_out_keeps_design_links(make_spec):
    files = {
        **MINIMAL,
        ARCH_FILE: arch("ARCH_A", "[REQ_A]", status="bogus"),
        "../docs/design/ARCH_A.yaml": design("DESIGN_A", "ARCH_A", status="bogus"),
    }
    spec, _ = load_spec(make_spec(files))
    by_id = {lo.id: lo for lo in spec.left_out}
    assert by_id["ARCH_A"].satisfies == ("REQ_A",) and by_id["ARCH_A"].part_of is None
    assert by_id["DESIGN_A"].part_of == "ARCH_A" and by_id["DESIGN_A"].satisfies == ()


ACCEPTED = "[{given: g, when: w, then: t}]"


@pytest.mark.verifies("REQ_ARCH_OBJECTS", "REQ_DESIGN_OBJECTS")
def test_proposed_design_objects_with_acceptance_give_no_finding(make_spec):
    extra = {"status": "proposed_by_ai", "acceptance": ACCEPTED, "failure_cases": "[f]"}
    files = {
        **MINIMAL,
        ARCH_FILE: arch("ARCH_A", "[REQ_A]", **extra),
        "../docs/design/ARCH_A.yaml": design("DESIGN_A", "ARCH_A", **extra),
    }
    spec_dir = make_spec(files)
    assert run_validation(spec_dir)[1] == []
    spec, _ = load_spec(spec_dir)
    assert len(spec.index()["ARCH_A"].obj.acceptance) == 1


@pytest.mark.verifies("REQ_ARCH_OBJECTS")
def test_approved_component_may_satisfy_a_proposed_requirement(make_spec):
    spec_dir = make_spec({**DESIGNED, "stories/STORY_A.yaml": STORY_A})
    status = {o.obj.id: o.obj.status.value for o in load_spec(spec_dir)[0].objects}
    assert (status["ARCH_A"], status["REQ_A"]) == ("approved", "proposed_by_ai")
    assert run_validation(spec_dir)[1] == []


def _rules(findings, rule):
    return [f for f in findings if f.rule == rule]


@pytest.mark.verifies("REQ_DESIGN_UNLISTED_FILES")
def test_misplaced_design_files_get_one_placement_error(make_spec):
    unit = design("DESIGN_B", "ARCH_A")
    for name in ("ARCH_A.yml", "arch_a.yaml"):
        spec_dir = make_spec({**DESIGNED, f"../docs/design/{name}": unit})
        findings = run_validation(spec_dir)[1]
        [placed] = _rules(findings, "file-placement")
        assert placed.location == Location(spec_dir.parent / "docs/design" / name)
        assert placed.message.endswith("belongs in docs/design/ARCH_A.yaml")
        assert not _rules(findings, "unexpected-file")

    nested = {**DESIGNED, "../docs/design/old/architecture.yaml": arch("ARCH_C", "[REQ_A]")}
    findings = run_validation(make_spec(nested))[1]
    [placed] = _rules(findings, "file-placement")
    assert placed.location.line is None and placed.message.endswith("docs/design/architecture.yaml")
    assert not [f for f in findings if f.severity is Severity.WARNING]

    notes = {**DESIGNED, "../docs/design/notes.yaml": "- note: x\n"}
    findings = run_validation(make_spec(notes))[1]
    assert [f.rule for f in findings] == ["unexpected-file"]
    assert findings[0].severity is Severity.WARNING


@pytest.mark.verifies("REQ_RULE_FILE_PLACEMENT")
def test_typed_unlisted_design_file_with_a_req_names_the_req_home(make_spec):
    files = {**DESIGNED, "../docs/design/notes.yaml": req("REQ_X", "STORY_A")}
    spec_dir = make_spec(files)
    [placed] = _rules(run_validation(spec_dir)[1], "file-placement")
    assert placed.location.path == spec_dir.parent / "docs/design/notes.yaml"
    assert placed.message.endswith("belongs in spec/stories/STORY_A.yaml")


@pytest.mark.verifies("REQ_SPEC_LAYOUT", "REQ_DESIGN_LOAD_ORDER")
def test_architecture_loads_before_the_unit_files(make_spec):
    both = {**DESIGNED, "../docs/design/ARCH_A.yaml": arch("ARCH_A", "[REQ_A]")}
    spec_dir = make_spec(both)
    [dup] = _rules(run_validation(spec_dir)[1], "duplicate-id")
    assert dup.location == Location(spec_dir.parent / "docs/design/ARCH_A.yaml", 1)
    assert dup.message == "duplicate ID; first at docs/design/architecture.yaml:1"


@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS")
def test_mistyped_design_objects_count_under_their_prefix(make_spec):
    files = {
        **MINIMAL,
        ARCH_FILE: arch("ARCH_A", "[REQ_A]", type="bogus"),
        "../docs/design/ARCH_A.yaml": design("DESIGN_A", "ARCH_A", type="bogus"),
    }
    findings = run_validation(make_spec(files))[1]
    assert sorted(f.object_id for f in _rules(findings, "schema")) == ["ARCH_A", "DESIGN_A"]
    assert not _rules(findings, "file-placement")
