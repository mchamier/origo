"""Tests for the needs.json export, without Sphinx."""

import json

import pytest
from support.browse import MINIMAL_ACTOR, write_browse
from support.specs import marker, write_marked

from origo.model import LINK_FIELDS, MARKER_FIELDS, parse_object
from origo.needs_export import dumps_needs_json, literal, need_of, to_needs_json
from origo.sphinx_config import CORE_FIELDS, option_types
from origo.store import load_spec


def browse_needs(tmp_path):
    spec, _ = load_spec(write_browse(tmp_path))
    return spec, to_needs_json(spec)["versions"]["0"]["needs"]


@pytest.mark.verifies("REQ_COMPILE_NEEDS_JSON")
def test_four_needs(make_spec):
    spec, _ = load_spec(make_spec(MINIMAL_ACTOR))
    data = to_needs_json(spec)
    assert set(data) == {"project", "current_version", "versions"}
    assert data["project"] == "demo"
    assert data["current_version"] == "0"
    assert list(data["versions"]) == ["0"]
    assert set(data["versions"]["0"]) == {"needs"}
    needs = data["versions"]["0"]["needs"]
    assert set(needs) == {"VISION_X", "ROLE_USER", "STORY_A", "REQ_A"}
    assert needs["REQ_A"]["parent"] == ["STORY_A"]
    assert needs["STORY_A"]["vision"] == ["VISION_X"]
    assert needs["STORY_A"]["actor"] == ["ROLE_USER"]


@pytest.mark.verifies("REQ_COMPILE_NEEDS_JSON")
def test_section_and_citing_story(tmp_path):
    spec, needs = browse_needs(tmp_path)
    section = spec.index()["VISION_DEMO"].obj
    need = needs["VISION_DEMO"]
    assert need["type"] == "vision"
    assert need["title"] == section.title == "Demo outcome – zażółć"
    assert need["kind"] == "outcome"
    assert need["source"] == "Marcin, *demo*"
    assert need["content"] == literal(section.body)
    assert need["content"].startswith("::\n\n    ")
    story = needs["STORY_BOOKING"]
    assert story["vision"] == ["VISION_DEMO"]
    assert story["significance"] == "must"
    assert story["want"] == "to book *a* `slot` _now_ |x| \\ fast"
    assert story["so_that"] == "I keep my day"


@pytest.mark.verifies("REQ_COMPILE_NEEDS_JSON")
def test_bodies_hold_every_part(tmp_path):
    _, needs = browse_needs(tmp_path)
    content = needs["REQ_NO_DOUBLE_BOOKING"]["content"]
    for text in (
        "*bold* `code` _under_ |pipe| \\ backslash",
        ".. note:: not a directive",
        "- not a bullet",
        "1. not a list",
        "ends in::",
        "two clients",
        "both book one slot",
        "the second is refused",
        "a refused booking is not saved",
    ):
        assert text in content
    question = needs["OQ_PAYMENTS"]["content"]
    for text in (
        "Pay on site.",
        "Pay online",
        "Pay by invoice",
        "The shop has no card reader yet.",
    ):
        assert text in question


@pytest.mark.verifies("REQ_COMPILE_NEEDS_JSON", "REQ_SPHINX_CONFIG_FROM_MODEL")
def test_need_keys_and_json_types(tmp_path):
    _, needs = browse_needs(tmp_path)
    options = option_types()
    allowed = {*CORE_FIELDS, "content", *LINK_FIELDS, *options, *MARKER_FIELDS.values()}
    assert "description" not in allowed
    arrays = {k for k, v in options.items() if v == "array"} | set(MARKER_FIELDS.values())
    for need in needs.values():
        assert set(need) <= allowed
        for key, value in need.items():
            if key in LINK_FIELDS or key in arrays:
                assert isinstance(value, list)
                assert all(isinstance(item, str) for item in value)
            else:
                assert isinstance(value, str)
    assert needs["REQ_NO_DOUBLE_BOOKING"]["implemented_by"] == [
        "src/booking.py",
        "src/calendar.py::book",
    ]
    assert {"arch", "design"} <= {need["type"] for need in needs.values()}
    assert needs["ARCH_BOOKING"]["location"] == ["src"]
    assert needs["ARCH_BOOKING"]["uses"] == ["ARCH_CALENDAR"]
    assert "location" not in needs["ARCH_CALENDAR"] and "uses" not in needs["ARCH_CALENDAR"]
    for need in needs.values():
        if need["type"] == "design":
            assert "location" not in need and "uses" not in need


@pytest.mark.verifies("REQ_COMPILE_NEEDS_JSON")
def test_single_location_is_an_array():
    base = {"id": "ARCH_A", "type": "arch", "title": "T", "status": "approved"}
    base |= {"satisfies": ["REQ_A"]}
    one = need_of(parse_object(base | {"location": "src/a", "uses": "ARCH_B"}))
    assert one["location"] == ["src/a"] and one["uses"] == ["ARCH_B"]
    two = need_of(parse_object(base | {"location": ["src/a", "src/b.py"]}))
    assert two["location"] == ["src/a", "src/b.py"]


@pytest.mark.verifies("REQ_COMPILE_DESIGN_NEEDS", "REQ_COMPILE_NEEDS_JSON")
def test_design_needs(tmp_path):
    spec, needs = browse_needs(tmp_path)
    component = spec.index()["ARCH_BOOKING"].obj
    need = needs["ARCH_BOOKING"]
    assert need["type"] == "arch"
    assert need["satisfies"] == ["REQ_NO_DOUBLE_BOOKING"]
    parts = [text for a in component.acceptance for text in (a.given, a.when, a.then)]
    assert parts and component.failure_cases
    for text in (*parts, *component.failure_cases):
        assert text in need["content"]
    unit = needs["DESIGN_SLOT_CHECK"]
    assert unit["type"] == "design"
    assert unit["part_of"] == ["ARCH_BOOKING"]


@pytest.mark.verifies("REQ_DOCS_BUILD_CLEAN")
def test_empty_section_body(tmp_path):
    _, needs = browse_needs(tmp_path)
    assert needs["VISION_OUT_INVOICING"]["content"] == ""


@pytest.mark.verifies("REQ_COMPILE_NEEDS_JSON")
def test_json_keeps_non_ascii(tmp_path):
    spec, _ = load_spec(write_browse(tmp_path))
    text = dumps_needs_json(spec)
    assert "zażółć" in text
    assert "Wizyty – O'Brien *demo*" in text
    assert json.loads(text)["project"] == "Wizyty – O'Brien *demo*"


@pytest.mark.verifies("REQ_COMPILE_MARKER_OPTIONS", "REQ_COMPILE_NEEDS_JSON")
def test_needs_carry_marker_locations(make_spec):
    spec_dir = write_marked(make_spec)
    (spec_dir.parent / "src/s.py").write_text("# " + marker("implements", "STORY_A") + "\n")
    spec, _ = load_spec(spec_dir)
    needs = to_needs_json(spec)["versions"]["0"]["needs"]
    assert needs["DESIGN_A"]["implemented_in"] == ["src/a.py:3"]
    assert needs["DESIGN_A"]["verified_in"] == ["tests/test_a.py:9"]
    assert needs["REQ_A"]["verified_in"] == ["tests/test_a.py:5"]
    assert "implemented_in" not in needs["REQ_A"]
    assert not {"implemented_in", "verified_in"} & set(needs["STORY_A"])
    again, _ = load_spec(spec_dir)
    assert dumps_needs_json(spec) == dumps_needs_json(again)
