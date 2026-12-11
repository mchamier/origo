"""Tests for the structural rules: unique IDs and file placement (Task 6)."""

import pytest
from support.specs import MINIMAL, req, section, story

from origo.findings import Location
from origo.validate import run_validation

STORY_A = MINIMAL["stories/STORY_A.yaml"]
VISION = MINIMAL["vision.md"]
ROLE_B = "- id: ROLE_B\n  type: role\n  title: B\n  status: approved\n"
VISION_Y = "- id: VISION_Y\n  type: vision\n  title: Y\n  kind: outcome\n  status: approved\n"


def test_item(sid, verifies, **changes):
    fields = {"id": sid, "type": "test", "title": "T", "verifies": verifies, "status": "approved"}
    return "".join(
        ("- " if i == 0 else "  ") + f"{k}: {v}\n"
        for i, (k, v) in enumerate((fields | changes).items())
    )


test_item.__test__ = False  # a helper, not a test


def line_of(text, first_line):
    return text.splitlines().index(first_line) + 1


def only(findings, rule):
    return [f for f in findings if f.rule == rule]


def run(make_spec, files):
    spec_dir = make_spec(files)
    return spec_dir, run_validation(spec_dir)[1]


@pytest.mark.verifies("REQ_RULE_UNIQUE_IDS", "REQ_FINDING_FORMAT")
def test_duplicate_id_reported_at_second_occurrence(make_spec):
    files = {**MINIMAL, "stories/STORY_B.yaml": story("STORY_B") + req("REQ_A", "STORY_B")}
    spec_dir, findings = run(make_spec, files)
    [dup] = only(findings, "duplicate-id")
    assert dup.location == Location(spec_dir / "stories/STORY_B.yaml", 6)
    first = line_of(STORY_A, "- id: REQ_A")
    assert dup.object_id == "REQ_A"
    assert f"first at spec/stories/STORY_A.yaml:{first}" in dup.message


@pytest.mark.verifies("REQ_RULE_UNIQUE_IDS", "REQ_FINDING_FORMAT")
def test_duplicate_section_id_reported_at_second_heading(make_spec):
    spec_dir, findings = run(make_spec, {**MINIMAL, "vision.md": VISION + section("VISION_X")})
    assert [f.location for f in only(findings, "duplicate-id")] == [
        Location(spec_dir / "vision.md", 8)
    ]


@pytest.mark.verifies("REQ_RULE_UNIQUE_IDS", "REQ_FINDING_FORMAT")
def test_duplicate_names_the_first(make_spec):
    extra = req("REQ_A", "STORY_A") * 2
    _, findings = run(make_spec, {**MINIMAL, "stories/STORY_A.yaml": STORY_A + extra})
    first = line_of(STORY_A, "- id: REQ_A")
    dups = only(findings, "duplicate-id")
    assert [f.location.line for f in dups] == [first + 5, first + 10]
    assert all(f"first at spec/stories/STORY_A.yaml:{first}" in f.message for f in dups)


@pytest.mark.verifies("REQ_RULE_UNIQUE_IDS", "REQ_RULE_FILE_PLACEMENT", "REQ_FINDING_FORMAT")
def test_copy_in_an_unlisted_file(make_spec):
    files = {
        **MINIMAL,
        "stories/STORY_X.yaml": story("STORY_X"),
        "drafts/STORY_X.yaml": story("STORY_X"),
    }
    spec_dir, findings = run(make_spec, files)
    drafts = spec_dir / "drafts/STORY_X.yaml"
    [placed] = only(findings, "file-placement")
    [dup] = only(findings, "duplicate-id")
    assert placed.location == Location(drafts)
    assert dup.location == Location(drafts, 1) and "spec/stories/STORY_X.yaml:1" in dup.message
    assert len(findings) == 2


@pytest.mark.verifies(
    "REQ_RULE_UNIQUE_IDS",
    "REQ_RULE_FILE_PLACEMENT",
    "REQ_LOAD_ERRORS_AS_FINDINGS",
    "REQ_FINDING_FORMAT",
)
def test_left_out_story_keeps_its_id(make_spec):
    text = story("STORY_B", status="done") + story("STORY_B")
    _, findings = run(make_spec, {**MINIMAL, "stories/STORY_B.yaml": text})
    [dup] = only(findings, "duplicate-id")
    assert dup.location.line == 6
    placed = _placement(findings)
    assert [(f.object_id, f.location.line) for f in placed] == [("STORY_B", 6)]
    assert "stories/STORY_B.yaml" in placed[0].message
    assert [f.rule for f in findings] == ["schema", "duplicate-id", "file-placement"]


@pytest.mark.verifies("REQ_RULE_UNIQUE_IDS", "REQ_RULE_FILE_PLACEMENT")
def test_chains_resolve_to_the_first_occurrence(make_spec):
    files = {
        **MINIMAL,
        "stories/STORY_B.yaml": story("STORY_B") + req("REQ_A", "STORY_B"),
        "stories/STORY_A.yaml": STORY_A + req("REQ_C", "REQ_A"),
    }
    spec_dir, findings = run(make_spec, files)
    assert [(f.rule, f.location.path) for f in findings] == [
        ("duplicate-id", spec_dir / "stories/STORY_B.yaml")
    ]


def _placement(findings):
    return only(findings, "file-placement")


PLACEMENT_CASES = {
    "role in a story file": ({"stories/STORY_A.yaml": STORY_A + ROLE_B}, "roles.yaml"),
    "vision object in roles.yaml": (
        {"roles.yaml": MINIMAL["roles.yaml"] + VISION_Y},
        "vision.md",
    ),
    "story in questions.yaml": ({"questions.yaml": story("STORY_B")}, "stories/STORY_B.yaml"),
    "story file without a story": ({"stories/STORY_B.yaml": ""}, None),
    "story in notes.yaml": ({"stories/notes.yaml": story("STORY_B")}, "stories/STORY_B.yaml"),
    "req in the file of another story": (
        {
            "stories/STORY_A.yaml": STORY_A + req("REQ_B", "STORY_B"),
            "stories/STORY_B.yaml": story("STORY_B"),
        },
        "stories/STORY_B.yaml",
    ),
    "test verifying a req of another file": (
        {"stories/STORY_B.yaml": story("STORY_B") + test_item("TEST_B", "[REQ_A]")},
        "stories/STORY_A.yaml",
    ),
}


@pytest.mark.verifies("REQ_RULE_FILE_PLACEMENT")
@pytest.mark.parametrize("files, home", PLACEMENT_CASES.values(), ids=PLACEMENT_CASES)
def test_file_placement_errors(make_spec, files, home):
    _, findings = run(make_spec, {**MINIMAL, **files})
    placed = _placement(findings)
    assert len(placed) == 1
    if home is not None:
        assert home in placed[0].message


@pytest.mark.verifies("REQ_RULE_FILE_PLACEMENT", "REQ_FINDING_FORMAT")
def test_story_files_hold_one_story(make_spec):
    own = {
        "stories/STORY_X.yaml": story("STORY_A") + req("REQ_A", "STORY_A") + req("REQ_B", "STORY_A")
    }
    spec_dir, findings = run(make_spec, {"vision.md": VISION, **own})
    [placed] = _placement(findings)
    assert placed.location == Location(spec_dir / "stories/STORY_X.yaml", 1)
    assert placed.object_id == "STORY_A" and "stories/STORY_A.yaml" in placed.message

    text = STORY_A + story("STORY_B")
    spec_dir, findings = run(make_spec, {**MINIMAL, "stories/STORY_A.yaml": text})
    [placed] = _placement(findings)
    assert placed.object_id == "STORY_B" and "stories/STORY_B.yaml" in placed.message
    assert placed.location.line == line_of(text, "- id: STORY_B")


UNLISTED = [
    ("STORY_B.yaml", story("STORY_B"), "stories/STORY_B.yaml"),
    ("stories/STORY_B.yml", story("STORY_B"), "stories/STORY_B.yaml"),
    ("drafts/STORY_X.yaml", story("STORY_X"), "stories/STORY_X.yaml"),
    ("drafts/STORY_X.yaml", story("STORY_X").replace("\n  ", "\n")[2:], "stories/STORY_X.yaml"),
    ("extra.yaml", ROLE_B + story("STORY_B"), "roles.yaml"),
    ("extra.yaml", "- type: banana\n  title: t\n", None),
    ("extra.yaml", story("STORY_X", type="stroy"), "stories/STORY_X.yaml"),
    ("extra.yaml", req("REQ_B", "STORY_A"), "stories/STORY_A.yaml"),
    ("extra.yaml", test_item("TEST_X", "[REQ_A, REQ_Z]"), "stories/STORY_A.yaml"),
    ("extra.yaml", test_item("TEST_X", "[REQ_Z]"), "stories/"),
]


@pytest.mark.verifies("REQ_RULE_FILE_PLACEMENT", "REQ_SPEC_LAYOUT", "REQ_FINDING_FORMAT")
@pytest.mark.parametrize("name, text, home", UNLISTED)
def test_unlisted_typed_files_give_one_placement_error(make_spec, name, text, home):
    spec_dir, findings = run(make_spec, {**MINIMAL, name: text})
    both = [f for f in findings if f.rule in ("file-placement", "unexpected-file")]
    assert [(f.rule, f.location) for f in both] == [("file-placement", Location(spec_dir / name))]
    assert (home in both[0].message) if home else ("belongs in" not in both[0].message)
    if home == "stories/":
        assert both[0].message.endswith("stories/")


@pytest.mark.verifies("REQ_RULE_FILE_PLACEMENT")
def test_dot_names_are_ignored(make_spec):
    files = {
        **MINIMAL,
        "stories/.STORY_B.yaml": story("STORY_B"),
        ".drafts/STORY_X.yaml": story("STORY_X"),
    }
    _, findings = run(make_spec, files)
    assert findings == []


@pytest.mark.verifies("REQ_SPEC_LAYOUT", "REQ_RULE_FILE_PLACEMENT")
def test_nested_directories_are_judged_from_the_top(make_spec):
    files = {**MINIMAL, "a/b/notes.yaml": "- x\n", "a/c/STORY_X.yaml": story("STORY_X")}
    spec_dir, findings = run(make_spec, files)
    assert [(f.rule, f.location) for f in findings] == [
        ("file-placement", Location(spec_dir / "a/c/STORY_X.yaml"))
    ]


@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS", "REQ_RULE_FILE_PLACEMENT")
def test_left_out_story_still_fills_its_file(make_spec):
    files = {**MINIMAL, "stories/STORY_B.yaml": story("STORY_B", status="done")}
    _, findings = run(make_spec, files)
    assert [(f.rule, f.object_id) for f in findings] == [("schema", "STORY_B")]


@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS", "REQ_RULE_FILE_PLACEMENT")
@pytest.mark.parametrize("parent, change", [("STORY_A", {"status": "done"}), ("[STORY_A]", {})])
def test_chain_through_a_left_out_req(make_spec, parent, change):
    text = STORY_A + req("REQ_B", parent, **change) + req("REQ_C", "REQ_B")
    _, findings = run(make_spec, {**MINIMAL, "stories/STORY_A.yaml": text})
    assert [(f.rule, f.object_id) for f in findings] == [("schema", "REQ_B")]


@pytest.mark.verifies(
    "STORY_STORE_TYPED_SPEC", "REQ_LOAD_ERRORS_AS_FINDINGS", "REQ_RULE_FILE_PLACEMENT"
)
def test_type_typo_in_a_story_file(make_spec):
    files = {
        **MINIMAL,
        "stories/STORY_S.yaml": story("STORY_S", type="stroy") + req("REQ_S", "STORY_S"),
    }
    _, findings = run(make_spec, files)
    assert [(f.rule, f.object_id) for f in findings] == [("schema", "STORY_S")]


@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS", "REQ_RULE_FILE_PLACEMENT")
def test_unreadable_story_file_gives_only_encoding(make_spec):
    files = {**MINIMAL, "stories/STORY_B.yaml": ""}
    spec_dir = make_spec(files)
    (spec_dir / "stories/STORY_B.yaml").write_bytes(b"\xff\n")
    [only_finding] = run_validation(spec_dir)[1]
    assert only_finding.rule == "encoding"
    assert only_finding.location.path == spec_dir / "stories/STORY_B.yaml"


@pytest.mark.verifies("REQ_RULE_FILE_PLACEMENT")
def test_test_home_is_any_target(make_spec):
    for targets in ("[REQ_A, REQ_B]", "[REQ_B, REQ_A]"):
        files = {
            **MINIMAL,
            "stories/STORY_B.yaml": story("STORY_B") + req("REQ_B", "STORY_B"),
            "stories/STORY_A.yaml": STORY_A + test_item("TEST_A", targets),
        }
        _, findings = run(make_spec, files)
        assert _placement(findings) == []


@pytest.mark.verifies("REQ_RULE_FILE_PLACEMENT")
@pytest.mark.parametrize(
    "text",
    [
        req("REQ_B", "STORY_NOPE"),
        req("REQ_B", "ROLE_USER"),
        req("REQ_B", "REQ_C") + req("REQ_C", "REQ_B"),
    ],
    ids=["missing", "wrong type", "cycle"],
)
def test_chain_to_no_story_gives_no_placement_error(make_spec, text):
    _, findings = run(make_spec, {**MINIMAL, "stories/STORY_A.yaml": STORY_A + text})
    assert _placement(findings) == []


@pytest.mark.verifies("REQ_RULE_FILE_PLACEMENT")
@pytest.mark.parametrize(
    "test_text, expect",
    [
        (test_item("TEST_B", "[REQ_NOPE, REQ_B]"), "stories/STORY_B.yaml"),
        (test_item("TEST_B", "[REQ_NOPE]"), None),
        (test_item("TEST_B", "REQ_B", status="done"), "stories/STORY_B.yaml"),
    ],
)
def test_test_with_several_targets(make_spec, test_text, expect):
    files = {
        **MINIMAL,
        "stories/STORY_A.yaml": STORY_A + test_text,
        "stories/STORY_B.yaml": story("STORY_B") + req("REQ_B", "STORY_B"),
    }
    _, findings = run(make_spec, files)
    placed = _placement(findings)
    if expect is None:
        assert placed == []
        return
    assert [f.object_id for f in placed] == ["TEST_B"] and expect in placed[0].message
    assert [f.rule for f in findings if f.rule == "schema"] == (
        ["schema"] if "done" in test_text else []
    )


@pytest.mark.verifies("REQ_RULE_FILE_PLACEMENT")
def test_chain_into_a_misplaced_story(make_spec):
    files = {
        **MINIMAL,
        "drafts/STORY_X.yaml": story("STORY_X"),
        "stories/STORY_A.yaml": STORY_A + req("REQ_B", "STORY_X"),
    }
    spec_dir, findings = run(make_spec, files)
    assert [(f.rule, f.location.path) for f in findings] == [
        ("file-placement", spec_dir / "drafts/STORY_X.yaml")
    ]


@pytest.mark.verifies("REQ_RULE_FILE_PLACEMENT", "REQ_RULE_UNIQUE_IDS", "REQ_FINDING_FORMAT")
def test_copy_of_a_story_in_another_story_file(make_spec):
    files = {**MINIMAL, "stories/STORY_Z.yaml": story("STORY_A")}
    spec_dir, findings = run(make_spec, files)
    where = Location(spec_dir / "stories/STORY_Z.yaml", 1)
    assert [(f.rule, f.location, f.object_id) for f in findings] == [
        ("duplicate-id", where, "STORY_A"),
        ("file-placement", where, "STORY_A"),
    ]
    assert "stories/STORY_A.yaml" in findings[1].message


@pytest.mark.verifies("REQ_RULE_FILE_PLACEMENT", "REQ_RULE_UNIQUE_IDS", "REQ_FINDING_FORMAT")
def test_second_story_in_its_own_file_gives_duplicate_and_placement(make_spec):
    text = story("STORY_B") + story("STORY_B")
    spec_dir, findings = run(make_spec, {**MINIMAL, "stories/STORY_B.yaml": text})
    where = Location(spec_dir / "stories/STORY_B.yaml", 6)
    assert [(f.rule, f.location) for f in findings] == [
        ("duplicate-id", where),
        ("file-placement", where),
    ]
