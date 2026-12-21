"""Tests for the link and trace rules: link targets, parent cycles, implemented_by (Task 8)."""

import pytest
from support.specs import ARCH_FILE, MINIMAL, arch, design, req, section, story

from origo.findings import RULE_SEVERITY, Location
from origo.rules import RULES
from origo.validate import run_validation

STORY_A = MINIMAL["stories/STORY_A.yaml"]
VISION = MINIMAL["vision.md"]
SCREEN = "- id: SCREEN_X\n  type: screen\n  title: X\n  status: approved\n"
SCREEN_DONE = SCREEN.replace("approved", "done")
SCREENS = "screens.yaml"


def line_of(text, first_line):
    return text.splitlines().index(first_line) + 1


def only(findings, rule):
    return [f for f in findings if f.rule == rule]


def run(make_spec, files):
    spec_dir = make_spec(files)
    return spec_dir, run_validation(spec_dir)[1]


def pairs(findings, rule="link-target"):
    return [(f.object_id, f.message) for f in only(findings, rule)]


def question(*affects):
    return (
        "- id: OQ_Q\n  type: open_question\n  title: Q\n  status: open\n"
        f"  affects: [{', '.join(affects)}]\n"
    )


@pytest.mark.verifies(
    "REQ_RULE_LINK_TARGETS",
    "REQ_RULE_FILE_PLACEMENT",
    "STORY_VALIDATE_CHANGE",
    "REQ_FINDING_FORMAT",
)
def test_missing_parent_is_reported_at_the_req_line(make_spec):
    text = STORY_A + req("REQ_B", "STORY_NOPE")
    spec_dir, findings = run(make_spec, {**MINIMAL, "stories/STORY_A.yaml": text})
    [found] = findings
    assert found.rule == "link-target" and found.object_id == "REQ_B"
    assert found.message == "parent 'STORY_NOPE' does not exist"
    assert found.location == Location(
        spec_dir / "stories/STORY_A.yaml", line_of(text, "- id: REQ_B")
    )


@pytest.mark.verifies("REQ_RULE_LINK_TARGETS")
@pytest.mark.parametrize(
    "extra, story_changes, text",
    [
        ({SCREENS: SCREEN.replace("SCREEN_X", "SCREEN_CALENDAR")},
         {"actor": "SCREEN_CALENDAR"}, "actor must target role"),
        ({}, {"vision": "[VISION_X, ROLE_USER]"}, "vision must target vision"),
        ({"vision.md": VISION + section("VISION_Y", "context")},
         {"vision": "[VISION_X, VISION_Y]"}, "vision must cite an outcome section"),
        ({"vision.md": VISION + section("VISION_OUT_X", "out_of_scope")},
         {"vision": "[VISION_X, VISION_OUT_X]"}, "vision must cite an outcome section"),
        ({}, {"vision": "[VISION_X, VISION_NOPE]"}, "vision 'VISION_NOPE' does not exist"),
    ],
)  # fmt: skip
def test_link_target_errors(make_spec, extra, story_changes, text):
    files = {**MINIMAL, **extra, "stories/STORY_B.yaml": story("STORY_B", **story_changes)}
    _, findings = run(make_spec, files)
    [found] = only(findings, "link-target")
    assert found.object_id == "STORY_B" and text in found.message


@pytest.mark.verifies("REQ_RULE_LINK_TARGETS")
def test_req_parent_must_be_a_story_or_req(make_spec):
    text = STORY_A + req("REQ_B", "ROLE_USER")
    _, findings = run(make_spec, {**MINIMAL, "stories/STORY_A.yaml": text})
    [found] = only(findings, "link-target")
    assert found.object_id == "REQ_B" and "parent must target story or req" in found.message


@pytest.mark.verifies("REQ_RULE_LINK_TARGETS")
def test_affects_may_target_any_type(make_spec):
    questions = question("VISION_X", "VISION_C", "VISION_OUT", "ROLE_USER", "STORY_A", "REQ_A")
    vision = VISION + section("VISION_C", "context") + section("VISION_OUT", "out_of_scope")
    _, findings = run(make_spec, {**MINIMAL, "vision.md": vision, "questions.yaml": questions})
    assert only(findings, "link-target") == []


@pytest.mark.verifies("REQ_RULE_LINK_TARGETS")
def test_outcome_without_stories_gives_no_finding(make_spec):
    _, findings = run(make_spec, {**MINIMAL, "vision.md": VISION + section("VISION_Y")})
    assert findings == []


@pytest.mark.verifies("REQ_RULE_LINK_TARGETS")
def test_each_bad_link_value_is_a_finding(make_spec):
    changes = {"vision": "[VISION_X, VISION_NOPE, VISION_GONE]"}
    _, findings = run(make_spec, {**MINIMAL, "stories/STORY_B.yaml": story("STORY_B", **changes)})
    assert sorted(pairs(findings)) == [
        ("STORY_B", "vision 'VISION_GONE' does not exist"),
        ("STORY_B", "vision 'VISION_NOPE' does not exist"),
    ]


@pytest.mark.verifies("REQ_RULE_LINK_TARGETS", "REQ_LOAD_ERRORS_AS_FINDINGS")
@pytest.mark.parametrize(
    "extra, expected",
    [
        pytest.param(
            {
                "vision.md": VISION
                + section("VISION_Y").replace("proposed_by_ai", "done")
                + section("VISION_Z").replace("kind: outcome", "kind: outcome: x"),
                "stories/STORY_B.yaml": story("STORY_B", vision="[VISION_X, VISION_Y]"),
                "stories/STORY_C.yaml": story("STORY_C", vision="[VISION_X, VISION_Z]"),
            },
            [("STORY_C", "vision 'VISION_Z' does not exist")],
            id="sections-left-out",
        ),
        pytest.param(
            {
                "stories/STORY_A.yaml": STORY_A
                + req("REQ_B", "STORY_A", status="done")
                + req("REQ_C", "REQ_B")
            },
            [],
            id="parent-left-out",
        ),
        pytest.param(
            {
                SCREENS: SCREEN_DONE,
                "stories/STORY_B.yaml": story("STORY_B", actor="[SCREEN_X]"),
            },
            [],
            id="type-unchecked",
        ),
        pytest.param(
            {
                "vision.md": VISION
                + section("VISION_Y", "context").replace("proposed_by_ai", "done"),
                "stories/STORY_B.yaml": story("STORY_B", vision="[VISION_X, VISION_Y]"),
            },
            [],
            id="kind-unchecked",
        ),
    ],
)
def test_links_to_left_out_objects(make_spec, extra, expected):
    _, findings = run(make_spec, {**MINIMAL, **extra})
    assert pairs(findings) == expected


@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS", "REQ_RULE_LINK_TARGETS", "REQ_FINDING_FORMAT")
def test_affects_into_a_misplaced_file(make_spec):
    files = {
        **MINIMAL,
        "drafts/STORY_X.yaml": story("STORY_X"),
        "questions.yaml": question("STORY_X"),
    }
    spec_dir, findings = run(make_spec, files)
    assert [(f.rule, f.location) for f in findings] == [
        ("file-placement", Location(spec_dir / "drafts/STORY_X.yaml"))
    ]


@pytest.mark.verifies("REQ_RULE_PARENT_ACYCLIC", "REQ_FINDING_FORMAT")
@pytest.mark.parametrize(
    "reqs, names",
    [
        (req("REQ_B", "REQ_C") + req("REQ_C", "REQ_B"), ["REQ_B", "REQ_C"]),
        (req("REQ_B", "REQ_B"), ["REQ_B"]),
        (
            req("REQ_B", "REQ_C") + req("REQ_C", "REQ_D") + req("REQ_D", "REQ_B"),
            ["REQ_B", "REQ_C", "REQ_D"],
        ),
    ],
)
def test_parent_cycle_reported_once(make_spec, reqs, names):
    text = STORY_A + reqs
    spec_dir, findings = run(make_spec, {**MINIMAL, "stories/STORY_A.yaml": text})
    [found] = findings
    assert found.rule == "parent-cycle" and found.object_id == "REQ_B"
    assert found.location == Location(
        spec_dir / "stories/STORY_A.yaml", line_of(text, "- id: REQ_B")
    )
    assert all(name in found.message for name in names)


def cycle_story(*extra, first_status="approved"):
    return (
        story("STORY_A")
        + req("REQ_A", "REQ_C", status=first_status)
        + req("REQ_B", "REQ_A")
        + req("REQ_C", "REQ_B")
        + "".join(extra)
    )


@pytest.mark.verifies(
    "REQ_RULE_PARENT_ACYCLIC", "REQ_LOAD_ERRORS_AS_FINDINGS", "REQ_FINDING_FORMAT"
)
@pytest.mark.parametrize(
    "text, status, rules",
    [
        (cycle_story(), "approved", ["parent-cycle"]),
        (cycle_story(req("REQ_D", "REQ_B")), "approved", ["parent-cycle"]),
        (cycle_story(first_status="done"), "done", ["parent-cycle", "schema"]),
    ],
    ids=["cycle", "req-running-into-the-cycle", "smallest-id-left-out"],
)
def test_cycle_gives_one_finding_in_total(make_spec, text, status, rules):
    spec_dir = make_spec({"vision.md": section("VISION_X"), "stories/STORY_A.yaml": text})
    findings = run_validation(spec_dir)[1]
    assert [f.rule for f in findings] == rules
    line = line_of(text, "- id: REQ_A")
    assert {f.location for f in findings} == {Location(spec_dir / "stories/STORY_A.yaml", line)}
    [cycle] = only(findings, "parent-cycle")
    assert cycle.object_id == "REQ_A"
    assert all(name in cycle.message for name in ("REQ_A", "REQ_B", "REQ_C"))


@pytest.mark.verifies("REQ_RULE_IMPLEMENTED_BY_EXISTS", "REQ_FINDING_FORMAT")
@pytest.mark.parametrize(
    "value, ok",
    [
        ("src/x.py", True),
        ("src/x.py::f", True),
        ("src/missing.py", False),
        ("a1b2c3d", False),
        ("../outside.py", False),
        ("/etc/hosts", False),
    ],
)
def test_implemented_by(make_spec, value, ok):
    text = STORY_A + req("REQ_B", "STORY_A", implemented_by=f'["{value}"]')
    spec_dir = make_spec({**MINIMAL, "stories/STORY_A.yaml": text})
    (spec_dir.parent / "src").mkdir()
    (spec_dir.parent / "src/x.py").write_text("")
    (spec_dir.parent.parent / "outside.py").write_text("")
    findings = run_validation(spec_dir)[1]
    if ok:
        assert findings == []
        return
    [found] = findings
    assert (found.rule, found.object_id) == ("implemented-by", "REQ_B")
    assert value in found.message
    assert found.location.line == line_of(text, "- id: REQ_B")


@pytest.mark.verifies("REQ_RULE_IMPLEMENTED_BY_EXISTS", "REQ_FINDING_FORMAT", "REQ_STRICT_FIELDS")
def test_unquoted_digit_reference_is_a_schema_error(make_spec):
    text = STORY_A + req("REQ_B", "STORY_A", implemented_by="[1234567]")
    findings = run_validation(make_spec({**MINIMAL, "stories/STORY_A.yaml": text}))[1]
    [found] = findings
    assert (found.rule, found.object_id) == ("schema", "REQ_B")


@pytest.mark.verifies("REQ_FINDING_FORMAT")
def test_rules_are_registered():
    assert sorted(r.id for r in RULES) == [
        "code-ahead-of-design",
        "code-outside-component",
        "duplicate-id",
        "file-placement",
        "implemented-by",
        "link-target",
        "location-overlap",
        "location-path",
        "marker-target",
        "parent-cycle",
        "uses-self",
    ]
    assert all(r.id in RULE_SEVERITY for r in RULES)


@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS", "REQ_RULE_IMPLEMENTED_BY_EXISTS")
@pytest.mark.parametrize("value", ["loop", "src\\0x"])
def test_unresolvable_implemented_by_is_a_finding(make_spec, value):
    text = STORY_A + req("REQ_B", "STORY_A", implemented_by=f'["{value}"]')
    spec_dir = make_spec({**MINIMAL, "stories/STORY_A.yaml": text})
    (spec_dir.parent / "loop").symlink_to("loop")
    findings = run_validation(spec_dir)[1]
    [found] = [f for f in findings if f.rule == "implemented-by"]
    assert found.object_id == "REQ_B"
    assert "cannot be resolved" in found.message
    assert any(f.severity.value == "error" for f in findings)


TEST_VERIFIES_ARCH = (
    "- id: TEST_A\n  type: test\n  title: T\n  status: approved\n  verifies: [ARCH_A]\n"
)


@pytest.mark.verifies("REQ_DESIGN_LINKS", "REQ_RULE_LINK_TARGETS")
@pytest.mark.parametrize(
    "extra, expected",
    [
        (arch("ARCH_A", "[STORY_A]"), ("ARCH_A", "satisfies must target req")),
        (
            arch("ARCH_A", "[REQ_A]") + design("DESIGN_A", "REQ_A"),
            ("DESIGN_A", "part_of must target arch"),
        ),
        (design("DESIGN_A", "ARCH_Z"), ("DESIGN_A", "part_of 'ARCH_Z' does not exist")),
        (
            arch("ARCH_A", "[REQ_A]") + TEST_VERIFIES_ARCH,
            ("TEST_A", "verifies must target story or req"),
        ),
    ],
)
def test_design_link_targets(make_spec, extra, expected):
    _, findings = run(make_spec, {**MINIMAL, "stories/STORY_A.yaml": STORY_A + extra})
    assert pairs(findings) == [expected]


@pytest.mark.verifies("REQ_DESIGN_LINKS", "REQ_RULE_LINK_TARGETS")
def test_valid_design_links_have_no_link_target_finding(make_spec):
    extra = arch("ARCH_A", "[REQ_A]") + design("DESIGN_A", "ARCH_A")
    _, findings = run(make_spec, {**MINIMAL, "stories/STORY_A.yaml": STORY_A + extra})
    assert pairs(findings) == []


@pytest.mark.verifies("REQ_DESIGN_LINKS")
@pytest.mark.parametrize(
    "uses, extra, expected",
    [
        ("[REQ_A]", "", [("ARCH_A", "uses must target arch")]),
        ("[ARCH_NOPE]", "", [("ARCH_A", "uses 'ARCH_NOPE' does not exist")]),
        ("[ARCH_B]", arch("ARCH_B", "[REQ_A]"), []),
    ],
)
def test_uses_targets_a_component(make_spec, uses, extra, expected):
    files = {
        **MINIMAL,
        "stories/STORY_A.yaml": STORY_A,
        ARCH_FILE: arch("ARCH_A", "[REQ_A]", uses=uses) + extra,
    }
    _, findings = run(make_spec, files)
    assert pairs(findings) == expected
