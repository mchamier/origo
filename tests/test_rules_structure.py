"""Tests for the structural rules: unique IDs and file placement (Task 6)."""

import pytest
from support.specs import ARCH_FILE, DESIGNED, MINIMAL, arch, design, req, section, story

from origo.cli import main
from origo.findings import Location
from origo.validate import run_validation

STORY_A = MINIMAL["stories/STORY_A.yaml"]
VISION = MINIMAL["vision.md"]
ROLE_B = "- id: ROLE_B\n  type: role\n  title: B\n  status: approved\n"
QUESTION = "- id: OQ_A\n  type: open_question\n  title: Q\n  status: open\n"
ARCH_A_FILE = "../docs/design/ARCH_A.yaml"
TWO_ARCHS = arch("ARCH_A", "[REQ_A]") + arch("ARCH_B", "[REQ_A]")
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
    assert placed[0].message.endswith("belongs in spec/stories/STORY_B.yaml")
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
    "role in a story file": ({"stories/STORY_A.yaml": STORY_A + ROLE_B}, "spec/roles.yaml"),
    "vision object in roles.yaml": (
        {"roles.yaml": MINIMAL["roles.yaml"] + VISION_Y},
        "spec/vision.md",
    ),
    "story in questions.yaml": ({"questions.yaml": story("STORY_B")}, "spec/stories/STORY_B.yaml"),
    "story file without a story": ({"stories/STORY_B.yaml": ""}, None),
    "story in notes.yaml": ({"stories/notes.yaml": story("STORY_B")}, "spec/stories/STORY_B.yaml"),
    "req in the file of another story": (
        {
            "stories/STORY_A.yaml": STORY_A + req("REQ_B", "STORY_B"),
            "stories/STORY_B.yaml": story("STORY_B"),
        },
        "spec/stories/STORY_B.yaml",
    ),
    "test verifying a req of another file": (
        {"stories/STORY_B.yaml": story("STORY_B") + test_item("TEST_B", "[REQ_A]")},
        "spec/stories/STORY_A.yaml",
    ),
}


@pytest.mark.verifies("REQ_RULE_FILE_PLACEMENT")
@pytest.mark.parametrize("files, home", PLACEMENT_CASES.values(), ids=PLACEMENT_CASES)
def test_file_placement_errors(make_spec, files, home):
    _, findings = run(make_spec, {**MINIMAL, **files})
    placed = _placement(findings)
    assert len(placed) == 1
    if home is not None:
        assert placed[0].message.endswith(f"belongs in {home}")


@pytest.mark.verifies("REQ_RULE_FILE_PLACEMENT", "REQ_FINDING_FORMAT")
def test_story_files_hold_one_story(make_spec):
    own = {
        "stories/STORY_X.yaml": story("STORY_A") + req("REQ_A", "STORY_A") + req("REQ_B", "STORY_A")
    }
    spec_dir, findings = run(make_spec, {"vision.md": VISION, **own})
    [placed] = _placement(findings)
    assert placed.location == Location(spec_dir / "stories/STORY_X.yaml", 1)
    assert placed.object_id == "STORY_A"
    assert placed.message.endswith("belongs in spec/stories/STORY_A.yaml")

    text = STORY_A + story("STORY_B")
    spec_dir, findings = run(make_spec, {**MINIMAL, "stories/STORY_A.yaml": text})
    [placed] = _placement(findings)
    assert placed.object_id == "STORY_B"
    assert placed.message.endswith("belongs in spec/stories/STORY_B.yaml")
    assert placed.location.line == line_of(text, "- id: STORY_B")


UNLISTED = [
    ("STORY_B.yaml", story("STORY_B"), "spec/stories/STORY_B.yaml"),
    ("stories/STORY_B.yml", story("STORY_B"), "spec/stories/STORY_B.yaml"),
    ("drafts/STORY_X.yaml", story("STORY_X"), "spec/stories/STORY_X.yaml"),
    (
        "drafts/STORY_X.yaml",
        story("STORY_X").replace("\n  ", "\n")[2:],
        "spec/stories/STORY_X.yaml",
    ),
    ("extra.yaml", ROLE_B + story("STORY_B"), "spec/roles.yaml"),
    ("extra.yaml", "- type: banana\n  title: t\n", None),
    ("extra.yaml", story("STORY_X", type="stroy"), "spec/stories/STORY_X.yaml"),
    ("extra.yaml", req("REQ_B", "STORY_A"), "spec/stories/STORY_A.yaml"),
    ("extra.yaml", test_item("TEST_X", "[REQ_A, REQ_Z]"), "spec/stories/STORY_A.yaml"),
    ("extra.yaml", test_item("TEST_X", "[REQ_Z]"), "spec/stories/"),
]


@pytest.mark.verifies("REQ_RULE_FILE_PLACEMENT", "REQ_SPEC_LAYOUT", "REQ_FINDING_FORMAT")
@pytest.mark.parametrize("name, text, home", UNLISTED)
def test_unlisted_typed_files_give_one_placement_error(make_spec, name, text, home):
    spec_dir, findings = run(make_spec, {**MINIMAL, name: text})
    both = [f for f in findings if f.rule in ("file-placement", "unexpected-file")]
    assert [(f.rule, f.location) for f in both] == [("file-placement", Location(spec_dir / name))]
    if home:
        assert both[0].message.endswith(f"belongs in {home}")
    else:
        assert "belongs in" not in both[0].message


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
    assert [f.object_id for f in placed] == ["TEST_B"]
    assert placed[0].message.endswith(f"belongs in spec/{expect}")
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
    assert findings[1].message.endswith("belongs in spec/stories/STORY_A.yaml")


@pytest.mark.verifies("REQ_RULE_FILE_PLACEMENT", "REQ_RULE_UNIQUE_IDS", "REQ_FINDING_FORMAT")
def test_second_story_in_its_own_file_gives_duplicate_and_placement(make_spec):
    text = story("STORY_B") + story("STORY_B")
    spec_dir, findings = run(make_spec, {**MINIMAL, "stories/STORY_B.yaml": text})
    where = Location(spec_dir / "stories/STORY_B.yaml", 6)
    assert [(f.rule, f.location) for f in findings] == [
        ("duplicate-id", where),
        ("file-placement", where),
    ]


ARCH_ROOT = "docs/design/architecture.yaml"
DESIGN_ROOT = "docs/design/ARCH_A.yaml"
STORY_ROOT = "spec/stories/STORY_A.yaml"
DESIGN_UNIT = "- id: DESIGN_B"
ARCH_UNIT = "- id: ARCH_C"
DESIGN_CASES = {
    "arch in a story file": (
        {"stories/STORY_A.yaml": STORY_A + arch("ARCH_C", "[REQ_A]")},
        [("file-placement", STORY_ROOT, ARCH_UNIT, f"an arch belongs in {ARCH_ROOT}")],
    ),
    "arch in a design file": (
        {ARCH_A_FILE: design("DESIGN_A", "ARCH_A") + arch("ARCH_C", "[REQ_A]")},
        [("file-placement", DESIGN_ROOT, ARCH_UNIT, f"belongs in {ARCH_ROOT}")],
    ),
    "design in the file of another arch": (
        {ARCH_A_FILE: design("DESIGN_B", "ARCH_B"), ARCH_FILE: TWO_ARCHS},
        [("file-placement", DESIGN_ROOT, DESIGN_UNIT, "belongs in docs/design/ARCH_B.yaml")],
    ),
    "design of a missing arch in its file": (
        {ARCH_A_FILE: design("DESIGN_B", "ARCH_Z")},
        [("link-target", DESIGN_ROOT, DESIGN_UNIT, None)],
    ),
    "design of a req in a design file": (
        {ARCH_A_FILE: design("DESIGN_B", "REQ_A")},
        [("link-target", DESIGN_ROOT, DESIGN_UNIT, None)],
    ),
    "design of a missing arch in a story file": (
        {"stories/STORY_A.yaml": STORY_A + design("DESIGN_B", "ARCH_Z")},
        [
            ("link-target", STORY_ROOT, DESIGN_UNIT, None),
            ("file-placement", STORY_ROOT, DESIGN_UNIT, "belongs in docs/design/"),
        ],
    ),
    "design in a story file": (
        {"stories/STORY_A.yaml": STORY_A + design("DESIGN_B", "ARCH_A")},
        [("file-placement", STORY_ROOT, DESIGN_UNIT, f"belongs in {DESIGN_ROOT}")],
    ),
    "design in architecture.yaml": (
        {ARCH_FILE: arch("ARCH_A", "[REQ_A]") + design("DESIGN_B", "ARCH_A")},
        [("file-placement", ARCH_ROOT, DESIGN_UNIT, f"belongs in {DESIGN_ROOT}")],
    ),
    "design of a left-out arch": (
        {
            ARCH_FILE: arch("ARCH_A", "[REQ_A]") + arch("ARCH_B", "[REQ_A]", status="bogus"),
            "stories/STORY_A.yaml": STORY_A + design("DESIGN_B", "ARCH_B"),
        },
        [
            ("schema", ARCH_ROOT, "- id: ARCH_B", None),
            ("file-placement", STORY_ROOT, DESIGN_UNIT, "belongs in docs/design/ARCH_B.yaml"),
        ],
    ),
    "design in a typed unlisted file": (
        {"drafts/x.yaml": design("DESIGN_B", "ARCH_A")},
        [("file-placement", "spec/drafts/x.yaml", None, f"belongs in {DESIGN_ROOT}")],
    ),
    "question in a design file": (
        {ARCH_A_FILE: design("DESIGN_A", "ARCH_A") + QUESTION},
        [("file-placement", DESIGN_ROOT, "- id: OQ_A", "belongs in spec/questions.yaml")],
    ),
    "req in architecture.yaml": (
        {ARCH_FILE: arch("ARCH_A", "[REQ_A]") + req("REQ_B", "STORY_A")},
        [("file-placement", ARCH_ROOT, "- id: REQ_B", f"belongs in {STORY_ROOT}")],
    ),
    "empty design file": (
        {ARCH_A_FILE: ""},
        [("file-placement", DESIGN_ROOT, None, "the design file holds no design unit")],
    ),
    "design file that does not parse": (
        {ARCH_A_FILE: "- id: [unclosed\n"},
        [("yaml-syntax", DESIGN_ROOT, 2, None)],
    ),
    "design file with a top-level mapping": (
        {ARCH_A_FILE: design("DESIGN_A", "ARCH_A").replace("\n  ", "\n")[2:]},
        [("file-shape", DESIGN_ROOT, None, None)],
    ),
    "design with a bad status for another arch": (
        {ARCH_A_FILE: design("DESIGN_B", "ARCH_B", status="done"), ARCH_FILE: TWO_ARCHS},
        [
            ("schema", DESIGN_ROOT, DESIGN_UNIT, None),
            ("file-placement", DESIGN_ROOT, DESIGN_UNIT, "belongs in docs/design/ARCH_B.yaml"),
        ],
    ),
    "design of a list of arches": (
        {ARCH_A_FILE: design("DESIGN_B", "[ARCH_A, ARCH_B]"), ARCH_FILE: TWO_ARCHS},
        [("schema", DESIGN_ROOT, DESIGN_UNIT, None)],
    ),
}


def _line(text, first):
    if first is None:
        return 0
    return first if isinstance(first, int) else line_of(text, first)


def _key(spec_dir, finding):
    path = finding.location.path.relative_to(spec_dir.parent).as_posix()
    return (path, finding.location.line or 0, finding.rule)


@pytest.mark.verifies("REQ_RULE_DESIGN_PLACEMENT", "REQ_RULE_FILE_PLACEMENT")
@pytest.mark.parametrize("files, expected", DESIGN_CASES.values(), ids=DESIGN_CASES)
def test_design_placement(make_spec, files, expected):
    spec_dir, findings = run(make_spec, {**DESIGNED, **files})
    texts = {}
    for path in spec_dir.parent.glob("**/*.yaml"):
        texts[path.relative_to(spec_dir.parent).as_posix()] = path.read_text(encoding="utf-8")
    want = sorted(
        (path, _line(texts[path], first), rule, suffix) for rule, path, first, suffix in expected
    )
    found = sorted(findings, key=lambda f: _key(spec_dir, f))
    assert [_key(spec_dir, f) for f in found] == [w[:3] for w in want]
    for (_, _, _, suffix), finding in zip(want, found, strict=True):
        assert ".." not in finding.message
        assert suffix is None or finding.message.endswith(suffix)


@pytest.mark.verifies("REQ_RULE_DESIGN_PLACEMENT", "REQ_RULE_FILE_PLACEMENT")
def test_article_before_a_vowel_type(make_spec):
    files = {**DESIGNED, ARCH_A_FILE: design("DESIGN_A", "ARCH_A") + QUESTION}
    _, findings = run(make_spec, files)
    [placed] = [f for f in findings if f.rule == "file-placement"]
    assert placed.message.startswith("an open_question belongs in ")


@pytest.mark.verifies("REQ_RULE_DESIGN_PLACEMENT", "REQ_RULE_FILE_PLACEMENT")
def test_homes_named_from_the_project_root(make_spec, tmp_path, monkeypatch, capsys):
    files = {**DESIGNED, "roles.yaml": MINIMAL["roles.yaml"] + arch("ARCH_C", "[REQ_A]")}
    spec_dir = make_spec(files)
    monkeypatch.chdir(tmp_path)
    assert main(["validate", str(spec_dir)]) == 1
    out = capsys.readouterr().out
    assert "belongs in docs/design/architecture.yaml" in out and ".." not in out
