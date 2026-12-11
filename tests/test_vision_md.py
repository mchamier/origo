"""Tests for the vision.md parser, through the loader (Task 5)."""

import pytest
from support.specs import MINIMAL, section

from origo.findings import Location, format_text
from origo.model import SectionKind, Status, VisionSection
from origo.store import load_spec

BLOCK = "<!-- origo\nid: VISION_B\nkind: outcome\nstatus: proposed_by_ai\n-->\n"  # no heading


def load_vision(make_spec, text):  # a spec with only project.yaml and this vision.md
    return load_spec(make_spec({"vision.md": text}))


def ids(spec):
    return [o.obj.id for o in spec.objects]


def pairs(spec):
    return [(o.obj, o.location.line) for o in spec.objects]


def where(findings):
    return [(f.rule, f.location.line) for f in findings]


@pytest.mark.verifies("REQ_VISION_SECTIONS", "REQ_FINDING_FORMAT")
def test_section_loads_with_title_and_body(make_spec):
    text = (
        "## Rezerwacja wizyty ##\n\n<!-- origo\nid: VISION_BOOKING\nkind: outcome\n"
        "status: proposed_by_ai\n-->\n- Klient rezerwuje termin.\n- Dostaje potwierdzenie.\n\n"
        "## Dalej\n"
    )
    spec, findings = load_vision(make_spec, text)
    [loaded] = spec.objects
    assert findings == [] and isinstance(loaded.obj, VisionSection) and loaded.location.line == 1
    assert (loaded.obj.id, loaded.obj.title, loaded.obj.kind, loaded.obj.status) == (
        "VISION_BOOKING",
        "Rezerwacja wizyty",
        SectionKind.OUTCOME,
        Status.PROPOSED_BY_AI,
    )
    assert loaded.obj.body == "- Klient rezerwuje termin.\n- Dostaje potwierdzenie."


@pytest.mark.verifies("REQ_VISION_SECTIONS", "REQ_FINDING_FORMAT")
def test_vision_block_must_follow_heading(make_spec):
    text = section("VISION_A").replace("\n\n<!-- origo", "\n\nText first.\n<!-- origo")
    spec, findings = load_vision(make_spec, text)
    assert ids(spec) == [] and where(findings) == [("vision-block", 4)]


@pytest.mark.verifies("REQ_VISION_SECTIONS", "REQ_FINDING_FORMAT")
def test_two_blocks_under_one_heading(make_spec):
    spec, findings = load_vision(make_spec, section("VISION_A") + BLOCK)
    assert ids(spec) == ["VISION_A"] and where(findings) == [("vision-block", 8)]


@pytest.mark.verifies("REQ_VISION_SECTIONS", "REQ_FINDING_FORMAT")
def test_second_block_is_cut_out_of_the_body(make_spec):
    spec, findings = load_vision(make_spec, section("VISION_A") + "Before.\n" + BLOCK + "After.\n")
    assert where(findings) == [("vision-block", 9)] and ids(spec) == ["VISION_A"]
    assert spec.index()["VISION_A"].obj.body == "Before.\nAfter."


@pytest.mark.verifies("REQ_VISION_SECTIONS", "REQ_FINDING_FORMAT")
def test_unclosed_block(make_spec):
    spec, findings = load_vision(make_spec, section("VISION_A").removesuffix("-->\n"))
    assert ids(spec) == [] and where(findings) == [("vision-block", 3)]  # the opener's line


@pytest.mark.verifies("REQ_VISION_SECTIONS", "REQ_FINDING_FORMAT")
def test_missing_closer_before_the_next_section(make_spec):
    text = section("VISION_A").removesuffix("-->\n") + section("VISION_B")
    spec, findings = load_vision(make_spec, text)
    assert where(findings) == [("vision-block", 3)] and ids(spec) == ["VISION_B"]
    assert spec.index()["VISION_B"].location.line == 7


@pytest.mark.verifies("REQ_VISION_SECTIONS", "REQ_FINDING_FORMAT")
def test_arrow_inside_block(make_spec):
    text = section("VISION_A").replace("status:", "text -->\nstatus:") + section("VISION_B")
    spec, findings = load_vision(make_spec, text)
    assert where(findings) == [("vision-block", 6)] and ids(spec) == ["VISION_B"]


@pytest.mark.verifies("REQ_VISION_SECTIONS", "REQ_FINDING_FORMAT")
def test_arrow_inside_an_unclosed_block(make_spec):
    text = section("VISION_A").replace("-->\n", "text -->\n")  # no closing line at all
    spec, findings = load_vision(make_spec, text)
    assert where(findings) == [("vision-block", 3)] and ids(spec) == []


@pytest.mark.verifies("REQ_VISION_SECTIONS", "REQ_FINDING_FORMAT")
@pytest.mark.parametrize(
    "opener",
    [  # every example of the requirement, then surrounding space
        "<!--origo",
        "<!-- Origo",
        "<!-- ORIGO",
        "<!-- origo:",
        "<!-- origo -->",
        "<!--  origo",
        "  <!--origo \t",
    ],
)
def test_near_miss_opener(make_spec, opener):
    spec, findings = load_vision(make_spec, section("VISION_A").replace("<!-- origo", opener))
    # line 7 closes the comment, and "<!-- origo -->" closes its own
    assert ids(spec) == [] and where(findings) == [("vision-block", 3)]


@pytest.mark.verifies("REQ_VISION_SECTIONS", "REQ_FINDING_FORMAT")
def test_near_miss_opens_an_html_comment(make_spec):
    text = section("VISION_A") + "<!--origo\n## Hidden\n-->\nAfter.\n"
    spec, findings = load_vision(make_spec, text)
    assert where(findings) == [("vision-block", 8)] and ids(spec) == ["VISION_A"]
    assert spec.index()["VISION_A"].obj.body == "<!--origo\n## Hidden\n-->\nAfter."


@pytest.mark.verifies("REQ_VISION_SECTIONS", "REQ_FINDING_FORMAT")
@pytest.mark.parametrize("opener", [" <!-- origo", "<!-- origo"])
def test_no_break_space_makes_a_near_miss(make_spec, opener):
    spec, findings = load_vision(make_spec, section("VISION_A").replace("<!-- origo", opener))
    assert ids(spec) == [] and where(findings) == [("vision-block", 3)]


@pytest.mark.verifies("REQ_VISION_SECTIONS")
@pytest.mark.parametrize("hidden", [" <!-- origo", "<!-- origo"])
@pytest.mark.parametrize("closer", ["-->\n", ""])
def test_comment_hiding_a_no_break_space_opener_is_silent(make_spec, hidden, closer):
    text = section("VISION_A") + "<!-- note\n" + hidden + "\n" + closer
    spec, findings = load_vision(make_spec, text)
    assert findings == [] and ids(spec) == ["VISION_A"]


@pytest.mark.verifies("REQ_VISION_SECTIONS")
@pytest.mark.parametrize("comment", ["<!-- note -->", "<!-- see origo docs -->", "<!-- o r i g o"])
def test_comment_that_is_no_near_miss_gives_no_finding(make_spec, comment):
    spec, findings = load_vision(make_spec, section("VISION_A").replace("<!-- origo", comment))
    assert findings == [] and ids(spec) == []  # the heading has no block: structure


@pytest.mark.verifies("REQ_VISION_SECTIONS")
def test_near_miss_inside_a_fence_is_text(make_spec):
    spec, findings = load_vision(make_spec, "```\n<!--origo\n```\n" + section("VISION_A"))
    assert findings == [] and ids(spec) == ["VISION_A"]


@pytest.mark.verifies("REQ_VISION_SECTIONS")
def test_fences_and_yaml_comments_are_not_headings(make_spec):
    text = section("VISION_A").replace("id: VISION_A", "# a YAML comment\nid: VISION_A") + (
        "```\n## not a heading\n<!-- origo\n```\n~~~\n### nor this\n~~~\nEnd.\n"
    )
    spec, findings = load_vision(make_spec, text)
    assert findings == [] and ids(spec) == ["VISION_A"]
    assert spec.index()["VISION_A"].obj.body.endswith("### nor this\n~~~\nEnd.")


@pytest.mark.verifies("REQ_VISION_SECTIONS", "REQ_FINDING_FORMAT")
def test_setext_heading_is_no_section(make_spec):
    spec, findings = load_vision(make_spec, "Booking\n=======\n\n" + BLOCK)
    assert ids(spec) == [] and where(findings) == [("vision-block", 4)]  # under no heading


@pytest.mark.verifies("REQ_VISION_SECTIONS")
def test_heading_without_block_is_structure(make_spec):
    text = "# Vision\n\nIntro.\n\n## Outcomes\n\n" + section("VISION_A").replace("## ", "### ", 1)
    spec, findings = load_vision(make_spec, text)
    assert findings == [] and ids(spec) == ["VISION_A"]


@pytest.mark.verifies("REQ_VISION_SECTIONS")
def test_empty_body_is_valid(make_spec):
    spec, findings = load_vision(make_spec, section("VISION_A") + section("VISION_B"))
    assert findings == [] and spec.index()["VISION_A"].obj.body == ""


@pytest.mark.verifies("REQ_VISION_SECTIONS", "REQ_FINDING_FORMAT")
def test_bom_is_ignored(make_spec):
    spec, findings = load_vision(make_spec, "﻿" + section("VISION_A"))
    [loaded] = spec.objects
    assert findings == [] and (loaded.obj.title, loaded.location.line) == ("VISION_A", 1)


@pytest.mark.verifies("REQ_VISION_SECTIONS")
@pytest.mark.parametrize("lead", ["  ", "\t", " " * 8])  # at any indentation
def test_whitespace_around_markers_is_ignored(make_spec, lead):
    text = (
        section("VISION_A").replace("<!-- origo", lead + "<!-- origo \t").replace("-->", "\t-->  ")
    )
    spec, findings = load_vision(make_spec, text)
    assert findings == [] and ids(spec) == ["VISION_A"]


@pytest.mark.verifies("REQ_VISION_SECTIONS")
def test_fence_closes_only_with_its_own_character_and_length(make_spec):
    text = (
        "````\n" + section("VISION_A") + "```\n" + section("VISION_B") + "~~~~\n"
        + section("VISION_C") + "````\n" + section("VISION_D")
    )  # fmt: skip
    spec, findings = load_vision(make_spec, text)
    assert findings == [] and ids(spec) == ["VISION_D"]


@pytest.mark.verifies("REQ_VISION_SECTIONS")
def test_fence_info_strings(make_spec):
    text = "```markdown\n" + section("VISION_A") + "```\n```a```\n" + section("VISION_B")
    spec, findings = load_vision(make_spec, text)
    assert findings == [] and ids(spec) == ["VISION_B"]


@pytest.mark.verifies("REQ_VISION_SECTIONS")
def test_closing_fence_may_end_in_whitespace(make_spec):
    spec, findings = load_vision(make_spec, "```\n## x\n``` \t\n" + section("VISION_A"))
    assert findings == [] and ids(spec) == ["VISION_A"]


@pytest.mark.verifies("REQ_VISION_SECTIONS")
@pytest.mark.parametrize("heading", ["## C#", "##\tC#"])
def test_closing_hashes_need_whitespace(make_spec, heading):
    spec, findings = load_vision(make_spec, heading + "\n\n" + BLOCK)
    assert findings == [] and spec.index()["VISION_B"].obj.title == "C#"


@pytest.mark.verifies("REQ_VISION_SECTIONS")
def test_indented_hash_line_is_no_heading(make_spec):
    spec, findings = load_vision(make_spec, section("VISION_A") + "Body.\n    ## indented\nMore.\n")
    assert findings == [] and spec.index()["VISION_A"].obj.body == "Body.\n    ## indented\nMore."


@pytest.mark.verifies("REQ_VISION_SECTIONS")
def test_deeper_heading_stays_in_the_body(make_spec):
    text = (
        section("VISION_A").replace("## ", "### ", 1)
        + "Intro.\n#### Detail\nMore.\n"
        + section("VISION_B").replace("## ", "#### ", 1)
    )
    spec, findings = load_vision(make_spec, text)
    assert findings == [] and ids(spec) == ["VISION_A", "VISION_B"]
    assert spec.index()["VISION_A"].obj.body == "Intro.\n#### Detail\nMore."


@pytest.mark.verifies("REQ_VISION_SECTIONS", "REQ_FINDING_FORMAT")
def test_html_comment_hides_headings_and_sections(make_spec):
    text = section("VISION_A") + "<!-- old\n" + section("VISION_B") + "More.\n"
    spec, findings = load_vision(make_spec, text)
    assert where(findings) == [("vision-block", 8)] and ids(spec) == ["VISION_A"]
    assert spec.index()["VISION_A"].obj.body.endswith("-->\nMore.")


@pytest.mark.verifies("REQ_VISION_SECTIONS", "REQ_FINDING_FORMAT")
@pytest.mark.parametrize("closer", [True, False])
def test_html_comment_hiding_an_opener(make_spec, closer):
    hidden = section("VISION_B") if closer else section("VISION_B").removesuffix("-->\n")
    spec, findings = load_vision(make_spec, section("VISION_A") + "<!-- note\n" + hidden)
    assert where(findings) == [("vision-block", 8)] and ids(spec) == ["VISION_A"]


@pytest.mark.verifies("REQ_VISION_SECTIONS")
def test_html_comment_hiding_no_opener_is_silent(make_spec):
    text = section("VISION_A") + "<!-- note\nplain\n-->\n" + section("VISION_B")
    spec, findings = load_vision(make_spec, text)
    assert findings == [] and ids(spec) == ["VISION_A", "VISION_B"]


@pytest.mark.verifies("REQ_VISION_SECTIONS")
def test_one_line_comment_hides_nothing(make_spec):
    text = section("VISION_A") + "<!-- note -->\n" + section("VISION_B")
    spec, findings = load_vision(make_spec, text)
    assert findings == [] and ids(spec) == ["VISION_A", "VISION_B"]


@pytest.mark.verifies("REQ_VISION_SECTIONS", "REQ_FINDING_FORMAT")
@pytest.mark.parametrize("fence", ["```", "~~~"])
def test_unclosed_fence_hiding_an_opener(make_spec, fence):
    for text in (section("VISION_A"), section("VISION_A") + section("VISION_B")):
        spec, findings = load_vision(make_spec, fence + "\n" + text)
        assert ids(spec) == [] and where(findings) == [("vision-block", 1)]  # one, at the fence


@pytest.mark.verifies("REQ_VISION_SECTIONS")
def test_unclosed_fence_without_opener_is_silent(make_spec):
    spec, findings = load_vision(make_spec, section("VISION_A") + "```\n## not a heading\ncode\n")
    assert findings == [] and ids(spec) == ["VISION_A"]


@pytest.mark.verifies("REQ_VISION_SECTIONS", "REQ_FINDING_FORMAT")
@pytest.mark.parametrize("heading", ["##", "## ##"])
def test_empty_title_is_a_schema_error(make_spec, heading):
    spec, findings = load_vision(make_spec, heading + "\n\n" + BLOCK)
    assert ids(spec) == [] and where(findings) == [("schema", 1)]  # the heading line
    assert "title" in findings[0].message


@pytest.mark.verifies("REQ_VISION_SECTIONS", "REQ_FINDING_FORMAT")
@pytest.mark.parametrize("content", ["", "- a\n", "just text\n"])
def test_empty_list_or_scalar_block(make_spec, content):
    spec, findings = load_vision(make_spec, "## VISION_A\n\n<!-- origo\n" + content + "-->\n")
    assert ids(spec) == [] and where(findings) == [("schema", 1)]


@pytest.mark.verifies("REQ_VISION_SECTIONS")
@pytest.mark.parametrize(
    "old, new, rule",
    [
        ("id: VISION_A\n", "", "schema"),
        ("kind: outcome\n", "", "schema"),
        ("status: proposed_by_ai\n", "", "schema"),
        ("kind: outcome", "kind: goal", "schema"),
        ("status: proposed_by_ai", "status: open", "schema"),
        ("kind: outcome", "kind: outcome: x", "yaml-syntax"),
    ],
    ids=[
        "missing-id", "missing-kind", "missing-status", "kind-outside-set",
        "status-outside-set", "unparsable-yaml",
    ],
)  # fmt: skip
def test_bad_block_gives_schema_or_yaml_syntax(make_spec, old, new, rule):
    spec, findings = load_vision(make_spec, section("VISION_A").replace(old, new))
    assert ids(spec) == [] and [f.rule for f in findings] == [rule]


@pytest.mark.verifies("REQ_FINDING_FORMAT")
@pytest.mark.parametrize(
    "old, new, expected",
    [
        ("kind: outcome", "kind: goal", ("schema", 5)),
        ("status: proposed_by_ai", "status: open", ("schema", 6)),
        ("kind: outcome", "kind: outcome\ncolour: red", ("schema", 6)),
        ("kind: outcome", "kind: outcome: x", ("yaml-syntax", 5)),
    ],
    ids=["kind-outside-set", "status-outside-set", "unknown-key", "unparsable-yaml"],
)
def test_block_errors_point_at_their_own_line(make_spec, old, new, expected):
    spec, findings = load_vision(make_spec, section("VISION_A").replace(old, new))
    assert ids(spec) == [] and where(findings) == [expected]


@pytest.mark.verifies("REQ_ID_FORMAT", "REQ_FINDING_FORMAT")
def test_block_with_a_bad_id_is_rejected_at_its_line(make_spec):
    text = section("VISION_A").replace("id: VISION_A", "id: ROLE_X")
    spec, findings = load_vision(make_spec, text)
    assert ids(spec) == [] and where(findings) == [("schema", 4)]
    assert "prefix" in findings[0].message


@pytest.mark.verifies("REQ_FINDING_FORMAT")
def test_missing_key_points_at_the_heading_line(make_spec):
    no_kind = section("VISION_A").replace("kind: outcome\n", "")  # nothing in the block to point at
    spec_dir = make_spec({"vision.md": "Intro.\n\n" + no_kind})
    [f] = load_spec(spec_dir)[1]
    assert (f.rule, f.object_id) == ("schema", "VISION_A") and "kind" in f.message
    assert f.location == Location(spec_dir / "vision.md", 3)
    assert format_text([f], spec_dir.parent).startswith("spec/vision.md:3: error [schema] VISION_A")


@pytest.mark.verifies("REQ_PROVENANCE", "REQ_FINDING_FORMAT")
def test_draft_section_without_source_points_at_the_heading_line(make_spec):
    draft = section("VISION_A").replace("proposed_by_ai", "draft")
    spec_dir = make_spec({"vision.md": "Intro.\n\n" + draft})
    [f] = load_spec(spec_dir)[1]
    assert (f.rule, f.object_id) == ("schema", "VISION_A") and "source" in f.message
    assert f.location == Location(spec_dir / "vision.md", 3)


@pytest.mark.verifies("REQ_LOAD_ERRORS_AS_FINDINGS", "REQ_FINDING_FORMAT")
def test_malformed_block_is_a_finding(make_spec):
    text = MINIMAL["vision.md"] + section("VISION_Y").removesuffix("-->\n")  # appended, R-T5b
    spec_dir = make_spec({**MINIMAL, "vision.md": text})
    spec, findings = load_spec(spec_dir)
    assert [(f.rule, f.location) for f in findings] == [
        ("vision-block", Location(spec_dir / "vision.md", 10))  # the unclosed opener
    ]
    assert {"VISION_X", "REQ_A"} <= set(spec.index())


@pytest.mark.verifies("REQ_VISION_SECTIONS")
def test_body_keeps_its_first_line_indentation(make_spec):
    spec, findings = load_vision(make_spec, section("VISION_A") + "\n    indented\nText.\n")
    assert findings == [] and spec.index()["VISION_A"].obj.body == "    indented\nText."


@pytest.mark.verifies("REQ_VISION_SECTIONS", "REQ_FINDING_FORMAT")
@pytest.mark.parametrize("eol", ["\r\n", "\r"])
def test_crlf_and_cr_line_endings(make_spec, eol):
    text = section("VISION_A") + "Body.\n" + section("VISION_B")
    lf, lf_findings = load_vision(make_spec, text)
    other, findings = load_vision(make_spec, text.replace("\n", eol))
    assert findings == lf_findings == []
    assert pairs(other) == pairs(lf) and len(pairs(lf)) == 2
